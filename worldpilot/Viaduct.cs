#if WORLDPILOT
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using HarmonyLib;
using Vintagestory.API.MathTools;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using P=(double X,double Z);

namespace EarthTransport.Latvia;

// Only crossings explicitly selected by the pilot catalogue can enter here.
// Profile runs on a planning worker. UnderRuns runs later on the game thread,
// after the actual rail has been fitted to its nodes. Keep the accepted plan's
// mask by object identity so rejected searches and other lines cannot leak in.
internal static class Viaduct
{
    static readonly ConditionalWeakTable<RoutePlan,bool[]> Decks=new();
    sealed record Leads(int First,int Last);
    static readonly ConditionalWeakTable<RoutePlan,Leads> FixedEnds=new();
#if FIT
    internal static void PreserveLeads(RoutePlan plan,int first,int last)=>
        FixedEnds.AddOrUpdate(plan,new Leads(first,last));
#endif

    internal static void Install(Harmony h){
        h.Patch(AccessTools.Method(typeof(LineBuild),"UnderRuns"),
            postfix:new HarmonyMethod(typeof(Viaduct),nameof(Supports)));
        h.Patch(AccessTools.Method(typeof(RoutePlanner),"LevelStructures"),
            postfix:new HarmonyMethod(typeof(Viaduct),nameof(KeepLevelEnds)));
    }

    const int StationClearance=3;
    const double MinimumDeck=2.5;
    static readonly RouteParams Defaults=new();
    static readonly string[] Directions={"WestLink","EastLink","NorthLink","SouthLink"};

    // Project the beginning of the tagged span onto the source guide. The
    // mapped guide and the placed station need not be centred on one another.
    internal static double Approach(P[] trace,P entrance,bool from){
        double along=0,closest=double.PositiveInfinity,run=0;
        for(int i=1;i<trace.Length;i++){
            var p=trace[i-1];
            double dx=trace[i].X-p.X,dz=trace[i].Z-p.Z,n=dx*dx+dz*dz;
            if(n<1e-8)continue;
            double x=entrance.X-p.X,z=entrance.Z-p.Z;
            double t=Math.Clamp((x*dx+z*dz)/n,0,1);
            double d=(x-t*dx)*(x-t*dx)+(z-t*dz)*(z-t*dz);
            if(d<closest){closest=d;run=along+t*Math.Sqrt(n);}
            along+=Math.Sqrt(n);
        }
        return closest<=9?(from?run:along-run):double.PositiveInfinity;
    }

    // HeightField already covers the native station survey. Sample the actual
    // exit and the first 16 blocks of approach, without requesting new chunks.
    // A forecast for an unplaced neighbour may only have its estimated level.
    internal static int ApproachLevel(HeightField hf,int x,int z,bool ns,int sign,int fallback){
        if(hf==null)return fallback;
        var levels=new List<int>(15);
        for(int d=0;d<=16;d+=4)for(int side=-2;side<=2;side+=2){
            int u=x+(ns?side:sign*d),v=z+(ns?sign*d:side);
            if(u<hf.Area.X1||u>=hf.Area.X2||v<hf.Area.Z1||v>=hf.Area.Z2)continue;
            int bed=hf.BedAt(u,v);
            if(bed>=0)levels.Add(bed+1);
        }
        if(levels.Count<3)return fallback;
        levels.Sort();
        return levels[levels.Count/2];
    }

    internal static int NeededLift(double approach,int ground,int actual,int seaFloor){
        double climb=Math.Max(0,approach-Defaults.FlatLead)*Defaults.MaxGrade;
        double need=ground+StationClearance-Math.Max(actual,seaFloor)-climb;
        return need<=0?0:(int)Math.Ceiling(Math.Min(StationClearance,need));
    }

    // The station survey owns all final grade, occupancy and headroom checks.
    // Request only the lift that cannot be gained on the free approach.
    internal static int Lift(LatviaPlan plan,StationSpec spec,int actual,int seaFloor,HeightField hf=null){
        if(plan.Scale!=10)return 0;
        int requested=0;
        foreach(string dir in Directions){
            if(!plan.Exits.TryGetValue((spec.Key,dir),out var link)||
               !plan.Structures.TryGetValue(link.Key,out var spans)||
               !spans.Any(s=>s.Elevated)||!plan.Tracks.TryGetValue(link.Key,out var trace))continue;
            bool from=link.From.Key==spec.Key;
            var original=from?link.From:link.To;
            var (x1,z1,x2,z2)=link.Ends();
            int x=(from?x1:x2)+spec.X-original.X,z=(from?z1:z2)+spec.Z-original.Z;
            int inset=Math.Abs(link.NS?z-spec.Z:x-spec.X);
            int ground=ApproachLevel(hf,x,z,link.NS,from?1:-1,actual);
            foreach(var span in spans){
                if(!span.Elevated)continue;
                double approach=Approach(trace,span.Entrance(from),from)-inset;
                requested=Math.Max(requested,NeededLift(approach,ground,actual,seaFloor));
            }
        }
        return requested;
    }

