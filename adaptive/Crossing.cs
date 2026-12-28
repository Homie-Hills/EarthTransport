using System;
using System.Linq;
using HarmonyLib;
using rnrworldgen.Logic;
using P=(double X,double Z);

namespace EarthTransport.Latvia;

// Scope the two native planning hooks to one synchronous ET search on its worker.
internal sealed class Crossing
{
    internal readonly bool Tunnel;
    internal readonly double Length;
#if WORLDPILOT
    internal bool Pilot;
    internal bool Elevated=>Pilot&&!Tunnel&&Length>=48;
    internal P Entrance(bool from)=>from?path[0]:path[^1];
#endif
#if FIT || SURVEY
    internal P[] Geometry=>path;
#endif
#if FIT
    [ThreadStatic] internal static bool Fitting;
    internal bool International;
#endif
    readonly P[] path;
    readonly double x0,z0,x1,z1;
    [ThreadStatic] internal static Crossing[] Active;
    [ThreadStatic] internal static int Roof;
    internal Crossing(bool tunnel,P[] points){
        path=points;
        Tunnel=tunnel;
        x0=path.Min(q=>q.X)-36;x1=path.Max(q=>q.X)+36;
        z0=path.Min(q=>q.Z)-36;z1=path.Max(q=>q.Z)+36;
        for(int i=1;i<path.Length;i++){
            double dx=path[i].X-path[i-1].X,dz=path[i].Z-path[i-1].Z;
            Length+=Math.Sqrt(dx*dx+dz*dz);
        }
    }
    internal bool Covers(RoutePoint q){
#if WORLDPILOT
        if(Elevated)return Near(q,Math.Clamp(Length*.4,24,56));
#endif
        if(q.X<x0||q.X>x1||q.Z<z0||q.Z>z1)return false;
        return Near(q,Math.Clamp(Length*.25,6,36));
    }
    bool Near(RoutePoint q,double max){
        for(int i=1;i<path.Length;i++){
            double dx=path[i].X-path[i-1].X,dz=path[i].Z-path[i-1].Z;
            double x=q.X-path[i-1].X,z=q.Z-path[i-1].Z;
            double norm=dx*dx+dz*dz;
            if(norm<1e-8)continue;
            double t=(dx*x+dz*z)/norm;
            if((i==1&&t<0)||(i==path.Length-1&&t>1))continue;
            t=Math.Clamp(t,0,1);
            if(Math.Pow(x-t*dx,2)+Math.Pow(z-t*dz,2)<=max*max)return true;
        }
        return false;
    }
    internal static void Install(Harmony h){
        foreach(var name in new[]{"Profile","Classify"})
            h.Patch(AccessTools.Method(typeof(RoutePlanner),name),postfix:new HarmonyMethod(typeof(Crossing),name));
#if WORLDPILOT
        Viaduct.Install(h);
#endif
    }

    // Change the preferred grade only inside a mapped span and the minimum
    // transition needed to reach it. The generator remains responsible for
    // smoothing, nodes, structure length limits and the actual earthworks.
    static void Profile(HeightField hf,RoutePlan plan,RouteParams rp){
        if(Active==null||plan.Failure!=null||plan.Points.Count<5)return;
        var points=plan.Points;
        int n=points.Count,flat=Math.Max(0,Math.Min(rp.FlatLead,(n-1)/4));
        int a=rp.FlatStart?flat:0,b=n-1-(rp.FlatEnd?flat:0);
        double g=plan.GradeUsed;
        if(!(g>0)||g>rp.MaxGradeLimit+1e-8)return;
#if WORLDPILOT
        if(Active.Any(span=>span.Elevated))
            g=Viaduct.Grade(hf,plan,rp,a,b,Active);
#endif
        var y=points.Select(q=>q.Y).ToArray();
        // A fixed water or bank sample may constrain an entire approach.
        // Propagating its lower bound in both directions preserves clearance.
        var floor=new double[n];Array.Fill(floor,double.NegativeInfinity);
        floor[a]=y[a];floor[b]=y[b];
        for(int i=a+1;i<b;i++){
            var q=points[i];
            int x=(int)Math.Floor(q.X),z=(int)Math.Floor(q.Z);
            bool wet=false;
            for(int u=-rp.WaterBank;u<=rp.WaterBank&&!wet;u++)
                for(int v=-rp.WaterBank;v<=rp.WaterBank;v++){
                    if(x+u<hf.Area.X1||x+u>=hf.Area.X2||z+v<hf.Area.Z1||z+v>=hf.Area.Z2)continue;
                    if(hf.WaterAt(x+u,z+v)){wet=true;break;}
                }
            if(wet)floor[i]=y[i];
            foreach(var span in Active){
                if(!span.Covers(q))continue;
                double line=y[a]+(y[b]-y[a])*(i-a)/(b-a);
                double ground=hf.BedAt(x,z)+1;
                if(span.Tunnel){
                    // Allow a gradual dip under a low ridge. Never excavate
                    // an artificial bore under level ground or water.
                    double target=ground-line>=3?Math.Min(line,ground-Roof-1):line;
                    y[i]=Math.Min(y[i],target);
                }else{
                    // A mapped valley crossing needs room for a supported deck.
                    double target=span.Length>=18&&ground<line?Math.Max(line,ground+3.25):line;
#if WORLDPILOT
                    if(span.Elevated)target=Viaduct.Deck(line,ground,target);
#endif
                    double ceiling=Math.Min(y[a]+g*(i-a),y[b]+g*(b-i));
                    floor[i]=Math.Max(floor[i],Math.Min(target,ceiling));
                }
                break;
            }
        }
        for(int i=a+1;i<=b;i++)floor[i]=Math.Max(floor[i],floor[i-1]-g);
        for(int i=b-1;i>=a;i--)floor[i]=Math.Max(floor[i],floor[i+1]-g);
        // Upper envelope for bore approaches, lower envelope for decks.
        if(Active.Any(s=>s.Tunnel)){
            for(int i=a+1;i<b;i++)y[i]=Math.Min(y[i],y[i-1]+g);
            for(int i=b-1;i>a;i--)y[i]=Math.Min(y[i],y[i+1]+g);
        }
        for(int i=a+1;i<b;i++)y[i]=Math.Max(y[i],floor[i]);
        for(int i=a+1;i<b;i++)y[i]=Math.Max(y[i],y[i-1]-g);
        for(int i=b-1;i>a;i--)y[i]=Math.Max(y[i],y[i+1]-g);
        for(int i=a+1;i<=b;i++)if(Math.Abs(y[i]-y[i-1])>g+1e-6)return;
#if WORLDPILOT
        plan.GradeUsed=g;
#endif
        for(int i=a+1;i<b;i++){var q=points[i];q.Y=y[i];points[i]=q;}
#if FIT
        if(Fitting){
            TunnelFit.Apply(hf,plan,rp,a,b,Active,Roof);
            BridgeFit.Profile(hf,plan,rp,Active);
        }
#endif
    }

