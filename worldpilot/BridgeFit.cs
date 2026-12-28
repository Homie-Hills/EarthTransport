#if FIT
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using rnrworldgen.Logic;
using Vintagestory.API.MathTools;
using P=(double X,double Z);

namespace EarthTransport.Latvia;

// Scoped by Crossing.Fitting during the pilot search. Retain per-plan data
// by identity because the fitted rail is built on a different thread.
internal static class BridgeFit
{
    static readonly ConditionalWeakTable<RoutePlan,Crossing[]> Selected=new();
    const double DryClearance=2.5;

    static bool Parallel(double x,double z,double dx,double dz){
        double dot=x*dx+z*dz;
        return dot!=0 && dot*dot>=.64*(x*x+z*z)*(dx*dx+dz*dz);
    }

    // Keep the original mapped corridor and portal limits. Also check the
    // heading, so a line crossing sideways cannot claim a nearby bridge.
    static bool Along(Crossing span,RoutePoint q,double tx,double tz){
        if(!span.Covers(q))return false;
        double best=double.PositiveInfinity;
        bool aligned=false;
        var path=span.Geometry;
        for(int j=1;j<path.Length;j++){
            var a=path[j-1];
            double dx=path[j].X-a.X,dz=path[j].Z-a.Z,len=dx*dx+dz*dz;
            if(len<1e-8)continue;
            double x=q.X-a.X,z=q.Z-a.Z;
            double t=Math.Clamp((x*dx+z*dz)/len,0,1);
            double d=(x-t*dx)*(x-t*dx)+(z-t*dz)*(z-t*dz);
            if(d>=best)continue;
            best=d;
            aligned=Parallel(tx,tz,dx,dz);
        }
        return aligned;
    }

    static bool Along(Crossing span,List<RoutePoint> pts,int i){
        var p=pts[Math.Max(0,i-2)];
        var q=pts[Math.Min(pts.Count-1,i+2)];
        return Along(span,pts[i],q.X-p.X,q.Z-p.Z);
    }

#if CRITICAL
    // Tiny rail overpasses often have no corresponding depression at map
    // resolution. Only retry these if the survey itself shows a crossing.
    internal static bool WorthRetry(HeightField hf,Crossing s){
        if(s.Length>=8)return true;
        if(s.Tunnel||s.Length<5||!s.International)return false;
        var a=s.Geometry[0];
        var b=s.Geometry[^1];
        double dx=b.X-a.X,dz=b.Z-a.Z,length=Math.Sqrt(dx*dx+dz*dz);
        if(length<s.Length*.9)return false;
        int Sample(double t,out bool wet){
            int x=(int)Math.Floor(a.X+t*dx),z=(int)Math.Floor(a.Z+t*dz);
            wet=false;
            if(!hf.Area.Contains(x,z))return -1;
            wet=hf.WaterAt(x,z);
            return hf.BedAt(x,z);
        }
        int left=Sample(-6/length,out bool leftWet);
        int right=Sample(1+6/length,out bool rightWet);
        int wet=0,valley=0;
        for(int i=1;i<=5;i++){
            int bed=Sample(i/6.0,out bool water);
            if(bed<0)continue;
            if(water)wet++;
            else if(!leftWet&&!rightWet&&bed<Math.Min(left,right))valley++;
        }
        return wet>=2||valley>=3;
    }

    // Protect real wet crossings and continuous supported runs when searching
    // for a better alignment on a different structure along the same link.
    static (int matched,int deck,int wet,int longest) Evidence(HeightField hf,RoutePlan plan,Crossing span){
        int matched=0,deck=0,wet=0,longest=0,run=0;
        var pts=plan.Points;
        for(int i=0;i<pts.Count;i++){
            var q=pts[i];
            if(!Along(span,pts,i)){run=0;continue;}
            matched++;
            if(q.Sub!=Sub.Trestle){run=0;continue;}
            int x=(int)Math.Floor(q.X),z=(int)Math.Floor(q.Z);
            if(!hf.Area.Contains(x,z)){run=0;continue;}
            if(hf.WaterAt(x,z))wet++;
            else if(q.Y-hf.BedAt(x,z)-1<1.75){run=0;continue;}
            deck++;
            longest=Math.Max(longest,++run);
        }
        return (matched,deck,wet,longest);
    }

    internal static bool Preserves(HeightField hf,RoutePlan baseline,RoutePlan trial,Crossing[] spans){
        foreach(var s in spans){
            if(s.Tunnel||!s.International)continue;
            var old=Evidence(hf,baseline,s);
            if(old.matched==0)continue;
            var next=Evidence(hf,trial,s);
            int cap=(int)Math.Ceiling(s.Length);
            // Sparse proximity without a supported deck cannot veto a real bore.
            if((old.matched>=5&&next.matched<5)||next.deck<Math.Min(cap,old.deck)||
               next.wet<Math.Min(cap,old.wet)||next.longest<Math.Min(cap,old.longest))return false;
        }
        return true;
    }
#endif

