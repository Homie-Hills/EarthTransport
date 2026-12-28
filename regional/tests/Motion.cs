// Run only on a disposable copy. Feed speed, never coordinates, after spawning.
using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using Newtonsoft.Json;
using rustandrailroads2;
using rnrworldgen.Game;
using Vintagestory.API.Common;
using Vintagestory.API.Common.Entities;
using Vintagestory.API.Datastructures;
using Vintagestory.API.Server;
using Vintagestory.API.MathTools;
using EarthTransport.Latvia;

public class Motion:ModSystem {
    ICoreServerAPI api;
    RailTrainSystem trains;
    List<BlockPos> path;
    string dir;
    bool lithuania;
    EntityRailVehicle car;
    long listener;
    int tick,side,best,last;
    double elapsed,peak,step;
    Vec3d prior;
    readonly List<object> trips=new();
    readonly HashSet<int> observed=new();
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI server){
        api=server;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            dir=api.GetOrCreateDataPath("FullCheck");
            if(!File.Exists(Path.Combine(dir,"unplayed-lab-copy")))return;
            trains=api.ModLoader.GetModSystem<RailTrainSystem>();
            var rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
            var plan=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            lithuania=File.Exists(Path.Combine(dir,"turmantas"));
            var link=plan.Lines.Single(l=>l.To.Name==(lithuania?"Turmantas":"Valga") &&
                (!lithuania || l.From.Name=="Robeža 3"));
            BlockPos Pos(int[] a)=>new BlockPos(a[0],a[1],a[2],0);
            var rec=rail.Registry.Get(link.Key);
            if(rec?.State!=SiteState.Placed){Report(true,"missing crossing");return;}
            path=rec.Nodes.Select(Pos).ToList();
            var first=rail.Registry.Get(link.From.Key);
            var last=rail.Registry.Get(link.To.Key);
            path.Insert(0,Pos(link.NS?first.PortalS:first.PortalE));
            path.Add(Pos(link.NS?last.PortalN:last.PortalW));
            path=path.Distinct().ToList();
            var columns=path.SelectMany(b=>new[]{-1,0,1}.SelectMany(i=>new[]{-1,0,1}.Select(j=>(x:b.X/32+i,z:b.Z/32+j)))).Distinct();
            foreach(var c in columns)api.WorldManager.LoadChunkColumn(c.x,c.z,true);
            listener=api.Event.RegisterGameTickListener(dt=>{
                try{Tick(dt);}catch(Exception e){Report(true,e.Message);}
            },100);
        });
    }
    void Report(bool final,string error=null){
        if(final && listener!=0)api.Event.UnregisterGameTickListener(listener);
        var file=Path.Combine(dir,"motion.json");
        File.WriteAllText(file+".tmp",JsonConvert.SerializeObject(new{final,error,side,tick,best,elapsed,peak,step,nodes=path?.Count,
           pos=car?.Pos?.XYZ?.ToString(),start=car?.StartNodePos?.ToString(),end=car?.EndNodePos?.ToString(),trips}));
        File.Move(file+".tmp",file,true);
    }
    void Tick(float dt){
        tick++;
        if(tick%30==0)Report(false);
        if(tick>1500){Report(true,"motion timeout");return;}
        if(car==null){
            if(tick<50 || path.Any(n=>TrackUtil.GetNode(api,n)==null))return;
            for(int i=0;i<path.Count-1;i++){
                var p=path[i];var q=path[i+1];
                if(!TrackUtil.GetNode(api,p).ConnectedNodes.Contains(q)||!TrackUtil.GetNode(api,q).ConnectedNodes.Contains(p))
                    throw new Exception("Lost block entity link "+i);
            }
            var a=path[0];var b=path[1];
            if(!TrackUtil.Sample(api,a,b,.1,TrackUtil.SegmentLength(api,a,b),out var pos,out var yaw,out var pitch))
                throw new Exception("No rail sample");
            var type=api.World.GetEntityType(new AssetLocation("rustandrailroads2","rocket_coach-lacquered"));
            if(type==null)throw new Exception("Unknown coach");
            car=(EntityRailVehicle)api.World.ClassRegistry.CreateEntity(type);
            car.Pos.SetPos(pos);car.Pos.Yaw=yaw;car.Pos.Roll=-pitch;
            car.PositionBeforeFalling.Set(pos.X,pos.Y,pos.Z);
            car.WatchedAttributes.SetBlockPos("startnode",a);
            car.WatchedAttributes.SetBlockPos("endnode",b);
            car.WatchedAttributes.SetDouble("progress",.1);
            car.WatchedAttributes.SetDouble("speed",0);
            car.WatchedAttributes.SetBool("flippedOrientation",false);
            car.Attributes.SetString("origin","playerplaced");
            car.AlwaysActive=true;
            api.World.SpawnEntity(car);
            prior=pos;elapsed=peak=step=0;best=last=0;observed.Clear();
            return;
        }
        if(!car.Alive)throw new Exception("Coach removed");
        var train=trains.GetTrain(car);
        if(train==null)return;
        elapsed+=dt;
        var here=car.Pos.XYZ;
        step=Math.Max(step,prior.DistanceTo(here));
        prior=here;
        peak=Math.Max(peak,Math.Abs(train.Speed));
        int ix=path.IndexOf(car.StartNodePos);
        if(ix>=0){observed.Add(ix);best=Math.Max(best,ix);last=ix;}
        if(last>=path.Count-2 && here.DistanceTo(path[^1].ToVec3d())<5){
            train.SetSpeedFromCar(car,0);
            var country=lithuania?"LT":"EE";
            trips.Add(new{direction=side==0?"LV to "+country:country+" to LV",elapsed,peak,maxStep=step,seen=observed.Count,segments=path.Count-1});
            car.Die(EnumDespawnReason.Removed);car=null;
            if(++side==2){Report(true);return;}
            path.Reverse();tick=0;
            return;
        }
        train.SetSpeedFromCar(car,7);
    }
}