    static void Classify(HeightField hf,RoutePlan plan,RouteParams rp){
        if(Active==null||plan.Failure!=null)return;
        var points=plan.Points;
        foreach(var span in Active){
            var sub=span.Tunnel?Sub.Tunnel:Sub.Trestle;
            int start=-1;
            for(int i=0;i<=points.Count;i++){
                bool eligible=false;
                if(i<points.Count && span.Covers(points[i])){
                    var q=points[i];
                    int x=(int)Math.Floor(q.X),z=(int)Math.Floor(q.Z);
                    double cover=hf.BedAt(x,z)+1-q.Y;
                    eligible=span.Tunnel?!hf.WaterAt(x,z)&&cover>=Roof:cover<=-3||hf.WaterAt(x,z);
#if WORLDPILOT
                    if(span.Elevated&&cover<=-2.5)eligible=true;
#endif
                }
                if(eligible){if(start<0)start=i;continue;}
                if(start>=0&&i-start>=(span.Tunnel?8:5)){
                    for(int k=start;k<i;k++){var q=points[k];q.Sub=sub;points[k]=q;}
                }
                start=-1;
            }
        }
#if FIT
        if(Fitting)BridgeFit.Classify(hf,plan,rp,Active);
#endif
    }

    internal static bool Accept(HeightField hf,RoutePlan plan,string key,bool quiet=false){
        if(Active==null||plan?.Failure!=null||plan?.Points==null||plan.Points.Count<2)return true;
        var points=plan.Points;
        foreach(var span in Active){
            int near=0,built=0,deep=0,run=0;
            double peak=0;
            foreach(var q in points){
                if(!span.Covers(q)){run=0;continue;}
                near++;
                if(q.Sub==(span.Tunnel?Sub.Tunnel:Sub.Trestle))built++;
                double h=hf.BedAt((int)q.X,(int)q.Z)+1-q.Y;
                peak=Math.Max(peak,h);
                if(h>=Roof)deep=Math.Max(deep,++run);else run=0;
            }
            bool missed=span.Tunnel && ((span.Length>=50 && near<span.Length*.20) || (deep>=8 && built<8));
            if(!quiet)LatviaPlan.Current.Log(FormattableString.Invariant($"Mapped {key} {(span.Tunnel?"tunnel":"bridge")} length={span.Length:F1} matched={near} native={built} deep={deep} peak={peak:F1} roof={Roof} rejected={missed}"));
            if(missed){plan.Failure="Unresolved mapped tunnel. No safe bore through the projected crossing.";return false;}
        }
#if WORLDPILOT
        var decks=Active.Where(span=>span.Elevated).ToArray();
        if(decks.Length>0)Viaduct.Mark(plan,points.Select(q=>q.Sub==Sub.Trestle&&decks.Any(s=>s.Covers(q))).ToArray());
#endif
#if FIT
        if(Fitting)BridgeFit.Mark(plan,Active);
#endif
        return true;
    }
}