    // An ordinary mapped bridge may cross a shallow valley or a dry
    // embankment. Provide a low deck only where a sustained run fits the
    // current approach grades. No change to grade limits, water or banks.
    internal static void Profile(HeightField hf,RoutePlan plan,RouteParams rp,Crossing[] spans){
        var pts=plan.Points;
        int n=pts.Count,flat=Math.Max(0,Math.Min(rp.FlatLead,(n-1)/4));
        int a=rp.FlatStart?flat:0,b=n-1-(rp.FlatEnd?flat:0);
        double grade=plan.GradeUsed;
        if(b-a<9||!(grade>0)||grade>rp.MaxGradeLimit+1e-8)return;
        var floor=new double[n];
        Array.Fill(floor,double.NegativeInfinity);
        bool raise=false;
        foreach(var span in spans){
#if CRITICAL
            if(span.Tunnel||span.Elevated||!WorthRetry(hf,span))continue;
            int minSamples=span.Length<8?5:8;
#else
            if(span.Tunnel||span.Elevated||span.Length<8)continue;
            const int minSamples=8;
#endif
            int start=-1;
            for(int i=a+1;i<=b;i++){
                if(i<b&&Along(span,pts,i)){
                    var p=pts[i];
                    int x=(int)Math.Floor(p.X),z=(int)Math.Floor(p.Z);
                    double bed=hf.BedAt(x,z)+1;
                    double top=Math.Min(pts[a].Y+(i-a)*grade,pts[b].Y+(b-i)*grade);
                    if(!hf.WaterAt(x,z)&&bed<=p.Y+1&&top>=bed+DryClearance){
                        if(start<0)start=i;
                        continue;
                    }
                }
                if(start>=0&&i-start>=minSamples){
                    for(int j=start;j<i;j++){
                        var p=pts[j];
                        double bed=hf.BedAt((int)Math.Floor(p.X),(int)Math.Floor(p.Z))+1;
                        double cap=Math.Min(pts[a].Y+(j-a)*grade,pts[b].Y+(b-j)*grade);
                        floor[j]=Math.Max(floor[j],Math.Min(cap,bed+3.25));
                        raise|=floor[j]>p.Y;
                    }
                }
                start=-1;
            }
        }
        if(!raise)return;
        for(int i=a+1;i<b;i++)floor[i]=Math.Max(floor[i],floor[i-1]-grade);
        for(int i=b-1;i>a;i--)floor[i]=Math.Max(floor[i],floor[i+1]-grade);
        // A bore on an adjacent span takes priority over an extra dry deck.
        foreach(var span in spans){
            if(!span.Tunnel)continue;
            for(int i=a+1;i<b;i++)
                if(floor[i]>pts[i].Y&&span.Covers(pts[i]))return;
        }
        for(int i=a+1;i<b;i++){
            var p=pts[i];
            p.Y=Math.Max(p.Y,floor[i]);
            pts[i]=p;
        }
        Viaduct.PreserveLeads(plan,a,b);
    }

    // Classify before native span-limit checks and levelling. The normal
    // water and deep-valley rules remain authoritative everywhere else.
    internal static void Classify(HeightField hf,RoutePlan plan,RouteParams rp,Crossing[] spans){
        var pts=plan.Points;
        foreach(var span in spans){
#if CRITICAL
            if(span.Tunnel||span.Elevated||!WorthRetry(hf,span))continue;
            int minSamples=span.Length<8?5:8;
#else
            if(span.Tunnel||span.Elevated||span.Length<8)continue;
            const int minSamples=8;
#endif
            int start=-1;
            for(int i=0;i<=pts.Count;i++){
                if(i<pts.Count&&pts[i].Sub!=Sub.Tunnel&&Along(span,pts,i)){
                    var p=pts[i];
                    if(p.Y-hf.BedAt((int)Math.Floor(p.X),(int)Math.Floor(p.Z))-1>=DryClearance){
                        if(start<0)start=i;
                        continue;
                    }
                }
                if(start>=0&&i-start>=minSamples){
                    for(int j=start;j<i;j++){
                        var p=pts[j];p.Sub=Sub.Trestle;pts[j]=p;
                    }
                    int lead=Math.Max(0,Math.Min(rp.FlatLead,(pts.Count-1)/4));
                    Viaduct.PreserveLeads(plan,rp.FlatStart?lead:0,pts.Count-1-(rp.FlatEnd?lead:0));
                }
                start=-1;
            }
        }
    }

