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

public class DepotCheck:ModSystem {
    ICoreServerAPI api;
    RailWorldgenSystem rail;
    LatviaPlan plan;
    string dir,mode;
    long timer;
    int ticks;
    (string name,bool table,int side)[] targets;
    readonly List<object> results=new();
    readonly Queue<int> survey=new(new[]{150,186,155,5,92,185,13,63});
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI server){
        api=server;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            dir=api.GetOrCreateDataPath("FullCheck");
            if(!File.Exists(Path.Combine(dir,"unplayed-lab-copy")))return;
            mode=File.ReadAllText(Path.Combine(dir,"action.txt")).Trim();
            rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
            plan=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            targets=DepotSystem.Sites;
            if(mode=="Audit"||mode=="Drive"){
                var statuses=api.ModLoader.GetModSystem<DepotSystem>().Status;
                targets=targets.Where(t=>statuses.GetValueOrDefault(t.name)=="ready").ToArray();
                if(targets.Length==0)throw new Exception("No operational depots");
            }
            timer=api.Event.RegisterGameTickListener(dt=>{
                try{ticks++;if(mode=="Survey")Survey();else Run(dt);}
                catch(Exception e){
                    if(d==null){Report(true,e.ToString());return;}
                    results.Add(new{d.Name,stage,age,failure=e.Message,pos=car?.Pos?.XYZ?.ToString(),
                      carYaw=car?.Pos?.Yaw,yaw,turns,angle=bridge?.AngleDeg,water,fuel});
                    Remove();Done();
                }
            },100);
        });
    }
    void Report(bool final=false,string error=null,string status=null){
        if(final)api.Event.UnregisterGameTickListener(timer);
        var file=Path.Combine(dir,"depot.json");
        File.WriteAllText(file+".tmp",JsonConvert.SerializeObject(new{final,error,status,ticks,mode,results}));
        File.Move(file+".tmp",file,true);
    }
    void Survey(){
        int i=survey.Peek();
        var s=rail.Registry.Get(plan.Stations[i].Key);
        var e=plan.Data.links.Single(e=>e.a==i||e.b==i);
        int sign=e.a==i?-1:1;
        int dx=e.ns==0?sign:0,dz=e.ns==1?sign:0;
        BlockPos Point(int u,int v)=>new(s.X+dx*u-dz*v,s.Y,s.Z+dz*u+dx*v,0);
        var cols=new HashSet<(int x,int z)>();
        for(int u=20;u<=180;u+=8)for(int v=-64;v<=64;v+=8){
            var p=Point(u,v);cols.Add((p.X/32,p.Z/32));
        }
        if(ticks==1){foreach(var (x,z) in cols)api.WorldManager.LoadChunkColumn(x,z,true);return;}
        var ba=api.World.BlockAccessor;
        if(ticks<22||cols.Any(c=>ba.GetChunkAtBlockPos(new BlockPos(c.x*32,s.Y,c.z*32,0))==null)){
            if(ticks>900)throw new Exception("No columns "+s.Name);return;
        }
        var levels=new List<int[]>();
        for(int u=36;u<=176;u+=8){
            var a=new List<int>();
            for(int v=-56;v<=56;v+=8){
                var p=Point(u,v);a.Add(ba.GetTerrainMapheightAt(p)-s.Y+1);
            }
            levels.Add(a.ToArray());
        }
        results.Add(new{i,s.Name,s.X,s.Y,s.Z,s.PlayerEdited,s.Trimmed,levels});
        foreach(var (x,z) in cols)api.WorldManager.UnloadChunkColumn(x,z);
        ticks=0;survey.Dequeue();Report(survey.Count==0);
    }
    void Run(float dt){
        var system=api.ModLoader.GetModSystem<DepotSystem>();
        if(mode=="Install"){
            if(ticks==1){
                var data=(Dictionary<string,string>)system.Status;
                foreach(var k in data.Keys.Where(k=>data[k]!="ready").ToArray())data.Remove(k);
                system.Enable();
            }
            if(ticks%20==0)Report(false,null,JsonConvert.SerializeObject(system.Status));
            if(DepotSystem.Sites.All(t=>system.Status.ContainsKey(t.name)||rail.Registry.Get(plan.Stations.Single(s=>s.Name==t.name).Key)?.State!=SiteState.Placed)){
                system.PersistStatus();
                results.Add(system.Status);Report(true);
            }
            return;
        }
        Drive(dt);
    }
    // This is only linked into the lab helper. Remove the four prototype extensions
    // using their exact original node/link sets. Never infer ownership from distance.
    void Retire(){
        var system=api.ModLoader.GetModSystem<DepotSystem>();
        Assert(File.Exists(Path.Combine(dir,"large-batch"))&&
            new[]{"Saurieši","Liepāja","Skulte","Alūksne"}.Contains(d.Name)&&
            system.Status.GetValueOrDefault(d.Name)=="ready"&&!d.Station.PlayerEdited,"not a prototype");
        var ba=api.World.BlockAccessor;
        var owned=new HashSet<BlockPos>(d.Nodes);
        var allowed=new HashSet<BlockPos>(owned){d.P(28)};
        if(d.Table){allowed.Add(d.Centre);allowed.Add(bridge.EndPos);}
        Assert(d.Nodes.All(n=>Rail(n).ConnectedNodes.All(c=>allowed.Contains(c))),"unexpected track");
        var stands=d.Nodes.SelectMany(n=>Rail(n).Levers).Distinct().ToArray();
        Assert(stands.All(p=>owned.Any(n=>n.DistanceTo(p)<10)),"unexpected lever");
        if(d.Table){
            ba.SetBlock(0,d.Crank);
            ba.SetBlock(0,d.Centre);
        }
        foreach(var p in stands)if(ba.GetBlock(p).Code?.Domain=="rustandrailroads2")ba.SetBlock(0,p);
        foreach(var p in d.Nodes.Skip(1).Reverse())Assert(Track.Remove(api,p),"could not remove "+p);
        Assert(StationJob.TrimStub(rail,d.Station,d.Anchor),"could not close spare portal");
        Assert(Rail(d.P(28))!=null&&d.Nodes.All(n=>Rail(n)==null),"station or track mismatch");
        results.Add(new{d.Name,closed=d.Nodes.Count,levers=stands.Length});
        Done();
    }
    int site,stage,age,turns;
    Depot d;
    EntityRailVehicle car;
    float waterBefore,coalBefore;
    double yaw,water,fuel,delta,angle;
    List<string> visits=new();
    BETurntable bridge;
    BERailStation Water=>api.World.BlockAccessor.GetBlockEntity(d.Water) as BERailStation;
    BERailStation Coal=>api.World.BlockAccessor.GetBlockEntity(d.Coal) as BERailStation;
    BEPlatform Rail(BlockPos p)=>api.World.BlockAccessor.GetBlockEntity(p) as BEPlatform;
    void Assert(bool ok,string why){if(!ok)throw new Exception(d.Name+" "+why);}
    void Inspect(){
        Assert(d.Nodes.All(p=>Rail(p)!=null),"lost a depot node: "+string.Join(" ",d.Nodes.Where(p=>Rail(p)==null)));
        foreach(var (a,b) in d.Links)
            Assert(Rail(d.Nodes[a]).ConnectedNodes.Contains(d.Nodes[b])&&Rail(d.Nodes[b]).ConnectedNodes.Contains(d.Nodes[a]),"lost link "+a+"/"+b);
        Assert(Rail(d.Anchor).ConnectedNodes.Contains(d.P(28))&&Rail(d.P(28)).ConnectedNodes.Contains(d.Anchor),"station exit disconnected");
        Assert(Water!=null&&Coal!=null&&!Water.IsCoal&&Coal.IsCoal,"incomplete servicing");
        Assert(Water.Stock>0&&Coal.Stock>0,"no station supplies");
        Assert(d.Buffers.All(p=>Rail(p) is BERailBufferStop),"uncapped stub");
        if(d.Table){
            bridge=api.World.BlockAccessor.GetBlockEntity(d.Centre) as BETurntable;
            Assert(bridge!=null&&bridge.OccupiedHalfSlots().Count==4,"missing table or ports");
            Assert(api.World.BlockAccessor.GetBlock(d.Crank).Code.Path=="turntablecrank","crank");
            Assert(Rail(d.Entry).ConnectedNodes.Any(p=>p.Equals(d.Centre)||p.Equals(bridge.EndPos)),"bridge detached");
        }else{
            foreach(var p in new[]{d.P(84),d.P(148),d.Junction}){
                Assert(Rail(p).CanBeSwitched,"no switch "+p);
                Assert(Rail(p).Levers.Count>0,"no switch stand "+p);
            }
        }
    }
    void Spawn(string type,BlockPos a,BlockPos b,double progress){
        if(!TrackUtil.Sample(api,a,b,progress,TrackUtil.SegmentLength(api,a,b),out var pos,out var rot,out var pitch))
            throw new Exception("No track sample");
        var props=api.World.GetEntityType(new AssetLocation("rustandrailroads2",type+"-lacquered"));
        car=(EntityRailVehicle)api.World.ClassRegistry.CreateEntity(props);
        car.Pos.SetPos(pos);car.Pos.Yaw=rot;car.Pos.Roll=-pitch;
        car.PositionBeforeFalling.Set(pos.X,pos.Y,pos.Z);
        car.WatchedAttributes.SetBlockPos("startnode",a);car.WatchedAttributes.SetBlockPos("endnode",b);
        car.WatchedAttributes.SetDouble("progress",progress);car.WatchedAttributes.SetDouble("speed",0);
        car.WatchedAttributes.SetBool("flippedOrientation",false);
        car.Attributes.SetString("origin","playerplaced");car.AlwaysActive=true;
        api.World.SpawnEntity(car);
    }
    void Line(BlockPos pivot,BlockPos previous,BlockPos next){
        var node=Rail(pivot);
        int index=node.GetWaysOut(previous).IndexOf(next);
        Assert(index>=0&&node.TrySetSwitchState(index,"lab")&&next.Equals(node.RouteFrom(previous)),"switch refused "+pivot);
    }
    void Next(){stage++;age=0;}
    void Remove(){car?.Die(EnumDespawnReason.Removed);car=null;}
    void Done(){
        d.MarkSaved(api);d=null;age=stage=turns=0;site++;
        if(site==targets.Length&&mode=="Audit"){
            // FullCheck inspects the preceding session's saved graph before
            // loading any chunks. Include both bridge nodes and the new spurs.
            var routing=api.ModLoader.GetModSystem<RailRoutingSystem>();
            var positions=routing.Graph.Nodes.Values.Select(n=>new{pos=Track.Arr(n.Pos)}).ToArray();
            File.WriteAllText(Path.Combine(dir,"audit-positions.json"),JsonConvert.SerializeObject(positions));
        }
        Report(site==targets.Length);
    }
    void Drive(float dt){
        age++;
        if(d==null){
            var t=targets[site];d=new Depot(plan,rail,t.name,t.table,t.side);
            d.Load(api,true);visits.Clear();delta=0;
        }
        if(ticks%25==0)Report(false,null,$"{d.Name} stage {stage} age {age} pos {car?.Pos?.XYZ} from {car?.StartNodePos} to {car?.EndNodePos} angle {bridge?.AngleDeg} turns {turns}");
        Assert(age<(stage==5&&d.Table?650:320),"timeout stage "+stage+" "+car?.Pos?.XYZ);
        if(stage==0){
            if(age<32||!d.Ready(api))return;
            Inspect();
            if(mode=="Retire"){Retire();return;}
            waterBefore=Water.Stock;coalBefore=Coal.Stock;
            if(mode=="Audit"){
                int[] Point(BlockPos p)=>new[]{p.X,p.Z};
                results.Add(new{d.Name,d.Table,links=d.Links.Count,waterBefore,coalBefore,
                    centre=Point(d.Table?d.Centre:d.P(116,21)),water=Point(d.Water),coal=Point(d.Coal),
                    control=d.Table?Point(d.Crank):null,station=Point(d.P(28)),nodes=d.Nodes.Select(Point).ToArray(),
                    edges=d.Links.Select(e=>new[]{e.Item1,e.Item2}).ToArray(),
                    switches=d.Table?Array.Empty<int[]>():new[]{Point(d.P(84)),Point(d.P(148)),Point(d.Junction)}});
                Done();return;
            }
            Spawn("rocket_tender",d.P(60),d.Coal,.96);Next();return;
        }
        if(stage==2){
            if(age<20)return;
            Spawn("rocket",d.P(44),d.Water,.96);Next();return;
        }
        Assert(car.Alive,"vehicle lost");
        var train=api.ModLoader.GetModSystem<RailTrainSystem>().GetTrain(car);
        if(train==null)return;
        var b=car.GetBehavior<EntityBehaviorSteamBoiler>();
        double Dist(BlockPos p)=>Math.Sqrt(Math.Pow(car.Pos.X-p.X-.5,2)+Math.Pow(car.Pos.Z-p.Z-.5,2));
        void Speed(double n)=>train.SetSpeedFromCar(car,n);
        if(stage==1){
            Speed(0);
            if(b.FuelPieces<=0||Coal.Stock>=coalBefore)return;
            fuel=b.FuelPieces;Remove();Next();return;
        }
        if(stage==3){
            Speed(0);
            if(b.Water<4||Water.Stock>=waterBefore||age<12)return;
            water=b.Water;yaw=car.Pos.Yaw;
            if(!d.Table){
                Line(d.P(84),d.P(76),d.P(92));
                Line(d.P(148),d.P(156),d.P(137,3));
                Line(d.Junction,d.P(116,40),d.P(112,19));
            }else angle=bridge.AngleDeg;
            Next();return;
        }
        if(stage==4){
            var target=d.Table?d.Centre:d.P(161);
            if(Dist(target)>1.6){Speed(Dist(target)>7?5:2);return;}
            Speed(0);visits.Add(d.Table?"bridge":"straight tail");Next();return;
        }
        if(stage==5 && d.Table){
            Speed(0);
            if(bridge.Turning||age<14)return;
            if(turns<4){
                var reason=bridge.Cycle(1);
                Assert(reason==null,"turn "+reason);
                turns++;age=0;return;
            }
            delta=Math.Abs(Math.IEEERemainder(bridge.AngleDeg-angle,360));
            Assert(delta>179.5,"bridge angle "+delta);
            Assert(Dist(d.Centre)<3,"locomotive off centre");
            visits.Add("half turn");stage=7;age=0;return;
        }
        if(stage==5){
            if(age<10){Speed(0);return;}
            if(Dist(d.P(116,46))>1.7){Speed(Dist(d.P(116,46))>7?-5:-2);return;}
            Speed(0);visits.Add("side tail");Next();return;
        }
        if(stage==6){Speed(0);if(age>10)Next();return;}
        if(stage==7){
            if(Dist(d.P(60))>2){Speed(5);return;}
            Speed(0);visits.Add("returned");Next();return;
        }
        if(stage==8){
            Speed(0);if(age<15)return;
            double rotation=Math.Abs(Math.IEEERemainder(car.Pos.Yaw-yaw,Math.PI*2))*180/Math.PI;
            Assert(rotation>=170,"engine facing changed by only "+rotation+" degrees");
            Inspect();
            results.Add(new{d.Name,d.Table,visits=visits.ToArray(),turns,delta,rotation,water,fuel,
                waterUsed=waterBefore-Water.Stock,coalUsed=coalBefore-Coal.Stock,links=d.Links.Count});
            Remove();
            if(!d.Table){
                Line(d.P(148),d.P(156),d.P(140));
            }
            Done();
        }
    }
}
