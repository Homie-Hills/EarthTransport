using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Vintagestory.Server;
using System.Reflection;
using Hansa;
using Newtonsoft.Json;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;

namespace EarthTransport.ShipsTest;

// TrySpawnShip only needs a player position. This unconnected test actor
// deliberately has no inventories, saved profile or entry in the player list.
public sealed class Launcher : ServerPlayer
{
    public Launcher() : base(null,new ServerWorldPlayerData { EntityPlayer=new EntityPlayer() }) {}
    protected override void Init() {}
}
public sealed class ShipProbe : ModSystem
{
    class Port
    {
        public string id;
        public int x,y,z,dx,dz;
        public double X(double along,double across) => x+.5+along*dx-across*dz;
        public double Z(double along,double across) => z+.5+along*dz+across*dx;
    }

    class Run
    {
        public Port port;
        public string id => port.id;
        public string status="waiting", reason;
        public bool ok, launched, aground, onBottom, boardOut, boardIn, cleared, returned;
        public double maxTravel, distance, maxSideDrift, startX, startY, startZ, launchOffset;
        public int ticks, turnChecks;
        public long entity;
        [JsonIgnore] public EntityShip ship;
        [JsonIgnore] public EntityPlayer actor;
        [JsonIgnore] public bool done => status=="passed" || status=="failed";
    }

    readonly Dictionary<string,Run> jobs=new();
    ICoreServerAPI api;
    HansaMod ships;
    string root;
    int ticks;
    bool? previousStop;
    bool dirty;