    // Compare source samples to the candidate, rather than rewarding long
    // detours or loops for having many points inside a structure's corridor.
    internal static double Score(HeightField hf,RoutePlan plan,Crossing[] spans){
        if(spans==null||plan?.Points==null||plan.Points.Count<2)return 0;
        double quality=0,total=0;
        var pts=plan.Points;
        foreach(var span in spans){
            if(span.Tunnel)continue;
            var path=span.Geometry;
            for(int j=1;j<path.Length;j++){
                P a=path[j-1],b=path[j];
                double x=b.X-a.X,z=b.Z-a.Z,len=Math.Sqrt(x*x+z*z);
                int count=(int)Math.Ceiling(len/4);
                for(int k=0;k<count;k++){
                    double u=a.X+x*(k+.5)/count,v=a.Z+z*(k+.5)/count;
                    int nearest=-1;
                    double best=double.PositiveInfinity;
                    for(int i=0;i<pts.Count;i++){
                        var p=pts[i];
                        double d=(p.X-u)*(p.X-u)+(p.Z-v)*(p.Z-v);
                        if(d<best){best=d;nearest=i;}
                    }
                    total+=len/count;
                    if(nearest<0||!Along(span,pts,nearest))continue;
                    var q=pts[nearest];
                    int gx=(int)Math.Floor(q.X),gz=(int)Math.Floor(q.Z);
                    bool deck=q.Sub==Sub.Trestle&&(hf.WaterAt(gx,gz)||q.Y-hf.BedAt(gx,gz)-1>=1.75);
                    quality+=len/count*(deck?1:.5)/(1+best/64);
                }
            }
        }
        return total>0?quality/total:0;
    }

    internal static void Mark(RoutePlan plan,Crossing[] spans){
#if CRITICAL
        var bridges=spans.Where(s=>!s.Tunnel&&!s.Elevated&&s.Length>=(s.International?5:8)).ToArray();
#else
        var bridges=spans.Where(s=>!s.Tunnel&&!s.Elevated&&s.Length>=8).ToArray();
#endif
        if(bridges.Length!=0)Selected.AddOrUpdate(plan,bridges);
    }

    // Native splines need not have uniform sample density. Match final
    // samples to nearby classified rail and to the mapped bridge itself.
    internal static int Supports(RoutePlan plan,HeightField field,List<Vec3d> rail,
                                 List<(Sub sub,int i0,int i1)> runs){
        if(!Selected.TryGetValue(plan,out var spans)||rail.Count<2)return 0;
        var pts=plan.Points;
        var mask=new bool[rail.Count];
        var decks=pts.Where(p=>p.Sub==Sub.Trestle).ToArray();
        if(decks.Length==0)return 0;
        for(int i=0;i<rail.Count;i++){
            var p=rail[i];
            var q=new RoutePoint{X=p.X,Z=p.Z};
            var a=rail[Math.Max(0,i-2)];
            var b=rail[Math.Min(rail.Count-1,i+2)];
            foreach(var span in spans){
                if(!Along(span,q,b.X-a.X,b.Z-a.Z))continue;
                foreach(var d in decks){
                    if((p.X-d.X)*(p.X-d.X)+(p.Z-d.Z)*(p.Z-d.Z)>4)continue;
                    mask[i]=true;
                    break;
                }
                if(mask[i])break;
            }
        }
#if CRITICAL
        int promoted=Viaduct.Promote(field,rail,mask,runs);
        if(spans.Any(s=>s.International))promoted+=ShortDecks(field,plan,rail,mask,runs);
        return promoted;
#else
        return Viaduct.Promote(field,rail,mask,runs);
#endif
    }

#if CRITICAL
    // The standard eight-block rule can discard an entire short bridge,
    // or leave an embankment over a dry bank next to native water trestle.
    // Only convert a sustained fitted run directly over classified track.
    static int ShortDecks(HeightField hf,RoutePlan plan,List<Vec3d> rail,bool[] mask,
                          List<(Sub sub,int i0,int i1)> runs){
        var result=new List<(Sub sub,int i0,int i1)>();
        int added=0;
        void Append(Sub type,int a,int b){
            if(b<a)return;
            if(result.Count>0&&result[^1].sub==type)result[^1]=(type,result[^1].i0,b);
            else result.Add((type,a,b));
        }
        bool Clear(int i){
            if(!mask[i])return false;
            var p=rail[i];
            int x=(int)Math.Floor(p.X),z=(int)Math.Floor(p.Z);
            if(!hf.Area.Contains(x,z)||hf.WaterAt(x,z)||p.Y-.5-hf.BedAt(x,z)-1<2)return false;
            // Reject the margin of a nearby trestle when the closest actual
            // planned sample belongs to fill or a tunnel.
            double best=4;
            bool deck=false;
            foreach(var q in plan.Points){
                double d=(p.X-q.X)*(p.X-q.X)+(p.Z-q.Z)*(p.Z-q.Z);
                if(d>=best)continue;
                best=d;deck=q.Sub==Sub.Trestle;
            }
            return deck;
        }
        foreach(var (type,first,last) in runs){
            if(type!=Sub.Embankment){Append(type,first,last);continue;}
            int cursor=first;
            for(int i=first;i<=last;){
                if(!Clear(i)){i++;continue;}
                int start=i++;
                double length=0;
                while(i<=last&&Clear(i)){
                    double dx=rail[i].X-rail[i-1].X,dz=rail[i].Z-rail[i-1].Z;
                    length+=Math.Sqrt(dx*dx+dz*dz);
                    i++;
                }
                if(i-start<5||length<4.5)continue;
                Append(type,cursor,start-1);
                Append(Sub.Trestle,start,i-1);
                added+=i-start;
                cursor=i;
            }
            Append(type,cursor,last);
        }
        if(added>0){runs.Clear();runs.AddRange(result);}
        return added;
    }
#endif
}
#endif