    // Preserve the normal grade unless a continuous dry section can gain
    // enough clearance for supports with the steeper approach. An isolated
    // bump, a water crossing or a span far from the route cannot trigger it.
    internal static double Grade(HeightField hf,RoutePlan plan,RouteParams rp,int a,int b,Crossing[] spans){
        FixedEnds.AddOrUpdate(plan,new Leads(a,b));
        double current=plan.GradeUsed,limit=Math.Min(1.0/20,rp.MaxGradeLimit);
        if(current>=limit)return current;
        var pts=plan.Points;
        double low=pts[a].Y,high=pts[b].Y;
        double grade=current;
        foreach(var span in spans){
            if(!span.Elevated)continue;
            int count=0;
            double required=current;
            for(int i=a+1;i<b;i++){
                var q=pts[i];
                int x=(int)Math.Floor(q.X),z=(int)Math.Floor(q.Z);
                double target=hf.BedAt(x,z)+1+MinimumDeck;
                double slope=Math.Max((target-low)/(i-a),(target-high)/(b-i));
                if(!span.Covers(q)||hf.WaterAt(x,z)||slope>limit||
                    target>low+(high-low)*(i-a)/(b-a)+4){
                    count=0;
                    required=current;
                    continue;
                }
                required=Math.Max(required,slope);
                if(++count>=9)grade=Math.Max(grade,required);
            }
        }
        return grade;
    }

    // LevelStructures connects the ends of a full trestle with one straight
    // line. When that run reaches a station it can tilt the fixed leads.
    // Restore the same endpoint cones used by Profile before PickNodes runs.
    static void KeepLevelEnds(RoutePlan plan){
        if(!FixedEnds.TryGetValue(plan,out var ends))return;
        var pts=plan.Points;
        double g=plan.GradeUsed,ya=pts[0].Y,yb=pts[^1].Y;
        for(int i=1;i<pts.Count-1;i++){
            double da=Math.Max(0,i-ends.First)*g,db=Math.Max(0,ends.Last-i)*g;
            double low=Math.Max(ya-da,yb-db),high=Math.Min(ya+da,yb+db);
            if(low>high)continue;
            var p=pts[i];
            p.Y=Math.Clamp(p.Y,low,high);
            pts[i]=p;
        }
    }

    // Use the original end-to-end baseline for a level deck on a plain.
    // Keep natural valley crossings high enough and avoid chasing hillsides.
    internal static double Deck(double line,double bed,double original)=>
        bed+MinimumDeck>line+4?original:Math.Max(original,Math.Min(line+4,bed+3.75));

    internal static void Mark(RoutePlan plan,bool[] mask){
        Decks.AddOrUpdate(plan,mask);
    }

    // Native UnderRuns independently classifies dry rail below EmbankMax as
    // fill, even if RoutePlanner chose trestle. Promote only the tagged,
    // classified part with clearance under the final fitted rail. Leave water,
    // tunnels, other works and the native deck/support builder untouched.
    static void Supports(LineBuild __instance,LineBuild.Options ___o,List<Vec3d> rail,
                         List<(Sub sub,int i0,int i1)> __result){
        if(!___o.Bridges||__instance.Plan==null)return;
#if FIT
        int bridge=BridgeFit.Supports(__instance.Plan,__instance.Field,rail,__result);
        if(bridge>0)LatviaPlan.Current.Log($"Mapped bridge: {bridge} fitted samples promoted to native trestle");
#endif
        if(!Decks.TryGetValue(__instance.Plan,out var mask))return;
        int added=Promote(__instance.Field,rail,mask,__result);
        LatviaPlan.Current.Log($"Viaduct support plan: {added} fitted samples promoted to native trestle");
    }

    internal static int Promote(HeightField field,List<Vec3d> rail,bool[] mask,
                                List<(Sub sub,int i0,int i1)> runs){
        if(rail.Count<2||mask.Length==0)return 0;
        var types=new Sub[rail.Count];
        foreach(var (sub,first,last) in runs)Array.Fill(types,sub,first,last-first+1);
        int begin=-1,added=0;
        double length=0;
        for(int i=0;i<=rail.Count;i++){
            if(i<rail.Count && types[i]==Sub.Embankment && mask[(int)((long)i*mask.Length/rail.Count)]){
                var p=rail[i];
                double clearance=p.Y-.5-(field.BedAt((int)Math.Floor(p.X),(int)Math.Floor(p.Z))+1);
                if(clearance>=1.75){
                    if(begin<0)begin=i;
                    else{
                        double dx=p.X-rail[i-1].X,dz=p.Z-rail[i-1].Z;
                        length+=Math.Sqrt(dx*dx+dz*dz);
                    }
                    continue;
                }
            }
            if(begin<0)continue;
            if(length>=8){
                Array.Fill(types,Sub.Trestle,begin,i-begin);
                added+=i-begin;
            }
            begin=-1;
            length=0;
        }
        if(added==0)return 0;
        runs.Clear();
        for(int i=0,j;i<types.Length;i=j){
            for(j=i+1;j<types.Length&&types[j]==types[i];j++){}
            runs.Add((types[i],i,j-1));
        }
        return added;
    }
}
#endif
