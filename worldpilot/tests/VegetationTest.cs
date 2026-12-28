using System;
using System.Linq;
using System.Collections.Concurrent;
using System.Reflection;
using System.Runtime.CompilerServices;
using EarthTransport.Latvia;
using HarmonyLib;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;

public class SurfaceProxy : DispatchProxy {
    public int Id=25;
    protected override object Invoke(MethodInfo method,object[] args){
        if(method.Name!="GetBlock")throw new Exception(method.Name);
        return new Block{BlockId=Id};
    }
}

static class VegetationTest {
    public static void Run(){
        var plan=LatviaPlan.Current;
        var active=AccessTools.Field(typeof(Mountain),"active");
        var job=(StationJob)RuntimeHelpers.GetUninitializedObject(typeof(StationJob));
        job.Spec=new StationSpec{CellX=8001010,CellZ=8001010,Kind=StationKind.Halt};
        plan.Stops.Add((8001010,8001010),job.Spec);
        var cache=(ConcurrentDictionary<(int,int),Vegetation.Sample[]>)AccessTools.Field(typeof(Vegetation),"columns").GetValue(null);
        var area=new Rect(0,0,16,16);
        var ba=DispatchProxy.Create<IBlockAccessor,SurfaceProxy>();
        void Fill()=>cache[(0,0)]=Enumerable.Range(0,9).Select(i=>new Vegetation.Sample(i,110,2,25)).ToArray();
        void Verify(int before,int expected){
            object[] args={ba,area,108,119,1,before};
            AccessTools.Method(typeof(Vegetation),"Verify").Invoke(null,args);
            if((int)args[5]!=expected)throw new Exception($"Expected {expected}, got {args[5]}");
        }
        Fill();
        Verify(9,9);
        active.SetValue(null,job);
        try{
#if FALLBACK
            Verify(9,9);
#if MAPPEDSTOPS
            plan.SurveyedStops.Add(job.Spec.Key);
            Verify(9,0);Verify(10,10);
            plan.SurveyedStops.Clear();
            Verify(9,9);
#endif
            Vegetation.AfterSurvey((StationJob)RuntimeHelpers.GetUninitializedObject(typeof(StationJob)));
            Verify(9,9);
            AccessTools.Method(typeof(Highlands),"Preflight").Invoke(null,new object[]{false,job,0});
#endif
            Verify(9,0);
            Verify(10,10);
            ((SurfaceProxy)ba).Id=33; Verify(9,9); ((SurfaceProxy)ba).Id=25;
            job.Rebuild=true;Verify(9,9);job.Rebuild=false;
            plan.Scale=50;Verify(9,9);plan.Scale=10;
            var target=new BlockSelection{Position=new BlockPos(5,110,2,0)};
            AccessTools.Method(typeof(Vegetation),"Break").Invoke(null,new object[]{null,25,target});
            Verify(9,9);
            Fill();
            AccessTools.Method(typeof(Vegetation),"Place").Invoke(null,new object[]{null,25,target,null});
            Verify(9,9);
            Fill();
            AccessTools.Method(typeof(Vegetation),"Forget").Invoke(null,new object[]{new Vec3i()});
            Verify(9,9);
        }finally{active.SetValue(null,null);cache.Clear();}
        Console.WriteLine("Fresh vegetation checks passed. Mixed sites, modified blocks, unload, edits and rebuilds kept the veto.");
    }
}
