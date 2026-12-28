// Lab-only. Reconsider pre-generated terrain only on our unplayed national test copy.
// Native site jobs still decide water, cut, fill, foreign structures and runway length.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Newtonsoft.Json;
using EarthTransport.Latvia;
using VpAirfields.Logic;
using VpAirfields.Game;
using rustandrailroads2;

public class Fields : ModSystem {
    ICoreServerAPI api;
    AirfieldsModSystem air;
    LatviaPlan plan;
    string dir;
    public class Choice { public int x,z; public bool axis; }
    Dictionary<int,Choice[]> options;
    Queue<int> ids;
    Queue<Choice> candidates;
    List<object> attempts=new();
    List<(int x,int z)> track;
    int current=-1, tries;
    long tick;
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI server){
        api=server;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            dir=api.GetOrCreateDataPath("FullCheck");
            if(!File.Exists(Path.Combine(dir,"unplayed-lab-copy")))return;
            plan=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
            var graph=api.ModLoader.GetModSystem<RailRoutingSystem>().Graph;
            track=graph.Nodes.Keys.Select(n=>(n.X,n.Z)).ToList();
            if(File.Exists(Path.Combine(dir,"large-batch"))){
                if(track.Count<29000 || plan.Airports.Length<160)throw new Exception("Incomplete regional baseline");
            }else if(track.Count!=26234 || plan.Airports.Length!=59)throw new Exception("Wrong lab baseline");
            options=JsonConvert.DeserializeObject<Dictionary<int,Choice[]>>(File.ReadAllText(Path.Combine(dir,"options.json")));
            ids=new Queue<int>(options.Keys);
            tick=api.Event.RegisterGameTickListener(_=>{try{Run();}catch(Exception ex){
                api.Event.UnregisterGameTickListener(tick);Save(false,ex.Message);
            }},500);
        });
    }
    void Save(bool final,string error=null){
        var sites=plan.Airports.Select((s,i)=>{
            var r=air.Registry.Get(s.Key);
            return new{i,s.Key,s.CenterX,s.CenterZ,s.AxisX,state=r?.State.ToString(),x=r?.X,z=r?.Z,y=r?.Y,length=r?.Length,reason=r?.Reason};
        }).ToArray();
        var path=Path.Combine(dir,"fields.json");
        File.WriteAllText(path+".tmp",JsonConvert.SerializeObject(new{final,error,current,left=ids.Count,placed=sites.Count(s=>s.state=="Placed"),sites,attempts}));
        File.Move(path+".tmp",path,true);
    }
    void Run(){
        if(air.QueuedJobs!=0)return;
        if(current>=0 && tries>0){
            var s=plan.Airports[current];
            var rec=air.Registry.Get(s.Key);
            attempts.Add(new{current,s.CenterX,s.CenterZ,s.AxisX,state=rec.State.ToString(),rec.Reason});
            if(rec.State==SiteState.Placed || tries>=12 || rec.State!=SiteState.Rejected)current=-1;
            Save(false);
        }
        while(true){
            if(current<0){
                if(ids.Count==0){api.Event.UnregisterGameTickListener(tick);Save(true);return;}
                current=ids.Dequeue();tries=0;
                candidates=new Queue<Choice>(options[current]);
            }
            var s=plan.Airports[current];
            var rec=air.Registry.Get(s.Key);
            if(rec==null || rec.State==SiteState.Placed || rec.State==SiteState.Planned ||
               rec.Reservation!=null || rec.DiscoveredBy?.Count>0){current=-1;continue;}
            if(candidates.Count==0){current=-1;continue;}
            var c=candidates.Dequeue();
            s.CenterX=c.x;s.CenterZ=c.z;s.AxisX=c.axis;
            var guard=s.LevelRect.Grow(air.Params.GradeMargin+48);
            if(track.Any(n=>guard.Contains(n.x,n.z)))continue;
            if(plan.Airports.Any(t=>t.Key!=s.Key && air.Registry.Get(t.Key)?.State==SiteState.Placed &&
                guard.Intersects(t.LevelRect.Grow(air.Params.GradeMargin))))continue;
            var box=air.ReservationFor(s);
            if(!air.Shared.TryClaim(SharedReservations.Owner(s.Key),box,out var owner))continue;
            rec.State=SiteState.Planned;rec.Reason="unplayed lab survey";rec.Reservation=box;
            rec.X=s.CenterX;rec.Z=s.CenterZ;rec.Describe=s.Describe();
            air.Registry.Update(rec);
            air.Registry.Remember(s,air.Params);
            if(!air.StartJob(s))throw new InvalidOperationException("Job refused "+s.Key);
            tries++;
            Save(false);
            return;
        }
    }
}