    public override void StartServerSide(ICoreServerAPI core)
    {
        api=core;
        core.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            root=api.GetOrCreateDataPath("HarborProbe");
            ships=api.ModLoader.GetModSystem<HansaMod>();
            api.Event.RegisterGameTickListener(Tick,100);
            api.Logger.Notification("[EtShipProbe] Waiting for ports.json");
        });
    }

    void ReadPorts()
    {
        string path=Path.Combine(root,"ports.json");
        if(!File.Exists(path))return;
        foreach(var port in JsonConvert.DeserializeObject<Port[]>(File.ReadAllText(path))??Array.Empty<Port>())
        {
            if(string.IsNullOrWhiteSpace(port.id)||jobs.ContainsKey(port.id))continue;
            jobs.Add(port.id,new Run{port=port});
            dirty=true;
        }
    }

    void SetUnmanned()
    {
        previousStop ??= ships.Config.StopWhenUnmanned;
        ships.Config.StopWhenUnmanned=false;
    }

    void Restore()
    {
        if(previousStop.HasValue)ships.Config.StopWhenUnmanned=previousStop.Value;
        previousStop=null;
    }
    public override void Dispose(){ Restore(); base.Dispose(); }

    void Tick(float dt)
    {
        ticks++;
        if(ticks%10==1)
        {
            try { ReadPorts(); }
            catch(Exception e) { api.Logger.Warning("[EtShipProbe] ports.json: "+e.Message); }
        }
        foreach(var r in jobs.Values)
        {
            if(r.done)continue;
            try { Step(r); }
            catch(Exception e){ Finish(r,e.ToString()); }
        }
        bool active=jobs.Values.Any(r=>!r.done);
        if(!active)Restore();
        if(!dirty && (!active || ticks%10!=0))return;
        string path=Path.Combine(root,"ships.json");
        File.WriteAllText(path+".tmp",JsonConvert.SerializeObject(jobs.Values,Formatting.Indented));
        File.Move(path+".tmp",path,true);
        dirty=false;
    }

    void Finish(Run r,string reason)
    {
        r.ok=reason==null;
        r.reason=reason;
        r.status=r.ok?"passed":"failed";
        if(r.ship!=null)
        {
            r.ship.CrawlTestInput=null;
            r.ship.Die(EnumDespawnReason.Removed);
            r.ship=null;
        }
        api.Logger.Notification($"[EtShipProbe] {r.id} {r.status} {reason} travel={r.maxTravel:F2} return={r.distance:F2} board={r.boardOut}/{r.boardIn}");
        dirty=true;
    }

    // Use the same distance gate as walking forward onto an outside ladder
    // in Ships 0.1.7. The static helper acts only on the ship and position.
    static readonly MethodInfo nearest=typeof(ShipClientSystem).GetMethod(
        "NearestOutsideLadder",BindingFlags.NonPublic|BindingFlags.Static);

    // Test the real server's reach rules from the outer deck plank to the
    // ladder facing the dock. This does not simulate a connected client.
    bool Boardable(Run r)
    {
        var ship=r.ship;
        var p=r.port;
        foreach(var l in ship.Ladders)
        {
            if(!l.Outside || l.Bottom==null)continue;
            var v=l.Bottom;
            ship.LocalToWorld(v[0],v[1],v[2],out var x,out var y,out var z);
            double along=(x-p.x-.5)*p.dx+(z-p.z-.5)*p.dz;
            int a=(int)Math.Round(along);
            int bx=(int)p.X(a,2), bz=(int)p.Z(a,2);
            if(Math.Pow(x-bx-.5,2)+Math.Pow(z-bz-.5,2)>9)continue;
            var b=api.World.BlockAccessor;
            var floor=new BlockPos(bx,p.y,bz,0);
            if(b.GetBlock(floor,BlockLayersAccess.Solid).Id==0 ||
               b.GetBlock(floor.UpCopy(),BlockLayersAccess.Solid).Id!=0 ||
               b.GetBlock(floor.UpCopy(2),BlockLayersAccess.Solid).Id!=0)continue;
            // Stand in the middle of the marked outer plank.
            r.actor.Pos.SetPos(bx+.5,p.y+1,bz+.5);
            if(nearest==null)throw new MissingMethodException("Ships 0.1.7 ladder query not found");
            if(!ReferenceEquals(nearest.Invoke(null,new object[]{ship,r.actor.Pos.XYZ,1.4}),l))continue;
            if(ship.MayBoardAt(r.actor,v[0],v[1],v[2],out _,out bool ladder) && ladder)return true;
        }
        return false;
    }

    void Launch(Run r)
    {
        var p=r.port;
        if(p.dx*p.dx+p.dz*p.dz!=1)throw new InvalidDataException("Expected cardinal pier");
        var player=new Launcher();
        r.actor=player.Entity;
        var def=ships.GetShip("caravel");
        const int offset=-1;
        double berth=offset+def.Beam/2+4;
        r.actor.Pos.SetPos(p.X(-12,offset),p.y+1,p.Z(-12,offset));
        r.actor.Pos.Yaw=(float)Math.Atan2(-p.dz,p.dx);
        string error=ships.TrySpawnShip(player,"caravel",out r.ship,true);
        if(error!=null || r.ship==null){ Finish(r,error??"No entity");return; }
        var ship=r.ship;
        // No connected player is present to activate the ship in the lab.
        ship.AlwaysActive=true;
        r.launched=true;
        r.entity=ship.EntityId;
        r.startX=ship.Pos.X; r.startZ=ship.Pos.Z; r.startY=ship.Pos.Y;
        r.launchOffset=Math.Sqrt(Math.Pow(r.startX-p.X(-12,berth),2)+Math.Pow(r.startZ-p.Z(-12,berth),2));
        if(r.launchOffset>.1) { Finish(r,"Launch fell back beyond berth"); return; }
        SetUnmanned();
        r.status="settling";
        dirty=true;
    }

    void Step(Run r)
    {
        if(api.World.AllOnlinePlayers.Length!=0) { Finish(r,"Private empty server required"); return; }
        if(++r.ticks>1200) { Finish(r,"Timed out in "+r.status);return; }
        var p=r.port;
        if(r.status=="waiting")
        {
            var b=api.World.BlockAccessor;
            for(int i=-30;i<=34;i+=8)
                foreach(int across in new[]{0,7,12})
                    if(b.GetChunkAtBlockPos(new BlockPos((int)p.X(i,across),p.y,(int)p.Z(i,across),0))==null)return;
            if(b.GetBlock(new BlockPos(p.x,p.y,p.z,0),BlockLayersAccess.Solid).Id==0)
            { Finish(r,"Missing pier end");return; }
            r.ticks=0;
            Launch(r);
            return;
        }
        var s=r.ship;
        if(!s.Alive||s.GoneDown||api.World.GetEntityById(r.entity)!=s){ Finish(r,"Vessel missing or sunk");return; }
        r.aground |= s.Aground;
        r.onBottom |= s.OnBottom;
        double vx=s.Pos.X-r.startX, vz=s.Pos.Z-r.startZ;
        r.distance=vx*p.dx+vz*p.dz;
        r.maxTravel=Math.Max(r.maxTravel,r.distance);
        r.maxSideDrift=Math.Max(r.maxSideDrift,Math.Abs(vz*p.dx-vx*p.dz));
        if(r.aground || r.onBottom || r.maxSideDrift>1 || r.distance>35 || r.distance< -2)
        { Finish(r,"Grounded or outside berth corridor");return; }
        if(r.status=="settling" && r.ticks>=10)
        {
            r.boardOut=Boardable(r);
            if(!s.SetCrawl(true)) { Finish(r,"Crawl mode refused");return; }
            s.CrawlTestInput=(1,0f);
            r.status="outbound";
        }
        else if(r.status=="outbound" && r.distance>=30)
        {
            r.cleared=true;
            // Test poses at each 10 degrees about the native hull pivot in
            // the turning basin. This is a clearance sweep, not a driven turn.
            var pivot=s.WaveHull.LateralCentre;
            double berth=s.Def.Beam/2+3;
            for(int i=0;i<36;i++)
            {
                double yaw=i*Math.PI/18;
                double x=p.X(20.5,berth)-Math.Sin(yaw)*pivot;
                double z=p.Z(20.5,berth)-Math.Cos(yaw)*pivot;
                if(EntityShip.PoseBlocked(api.World,s.Def,x,s.Pos.Y,z,yaw,0))break;
                r.turnChecks++;
            }
            s.CrawlTestInput=(-1,0f);
            r.status="returning";
        }
        else if(r.status=="returning" && r.distance<=1.0)
        {
            s.CrawlTestInput=(0,0f);
            r.status="braking";
        }
        else if(r.status=="braking" && Math.Abs(s.Speed)<.01)
        {
            r.returned=Math.Abs(r.distance)<=1;
            r.boardIn=Boardable(r);
            Finish(r,r.turnChecks!=36?"Turn clearance blocked":!r.returned?"Missed berth":!r.boardOut||!r.boardIn?"Ladder not reachable":null);
        }
    }
}
