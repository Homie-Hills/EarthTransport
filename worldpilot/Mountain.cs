#if WORLDPILOT
using System;
using System.Collections.Generic;
using EarthMap;
using HarmonyLib;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using Vintagestory.API.Server;

namespace EarthTransport.Latvia;

internal static class Mountain
{
    // Only the private pilot's rail IDs participate. European catalogues and
    // arbitrary native stations must retain the original survey result.
    internal static bool Pilot(int id)=>id>=8000000 && id<9000000;
    const int MaxShift=8;
    static readonly string[] Directions={"NorthLink","EastLink","SouthLink","WestLink"};
    internal readonly record struct Approach(int Y,int Rise,bool Built);

    // The straight portal run is a conservative lower bound on usable track.
    // A longer curve can help, but the native planner still owns all grades.
    internal static int Rise(int run,RouteParams rp)=>
        (int)Math.Floor(Math.Max(0,run-2*rp.FlatLead)*rp.MaxGrade);

    // Minimise the largest cut or fill needed at either end. Each unbuilt
    // neighbour can share the correction. An existing neighbour cannot move.
    // The upward tie break splits an odd excess consistently from either end.
    internal static int Balance(int actual,int floor,int height,int lift,List<Approach> adjacent)
    {
        int low=Math.Max(floor,actual-MaxShift),high=Math.Min(height-9,actual+MaxShift);
        if(low>high)return actual;
        foreach(var a in adjacent){
            int allowance=a.Rise+(a.Built?0:MaxShift);
            // A previously infeasible arm can still take a native grade loop.
            // Do not make its deficit worse to improve a different arm.
            allowance=Math.Max(allowance,Math.Abs(actual-a.Y));
            low=Math.Max(low,a.Y-allowance);
            high=Math.Min(high,a.Y+allowance);
        }
        if(low>high)return actual;
        int selected=actual;
        var best=(int.MaxValue,int.MaxValue,int.MaxValue,int.MaxValue);
        for(int y=low;y<=high;y++){
            int fixedDeficit=0,shift=Math.Abs(y-actual),worst=shift;
            foreach(var a in adjacent){
                int need=Math.Max(0,Math.Abs(y-a.Y)-a.Rise);
                if(a.Built)fixedDeficit+=need;
                else worst=Math.Max(worst,need);
            }
            // A requested deck elevation participates in the same search.
            int deckError=lift>0?Math.Abs(actual+lift-y):0;
            var score=(fixedDeficit,deckError,worst,-y);
            if(score.CompareTo(best)<0){best=score;selected=y;}
        }
        return selected;
    }

    // Estimate the native footprint median at an unbuilt yard. Prefer real
    // surveyed columns, then the Earth surface model with local DEM data.
    // Never request chunks or wait on an elevation download in a job step.
    internal static int Estimate(StationSpec site,HeightField hf,EarthMapSystem earth,
                                 EarthElevationSystem elevation,int sea)
    {
        var area=site.Footprint;
        Span<int> levels=stackalloc int[25];
        int count=0;
        bool local=earth?.Model!=null && (elevation==null || elevation.ChunkReady(site.X/32,site.Z/32));
        for(int i=0;i<5;i++)for(int j=0;j<5;j++){
            int x=area.X1+(2*i+1)*area.Width/10,z=area.Z1+(2*j+1)*area.Depth/10;
            if(hf!=null && hf.Area.Contains(x,z)){
                levels[count++]=hf.SurfaceAt(x,z)+1;
            }else if(local){
                var column=earth.Model.GetSurfaceColumn(x,z);
                if(!column.Gutter)levels[count++]=Math.Max(column.Top,column.WaterTop)+1;
            }
        }
        if(count<13)return 0;
        levels=levels[..count];
        levels.Sort();
        return Math.Max(sea,levels[count/2]);
    }

