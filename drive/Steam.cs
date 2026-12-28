using System;
using System.IO;
using Vintagestory.API.Datastructures;
using System.Linq;
using System.Collections.Generic;
using Newtonsoft.Json;
using rustandrailroads2;
using rnrworldgen.Game;
using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;
using Vintagestory.API.Server;
using Vintagestory.API.MathTools;
using EarthTransport.Latvia;

public class Steam:ModSystem {
    ICoreServerAPI api;
    string folder;
    RailTrainSystem trains;
    bool park,verify,terrain;
    readonly List<Run> runs=new();
#if FITPROBE
    readonly SpanProbe spans=new();
#endif
    int tick;
    long listener;
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI s){
        api=s;
        s.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            folder=api.GetOrCreateDataPath("DriveTest");
            if(!File.Exists(Path.Combine(folder,"run.txt")))return;
            try{
                park=File.Exists(Path.Combine(folder,"park.txt"));
                terrain=File.Exists(Path.Combine(folder,"terrain.sha256"));
                verify=File.Exists(Path.Combine(folder,"verify.txt"));
                var plan=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
                trains=api.ModLoader.GetModSystem<RailTrainSystem>();
                var rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
                foreach(string name in File.ReadAllLines(Path.Combine(folder,"run.txt"))){
                    var e=plan.Lines.Single(l=>l.From.Name==name || l.To.Name==name
                        ? rail.Registry.Get(l.Key)?.State==SiteState.Placed : false);
                    var a=rail.Registry.Get(e.From.Key);var b=rail.Registry.Get(e.To.Key);
                    var line=rail.Registry.Get(e.Key);
                    var path=line.Nodes.Prepend(e.NS?a.PortalS:a.PortalE).Append(e.NS?b.PortalN:b.PortalW)
                        .Select(p=>new BlockPos(p[0],p[1],p[2],0)).Distinct().ToArray();
                    if(path.Length<4)throw new Exception("Too short "+name);
                    runs.Add(new Run(this,path,e.From.Name,e.To.Name));
                }
                listener=api.Event.RegisterGameTickListener(Tick,100);
            }catch(Exception err){Report(true,err.ToString());}
        });
    }
    void Report(bool final,string error=null){
        if(final && listener!=0)api.Event.UnregisterGameTickListener(listener);
        var f=Path.Combine(folder,"motion.json");
        File.WriteAllText(f+".tmp",JsonConvert.SerializeObject(new{tick,final,error,runs=runs.Select(r=>r.Status())}));
        // A Windows reader can briefly hold the previous snapshot without
        // delete sharing. Never lose the final report after unregistering.
        for(int attempt=0;;attempt++){
            try{File.Move(f+".tmp",f,true);break;}
            catch(Exception ex) when((ex is UnauthorizedAccessException || ex is IOException) && attempt<10){
                System.Threading.Thread.Sleep(20);
            }
        }
    }
    void Tick(float dt){
        tick++;
        foreach(var run in runs.Where(v=>!v.done)){
            try{run.Drive(dt);}catch(Exception e){run.error=e.ToString();run.done=true;}
        }
        if(runs.All(r=>r.done))Report(true);
        else if(tick>(terrain?7200:4200))Report(true,"trial timeout");
        else if(tick%20==0)Report(false);
    }
    class Run {
        readonly Steam owner;
        readonly ICoreServerAPI api;
        readonly BlockPos[] path;
        readonly string from,to;
        readonly List<object> legs=new();
        readonly HashSet<int> seen=new();
        public string error;
        public bool done;
        int side,age,best,last,stuck,braking,covered,river,openBelow;
        EntityRailVehicle loco;
        EntityBehaviorSteamBoiler boiler;
        BlockPos platform;
        Vec3d previous;
        double elapsed,peak,maxStep,travel,startingWater,topPressure;
        public Run(Steam owner,BlockPos[] path,string from,string to){
            this.owner=owner;api=owner.api;this.path=path;this.from=from;this.to=to;
            foreach(var c in path.SelectMany(b=>Enumerable.Range(-1,3).SelectMany(i=>Enumerable.Range(-1,3).Select(j=>(x:b.X/32+i,z:b.Z/32+j)))).Distinct())
                api.WorldManager.LoadChunkColumn(c.x,c.z,true);
        }
        string SpawnLocation(){
            // Earth may leave the vertical coordinate unset until a spawn has been chosen.
            try{return string.Join(", ",api.WorldManager.DefaultSpawnPosition);}
            catch(InvalidOperationException){return null;}
        }
        public object Status()=>new{from,to,side,segments=path.Length-1,loaded=path.Count(p=>TrackUtil.GetNode(api,p)!=null),
            best,last,seen=seen.Count,elapsed,peak,travel,maxStep,water=boiler?.Water,pressure=boiler?.Pressure,
            speed=loco?.TrackSpeed,brake=loco?.BrakeLever,throttle=loco?.Throttle,covered,river,braking,legs,error,done,
            id=loco?.EntityId,x=loco?.Pos.X,y=loco?.Pos.Y,z=loco?.Pos.Z,spawn=platform?.ToString(),
            world=api.WorldManager.SaveGame.WorldName,defaultSpawn=SpawnLocation()};
        void Park(){
            if(owner.tick<80)return;
            if(loco==null){
                if(path.Any(n=>TrackUtil.GetNode(api,n)==null)){
                    if(owner.tick>500)throw new Exception("Missing rails");
                    return;
                }
                loco=api.World.LoadedEntities.Values.OfType<EntityRailVehicle>()
                    .SingleOrDefault(e=>e.Alive && e.Pos.XYZ.DistanceTo(path[0].ToVec3d())<12 && e.Code.Path.StartsWith("rocket-"));
                if(loco==null){
                    if(owner.verify||owner.terrain||File.Exists(Path.Combine(owner.folder,"return.txt"))){
                        if(owner.tick>250)throw new Exception("Engine not persisted");
                        return;
                    }
                    Spawn();loco.AlwaysActive=false;
                }
                boiler=loco.GetBehavior<EntityBehaviorSteamBoiler>();
                if(!owner.verify)boiler.FillForTest();
                if(!owner.verify && (owner.terrain?from=="元朗 Yuen Long":from.StartsWith("Hojsova"))){
                    var b=api.World.BlockAccessor;
                    var center=loco.Pos.AsBlockPos;
                    for(int radius=3;radius<=9 && platform==null;radius++)
                    for(int u=-radius;u<=radius && platform==null;u++)
                    for(int v=-radius;v<=radius && platform==null;v++){
                        if(Math.Max(Math.Abs(u),Math.Abs(v))!=radius)continue;
                        for(int h=2;h>=(owner.terrain?-6:-2);h--){
                            var p=center.AddCopy(u,h,v);
                            var ground=b.GetBlock(p.DownCopy());
                            if(!ground.SideSolid[BlockFacing.UP.Index]||ground.Code.Domain=="rustandrailroads2")continue;
                            if(Enumerable.Range(0,3).Any(k=>b.GetBlock(p.UpCopy(k)).Id!=0||b.GetBlock(p.UpCopy(k),BlockLayersAccess.Fluid).Id!=0))continue;
                            platform=p;break;
                        }
                    }
                    if(platform==null)throw new Exception("No safe spawn found");
                    api.WorldManager.SetDefaultSpawnPosition(platform.X,platform.Y,platform.Z);
                    api.WorldManager.SaveGame.WorldName=owner.terrain?"Earth Transport · Terrain Trial 1:10":"Earth Transport · European Railways 1:10";
                }
            }
            if(!owner.verify){loco.MoveBrakeLever(1);loco.SetThrottleFromLever(0);}
            if(++age<70)return;
            if(!loco.Alive||Math.Abs(loco.TrackSpeed)>.05||loco.BrakeLever<.9||boiler.Water<290||!boiler.FireLit)
                throw new Exception("Locomotive not safely parked");
            // A stationary train does not cross a chunk boundary after the refill.
            if(!owner.verify)api.World.BlockAccessor.GetChunkAtBlockPos(loco.Pos.AsBlockPos).MarkModified();
            done=true;
        }
        void Spawn(){
            for(int i=1;i<path.Length;i++){
                if(!TrackUtil.GetNode(api,path[i-1]).ConnectedNodes.Contains(path[i])||
                   !TrackUtil.GetNode(api,path[i]).ConnectedNodes.Contains(path[i-1]))throw new Exception("Broken track pair "+i);
            }
#if FITPROBE
            if(!owner.park)owner.spans.Record(api,owner.folder,path,from,to);
#endif
            var a=path[0];var b=path[1];
            if(!TrackUtil.Sample(api,a,b,.1,TrackUtil.SegmentLength(api,a,b),out var pos,out var rot,out var pitch))throw new Exception("No start sample");
            var type=api.World.GetEntityType(new AssetLocation("rustandrailroads2","rocket-lacquered"));
            loco=(EntityRailVehicle)api.World.ClassRegistry.CreateEntity(type);
            loco.Pos.SetPos(pos);loco.Pos.Yaw=rot;loco.Pos.Roll=-pitch;
            loco.PositionBeforeFalling.Set(pos.X,pos.Y,pos.Z);
            loco.WatchedAttributes.SetBlockPos("startnode",a);loco.WatchedAttributes.SetBlockPos("endnode",b);
            loco.WatchedAttributes.SetDouble("progress",.1);loco.WatchedAttributes.SetBool("flippedOrientation",false);
            loco.Attributes.SetString("origin","playerplaced");loco.AlwaysActive=true;
            api.World.SpawnEntity(loco);
            boiler=loco.GetBehavior<EntityBehaviorSteamBoiler>();
            if(boiler==null||!boiler.HasFirebox||loco.IgnoreBoiler)throw new Exception("No powered boiler");
            boiler.FillForTest();startingWater=boiler.Water;loco.MoveBrakeLever(1);
            previous=pos.Clone();
        }
        public void Drive(float dt){
            if(owner.park){Park();return;}
            if(loco==null){
                if(owner.tick<50||path.Any(n=>TrackUtil.GetNode(api,n)==null)){
                    // Cold terrain saves on a shared HDD may need several minutes to load.
                    // Keep the moving, stopping and segment checks unchanged.
                    if(owner.tick>(owner.terrain?3600:600))throw new Exception("Track failed to load");
                    return;
                }
                Spawn();return;
            }
            if(!loco.Alive)throw new Exception("Removed");
            var train=owner.trains.GetTrain(loco);
            if(train==null)return;
            age++;
            var pos=loco.Pos.XYZ;
            double step=previous.DistanceTo(pos);previous=pos.Clone();
            if(age>2){maxStep=Math.Max(maxStep,step);travel+=step;}
            peak=Math.Max(peak,Math.Abs(train.Speed));elapsed+=dt;
            topPressure=Math.Max(topPressure,boiler.Pressure);
            int i=Array.IndexOf(path,loco.StartNodePos),j=Array.IndexOf(path,loco.EndNodePos);
            if(i>=0&&j>=0&&Math.Abs(i-j)==1){
                int seg=Math.Min(i,j);
                last=side==0?seg:path.Length-2-seg;
                seen.Add(last);best=Math.Max(best,last);
            }
            if(boiler.Pressure<.35 && peak<.1 && age<220)return;
            double v=Math.Abs(train.Speed);
            if(++stuck>240)throw new Exception("Stalled or leaving path");
            if(step>.03)stuck=0;
            if(step>.03){
                int x=(int)pos.X,y=(int)pos.Y,z=(int)pos.Z;
                if(api.World.BlockAccessor.GetBlock(new BlockPos(x,y-2,z,0),BlockLayersAccess.Solid).Id==0 &&
                   api.World.BlockAccessor.GetBlock(new BlockPos(x,y-3,z,0),BlockLayersAccess.Solid).Id==0)openBelow++;
                for(int h=5;h<=10;h++)
                    if(api.World.BlockAccessor.GetBlock(new BlockPos(x,y+h,z,0),BlockLayersAccess.Solid).SideSolid[BlockFacing.DOWN.Index]){covered++;break;}
                for(int h=1;h<=18;h++)
                    if(api.World.BlockAccessor.GetBlock(new BlockPos(x,y-h,z,0),BlockLayersAccess.Fluid).LiquidCode=="water"){river++;break;}
            }
            double d=pos.DistanceTo((side==0?path[^1]:path[0]).ToVec3d());
            if(braking>0||best>=path.Length-2 && d<4.5){
                braking++;
                loco.SetThrottleFromLever(0);loco.MoveBrakeLever(1);
                if(v>.05)return;
                if(seen.Count!=path.Length-1 || peak<1 || topPressure<.05 || startingWater<=boiler.Water || d>10)
                    throw new Exception($"Incomplete traverse {seen.Count}/{path.Length-1} stop {d:F1}");
                legs.Add(new{direction=side==0?"out":"return",elapsed,peak,maxStep,travel,visited=seen.Count,covered,river,openBelow,
                    topPressure,waterUsed=startingWater-boiler.Water,stopDistance=d});
                if(++side==2){done=true;return;}
                startingWater=boiler.Water;age=best=last=braking=stuck=covered=river=openBelow=0;seen.Clear();
                elapsed=travel=maxStep=peak=topPressure=0;return;
            }
            double target=d<16?2.8:d<36?5:11;
            bool slow=v>target+1;
            loco.MoveBrakeLever(slow?.25f:-1);
            loco.SetThrottleFromLever((side==0?1:-1)*(v>=target?0:d<16?.25:1));
        }
    }
}

