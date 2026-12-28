using System;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using HarmonyLib;
using EarthTransport.Latvia;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using Vintagestory.API.Server;

// Stand-in for the two integer getters touched by Highlands.Limit. No game
// instance, server or world is created. Reject unexpected calls.
public class HeightProxy : DispatchProxy
{
    protected override object Invoke(MethodInfo method,object[] args)=>method.Name switch {
        "get_World"=>Create<IServerWorldAccessor,HeightProxy>(),
        "get_WorldManager"=>Create<IWorldManagerAPI,HeightProxy>(),
        "get_SeaLevel"=>110,
        "get_MapSizeY"=>1024,
        _=>throw new InvalidOperationException(method.Name)
    };
}

static class HighlandsTest
{
    static void Check(bool pass,string issue)
    {
        if(!pass)throw new Exception(issue);
    }
    internal static void Run()
    {
        var method=AccessTools.Method(typeof(StationJob),"Run");
        var iterator=method.GetCustomAttribute<IteratorStateMachineAttribute>().StateMachineType;
        var step=AccessTools.Method(iterator,"MoveNext");
        var before=PatchProcessor.GetOriginalInstructions(step);
        var limit=AccessTools.Method(typeof(Highlands),"Limit");
        var patcher=new Harmony("earthtransport.highlands.offline");
        try{
            Highlands.Install(patcher);
            var after=PatchProcessor.GetCurrentInstructions(step);
#if RETRYSURVEY
            var keep=AccessTools.Method(typeof(StationJob),"Keep");
            var collect=AccessTools.Method(typeof(Highlands),"CollectCandidates");
            var foreign=AccessTools.Method(typeof(Reservations),"ForeignBlocks");
            int gate=after.FindIndex(c=>c.Calls(keep));
            Check(gate>0 && after.Count(c=>c.Calls(collect))==1 &&
                after[gate+3].Calls(collect),"candidate collection only");
            Check(after.Count(c=>c.Calls(keep))==3 && after.Count(c=>c.Calls(foreign))==3,
                "native alternate, expanded and final foreign checks");
#if REFINEMENT
#if SPACING
            int stride=after.FindIndex(c=>c.Calls(AccessTools.Method(typeof(Highlands),"Step")));
            int screen=after.FindIndex(c=>c.Calls(AccessTools.Method(typeof(Highlands),"Screen")));
            Check(stride>screen && screen>gate,"secondary site spacing");
            after.RemoveRange(stride-4,5);
            after.RemoveRange(screen-4,5);
            after.Insert(screen-4,CodeInstruction.Call(typeof(StationJob),"ProbeReject"));
            Check(!Highlands.Viable(94,17,80,-80) && Highlands.Viable(94,17,8,-24),"portal room");
#endif
            int retryHook=after.FindIndex(c=>c.Calls(AccessTools.Method(typeof(Highlands),"RetryYard")));
#if FALLBACK
            int yardHook=after.FindIndex(c=>c.Calls(AccessTools.Method(typeof(Highlands),"Preflight")));
            Check(after.FindIndex(c=>c.Calls(foreign))<yardHook && after.FindLastIndex(c=>c.Calls(foreign))>yardHook,
                "honor native survey before generated trees");
#else
            int yardHook=after.FindIndex(c=>c.Calls(AccessTools.Method(typeof(Highlands),"CheckYard")));
#endif
            Check(retryHook>yardHook && yardHook>gate && after[retryHook-7].Calls(keep)
                  && after[yardHook-5].Calls(keep),"yard retry injection");
            after.RemoveRange(retryHook-6,7);
            after.RemoveRange(yardHook-4,5);
#if YARDS
            foreach(var hook in new[]{"Nearby","Budget"}){
                int at=after.FindIndex(c=>c.Calls(AccessTools.Method(typeof(Highlands),hook)));
                Check(at>gate && (hook!="Budget" || after[at-5].LoadsConstant(12)),"second pass spacing hook");
                after.RemoveRange(at-4,5);
            }
#endif
#endif
            after.RemoveRange(gate+1,3);
#endif
            Check(after.Count==before.Count+9 && after.Count(c=>c.Calls(limit))==1,"iterator injection");
            var soft=AccessTools.GetDeclaredFields(iterator).Single(f=>f.Name.StartsWith("<softTop>"));
            int offset=before.FindIndex(c=>c.StoresField(soft))+1;
            Check(offset>0 && after[offset+7].Calls(limit),"native scoring order");
            after.RemoveRange(offset,9);
            Check(after.Select(c=>c.opcode).SequenceEqual(before.Select(c=>c.opcode)),"other instructions changed");
        }finally{patcher.UnpatchAll(patcher.Id);}

        var api=DispatchProxy.Create<ICoreServerAPI,HeightProxy>();
        var plan=LatviaPlan.Current;
        var job=(StationJob)RuntimeHelpers.GetUninitializedObject(typeof(StationJob));
        int Apply(int id,int native,bool registered,bool rebuild=false){
            job.Spec=new StationSpec{CellX=id,CellZ=id};
            job.Rebuild=rebuild;
            plan.Stops.Clear();
            if(registered)plan.Stops.Add((id,id),job.Spec);
            return (int)limit.Invoke(null,new object[]{native,job,api});
        }
        int pilot=Apply(8001764,100,true);
        Check(pilot>=316-110 && pilot<=1024-110-32,"mapped high station clearance");
        Check(Apply(8001764,100,false)==100,"unregistered station");
        Check(Apply(3000049,100,true)==100,"European station");
        Check(Apply(8001764,100,true,true)==100,"rebuild");
        Check(Apply(8001764,0,true)==0,"native unlimited");
        Check(Highlands.Ceiling(100,110,384)==242,"world ceiling");
#if RETRYSURVEY
        bool Collect(int id,bool registered=true,bool rebuild=false,
                     StationKind kind=StationKind.Halt,bool keep=false){
            job.Spec=new StationSpec{CellX=id,CellZ=id,Kind=kind};
            job.Rebuild=rebuild;
            plan.Stops.Clear();
            if(registered)plan.Stops.Add((id,id),job.Spec);
            return (bool)AccessTools.Method(typeof(Highlands),"CollectCandidates")
                .Invoke(null,new object[]{keep,job});
        }
        Check(Collect(8001768),"pilot halt");
        Check(!Collect(8001768,registered:false) && !Collect(8001768,rebuild:true),"scope");
        Check(!Collect(3000049) && Collect(3000049,keep:true),"preserve European Keep");
#if REFINEMENT
        bool Retry(int pass,string rejection="foreign buildings on the yard (80 blocks)")=>
            (bool)AccessTools.Method(typeof(Highlands),"RetryYard").Invoke(null,new object[]{false,job,pass,rejection});
        Collect(8001768,kind:StationKind.Station);
        job.Spec.Rank=StationRank.Through;
        Check(Retry(0)&&!Retry(1)&&!Retry(0,"other rejection"),"single retry for occupied through yards");
#if YARDS
        int Budget(int pass)=>(int)AccessTools.Method(typeof(Highlands),"Budget").Invoke(null,new object[]{12,job,pass});
        bool Nearby(int pass)=>(bool)AccessTools.Method(typeof(Highlands),"Nearby").Invoke(null,new object[]{true,job,pass});
        Check(Budget(0)==12 && Budget(1)==143 && Budget(2)==12 && Nearby(0) && !Nearby(1),"dense secondary footprint search");
#endif
        plan.Scale=25;
        Check(!Retry(0),"compressed world");plan.Scale=10;
        Collect(8001768,rebuild:true);Check(!Retry(0),"rebuild");
        Collect(3000049);Check(!Retry(0),"European station");
#if YARDS
        Check(Budget(1)==12 && Nearby(1),"European spacing");
#endif
        Collect(8001768,registered:false);Check(!Retry(0),"unregistered station");
#else
        Check(!Collect(8001768,kind:StationKind.Station),"preserve other station types");
#endif
        Console.WriteLine("Pilot halt candidate selection passed. All three native foreign checks retained.");
#endif
        Console.WriteLine($"Highlands checks passed. Native 100, mapped pilot {pilot}, unregistered and European 100.");
    }
}