    static List<Approach> Neighbours(LatviaPlan plan,ICoreServerAPI sapi,StationSpec here,HeightField hf)
    {
        var result=new List<Approach>(4);
        var rail=sapi.ModLoader.GetModSystem<RailWorldgenSystem>();
        var earth=sapi.ModLoader.GetModSystem<EarthMapSystem>();
        var elevation=sapi.ModLoader.GetModSystem<EarthElevationSystem>();
        var rp=new RouteParams();
        int sea=sapi.World.SeaLevel;
        foreach(string side in Directions){
            if(!plan.Exits.TryGetValue((here.Key,side),out var link))continue;
            bool forward=link.From.Key==here.Key;
            var start=forward?link.From:link.To;
            var other=forward?link.To:link.From;
            if(!Pilot(other.CellX))continue;
            var rec=rail.Registry.Get(other.Key);
            bool built=rec?.State==SiteState.Placed;
            if(rec!=null && !built && rec.State!=SiteState.Planned)continue;
            var (x1,z1,x2,z2)=link.Ends();
            int run=link.NS?z2-z1:x2-x1;
            int move=link.NS?here.Z-start.Z:here.X-start.X;
            if(built)move-=link.NS?rec.Z-other.Z:rec.X-other.X;
            run+=forward?-move:move;
            int y=built?rec.Y:Estimate(other,hf,earth,elevation,sea);
            if(y<=0)continue;
            if(!built)y+=Viaduct.Lift(plan,other,y,sea,null);
            result.Add(new(y,Rise(run,rp),built));
        }
        return result;
    }

    [ThreadStatic] static StationJob active;
#if ORIGIN
    internal static StationJob Active=>active;
#endif

    internal static void Install(Harmony h)
    {
#if ORIGIN
        Vegetation.Install(h);
#endif
        h.Patch(AccessTools.Method(typeof(StationJob),nameof(StationJob.Step)),
            prefix:new HarmonyMethod(typeof(Mountain),nameof(Enter)),
            finalizer:new HarmonyMethod(typeof(Mountain),nameof(Leave)));
        h.Patch(AccessTools.Method(typeof(StationJob),nameof(StationJob.SeaFloor)),
            postfix:new HarmonyMethod(typeof(Mountain),nameof(Adjust)));
    }

    // Step advances one synchronous part of the station coroutine. Restore the
    // enclosing job even when native placement throws or another job nests.
    static void Enter(StationJob __instance,out StationJob __state)
    {
        __state=active;
        active=__instance;
    }
    static void Leave(StationJob __state)=>active=__state;

    // In rnrworldgen 0.42.0 all candidate SeaFloor calls precede assignment
    // of Level. The final call follows Level = best.median + 1 and precedes
    // the foreign-block check, grading, station build and portal registration.
    // Keep SeaFloor's return value intact so the native lower bound still runs.
    static void Adjust(ICoreServerAPI sapi,HeightField hf,Rect fp,int __result)
    {
        var job=active;
        var plan=LatviaPlan.Current;
        if(job==null || job.Rebuild || job.Level<=0 || plan==null || !Pilot(job.Spec.CellX) ||
           !plan.Stops.ContainsKey((job.Spec.CellX,job.Spec.CellZ)))return;
        int actual=Math.Max(job.Level,__result);
        int lift=Viaduct.Lift(plan,job.Spec,actual,__result,hf);
        var arms=Neighbours(plan,sapi,job.Spec,hf);
        int y=Balance(actual,__result,sapi.WorldManager.MapSizeY,lift,arms);
        if(y==actual)return;
        // Check the whole changed height interval, including the original
        // yard. The generator will also re-check the final working envelope.
        if(Reservations.ForeignBlocks(sapi.World.BlockAccessor,fp,
            Math.Min(actual,y)-2,Math.Max(actual,y)+8,1,out _)>=StationJob.ForeignBlockLimit){
            plan.Log($"Mountain {job.Spec.Key} kept {actual}, occupied grading envelope");
            return;
        }
        job.Level=y;
        plan.Log($"Mountain {job.Spec.Key} surveyed {actual}, grading at {y}, floor {__result}");
    }
}
#endif
