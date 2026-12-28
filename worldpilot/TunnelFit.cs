#if FIT
using System;
using System.Linq;
using rnrworldgen.Logic;
using End=(double X,double Z,double Y);
using P=(double X,double Z);

namespace EarthTransport.Latvia;

// The caller enables this only on alternate international pilot searches.
// Never move the horizontal path, assign a structure or change RouteParams.
internal static class TunnelFit
{
    const int MinimumRun=8;
    const double MaxDrop=6, Margin=1.0;

    // Try a ridge on the edge of the mapped corridor when the centreline
    // runs through shallow terrain. Gate the uphill approach, the interior
    // and the exit. Obstacles in every opening stay blocked. All coordinates
    // below are longitudinal and lateral to the dominant axis of the link.
    internal static bool Gates(HeightField hf,Crossing span,End a,End b,bool ns)
    {
#if CRITICAL
        if(Crossing.Fitting && span.International && span.Tunnel && span.Length>=24 && span.Length<48)
            return ShortGates(hf,span,a,b,ns);
#endif
        if(!Crossing.Fitting || !span.International || !span.Tunnel || span.Length<48)return false;
        if(a.Y>b.Y)(a,b)=(b,a);
        double start=ns?a.Z:a.X,end=ns?b.Z:b.X;
        int sign=Math.Sign(end-start);
        if(sign==0)return false;
        double U(P p)=>sign*(ns?p.Z:p.X);
        double V(P p)=>ns?p.X:p.Z;
        var path=span.Geometry;
        int step=U(path[0])<U(path[^1])?1:-1;
        int first=step>0?0:path.Length-1,last=path.Length-1-first;
        double low=U(path[first]),high=U(path[last]);
        if(high-low<span.Length*.65 || low-sign*start<34 || sign*end-high<24)return false;
        int entrance=(int)Math.Floor(low)-10,exit=(int)Math.Ceiling(high);
        int inside=(int)Math.Floor(low+.4*(high-low));
        double At(int u){
            for(int j=first;j!=last;j+=step){
                var l=path[j];
                var r=path[j+step];
                if(U(r)<=U(l) || u>U(r))continue;
                return V(l)+(V(r)-V(l))*(u-U(l))/(U(r)-U(l));
            }
            return V(path[last]);
        }
        var area=hf.Area;
        int radius=(int)Math.Clamp(span.Length*.25,6,36);
        int middle=(int)Math.Round(At(inside));
        int Ridge(int v){
            int min=int.MaxValue;
            for(int u=inside-4;u<=inside+4;u++){
                int x=ns?v:sign*u,z=ns?sign*u:v;
                if(!area.Contains(x,z)||hf.WaterAt(x,z)||hf.Blocked[(z-area.Z1)*area.Width+x-area.X1])
                    return int.MinValue;
                min=Math.Min(min,hf.BedAt(x,z)+1);
            }
            return min;
        }
        int left=Ridge(middle-radius),right=Ridge(middle+radius);
        int shift=left>right?-radius:radius;
        double line=a.Y+(b.Y-a.Y)*(inside-sign*start)/Math.Abs(end-start);
        if(Math.Max(left,right)<line+Math.Max(3,Crossing.Roof-2) ||
           Math.Max(left,right)<Ridge(middle)+3)return false;
        int approach=(int)Math.Floor(At(entrance));
        int departure=(int)Math.Floor(V(path[last])+.4*shift);
        bool Contains(int u,int v)=>area.Contains(ns?v:sign*u,ns?sign*u:v);
        if(!Contains(entrance,approach)||!Contains(exit,departure))return false;
        void Gate(int u,int v,int width){
            for(int i=u-3;i<=u+3;i++)
                for(int j=ns?area.X1:area.Z1;j<(ns?area.X2:area.Z2);j++){
                    if(Math.Abs(j-v)<=width || !Contains(i,j))continue;
                    int x=ns?j:sign*i,z=ns?sign*i:j;
                    hf.Blocked[(z-area.Z1)*area.Width+x-area.X1]=true;
                }
        }
        Gate(entrance,approach,3);
        Gate(inside,middle+shift,3);
        Gate(exit,departure,4);
        return true;
    }

#if CRITICAL
    // On short bores the approaches dominate the fitted curve. Cross the
    // ridge obliquely, biasing the higher station's approach toward cover,
    // then let the curve return to the guide at the lower portal. Use the
    // chord for the approach tangent so noisy short end segments do not
    // swing the opening far outside the mapped crossing.
    static bool ShortGates(HeightField hf,Crossing span,End a,End b,bool ns)
    {
        if(a.Y<b.Y)(a,b)=(b,a);
        double start=ns?a.Z:a.X,end=ns?b.Z:b.X;
        int sign=Math.Sign(end-start);
        if(sign==0)return false;
        double U(P q)=>sign*(ns?q.Z:q.X);
        double V(P q)=>ns?q.X:q.Z;
        var first=span.Geometry[0];
        var last=span.Geometry[^1];
        if(U(first)>U(last))(first,last)=(last,first);
        double length=U(last)-U(first);
        if(length<span.Length*.65 || U(first)-sign*start<34 || sign*end-U(last)<34)return false;
        int radius=(int)(span.Length*.25);
        int mid=(int)Math.Round((U(first)+U(last))*.5);
        int center=(int)Math.Round((V(first)+V(last))*.5);
        double slope=(V(last)-V(first))/length;
        var area=hf.Area;
        int X(int u,int v)=>ns?v:sign*u;
        int Z(int u,int v)=>ns?sign*u:v;
        int Ridge(int offset){
            int low=int.MaxValue;
            for(int u=mid-4;u<=mid+4;u++){
                int v=center+offset+(int)Math.Round((u-mid)*slope);
                int x=X(u,v),z=Z(u,v);
                if(!area.Contains(x,z)||hf.WaterAt(x,z)||hf.Blocked[(z-area.Z1)*area.Width+x-area.X1])
                    return int.MinValue;
                low=Math.Min(low,hf.BedAt(x,z)+1);
            }
            return low;
        }
        int left=Ridge(-radius),right=Ridge(radius);
        int shift=left>right?-radius:radius;
        double line=a.Y+(b.Y-a.Y)*(mid-sign*start)/Math.Abs(end-start);
        if(Math.Max(left,right)<line+Math.Max(3,Crossing.Roof-2) ||
           Math.Max(left,right)<Ridge(0)+3)return false;
        int approach=(int)Math.Floor(U(first))-10,exit=(int)Math.Floor(U(last))+10;
        int inlet=(int)Math.Round(V(first)-10*slope)+shift;
        int outlet=(int)Math.Round(V(last));
        if(!area.Contains(X(approach,inlet),Z(approach,inlet)) ||
           !area.Contains(X(exit,outlet),Z(exit,outlet)))return false;
        void Gate(int u,int v){
            for(int i=u-3;i<=u+3;i++)
                for(int j=ns?area.X1:area.Z1;j<(ns?area.X2:area.Z2);j++){
                    if(Math.Abs(j-v)<=3)continue;
                    int x=X(i,j),z=Z(i,j);
                    if(area.Contains(x,z))hf.Blocked[(z-area.Z1)*area.Width+x-area.X1]=true;
                }
        }
        Gate(approach,inlet);
        Gate(mid,center+shift/2);
        Gate(exit,outlet);
        return true;
    }
#endif

    static bool Wet(HeightField hf,int x,int z,int bank)
    {
        for(int u=x-bank;u<=x+bank;u++)
            for(int v=z-bank;v<=z+bank;v++)
                if(!hf.Area.Contains(u,v)||hf.WaterAt(u,v))return true;
        return false;
    }

    // At every sample the minimum feasible height is the highest of all
    // grade cones descending from the two stations and protected samples.
    // Use a pair of linear sweeps rather than checking every pair of points.
    internal static void Apply(HeightField hf,RoutePlan plan,RouteParams rp,
                               int a,int b,Crossing[] spans,int roof)
    {
        if(!Crossing.Fitting || spans==null || !spans.Any(s=>s.Tunnel) ||
           plan.Failure!=null || b-a<=MinimumRun || roof<=0)return;
        var pts=plan.Points;
        double initial=plan.GradeUsed,limit=rp.MaxGradeLimit;
        if(!(initial>0 && limit>=initial && double.IsFinite(limit)))return;
        int n=pts.Count;
        var floor=new double[n];
        var ground=new double[n];
        var ridge=new bool[n];
        floor[a]=pts[a].Y;
        floor[b]=pts[b].Y;
        int potential=0;
        for(int i=a+1;i<b;i++){
            var q=pts[i];
            int x=(int)Math.Floor(q.X),z=(int)Math.Floor(q.Z);
            double h=ground[i]=hf.BedAt(x,z)+1;
            bool bore=false,bridge=false;
            foreach(var span in spans){
                if(!span.Covers(q))continue;
                if(span.Tunnel)bore=true;
                else bridge=true;
            }
            floor[i]=q.Y;
            if(bridge || q.Y-h>=rp.EmbankMax || h-q.Y>=rp.TunnelDepth ||
               Wet(hf,x,z,Math.Max(0,rp.WaterBank)))continue;
            floor[i]=Math.Max(2,q.Y-MaxDrop);
            // Require a real ridge above the line between station leads.
            // An ordinary plain must never become a trench for a mapped bore.
            double line=pts[a].Y+(pts[b].Y-pts[a].Y)*(i-a)/(b-a);
            if(bore && h-line>=3){
                ridge[i]=true;
                if(h-q.Y<roof)potential++;
            }
        }
        if(potential<MinimumRun)return;

        var bound=new double[n];
        var y=new double[n];
        double[] best=null;
        double grade=initial;
        int gain=0;
        // Try the existing budget first. Prefer the shallowest approach
        // that gives the same useful coverage. Only lower a connected run.
        for(int step=0;step<=4;step++){
            double g=initial+(limit-initial)*step/4;
            if(step!=0 && g==initial)break;
            Array.Copy(floor,bound,n);
            for(int i=a+1;i<=b;i++)bound[i]=Math.Max(bound[i],bound[i-1]-g);
            for(int i=b-1;i>=a;i--)bound[i]=Math.Max(bound[i],bound[i+1]-g);
            for(int i=a;i<=b;i++)y[i]=pts[i].Y;
            int start=a+1,added=0;
            for(int i=a+1;i<=b;i++){
                if(ridge[i] && ground[i]-bound[i]>=roof+.25)continue;
                if(i-start>=MinimumRun){
                    for(int j=start;j<i;j++){
                        if(ground[j]-y[j]<roof)added++;
                        y[j]=Math.Min(y[j],Math.Max(bound[j],ground[j]-roof-Margin));
                    }
                }
                start=i+1;
            }
            if(added<MinimumRun || added<=gain)continue;
            // Extend the descent only as far as the available grade needs.
            // No protected sample can be crossed by the upper envelope.
            for(int i=a+1;i<=b;i++)y[i]=Math.Min(y[i],y[i-1]+g);
            for(int i=b-1;i>=a;i--)y[i]=Math.Min(y[i],y[i+1]+g);
            bool valid=true;
            for(int i=a;i<=b;i++){
                if(y[i]<floor[i]-1e-7 || (i>a && Math.Abs(y[i]-y[i-1])>g+1e-7)){
                    valid=false;
                    break;
                }
            }
            if(!valid)continue;
            best??=new double[n];
            Array.Copy(y,best,n);
            grade=g;
            gain=added;
            if(gain==potential)break;
        }
        if(best==null)return;
        for(int i=a+1;i<b;i++){
            var q=pts[i];
            q.Y=Math.Max(floor[i],best[i]);
            pts[i]=q;
        }
        plan.GradeUsed=grade;
    }

    // RnR can straighten adjacent structures *after* classification. Check
    // the returned profile again before a candidate can displace the baseline.
    internal static bool Safe(HeightField hf,RoutePlan plan,RouteParams rp,Crossing[] spans,int roof)
    {
        if(plan?.Failure!=null || plan?.Points==null || plan.Points.Count<2)return false;
        if(spans==null || !spans.Any(s=>s.Tunnel))return true;
        var pts=plan.Points;
        double g=plan.GradeUsed;
        if(!(g>0 && g<=rp.MaxGradeLimit+1e-8) || roof<=0)return false;
        int run=0;
        for(int i=0;i<pts.Count;i++){
            var q=pts[i];
            if(!double.IsFinite(q.Y) || i>0 && Math.Abs(q.Y-pts[i-1].Y)>g+1e-6)return false;
            if(q.Sub!=Sub.Tunnel){run=0;continue;}
            if(++run>rp.MaxTunnelSpan && rp.MaxTunnelSpan>0)return false;
            int x=(int)Math.Floor(q.X),z=(int)Math.Floor(q.Z);
            if(Wet(hf,x,z,Math.Max(0,rp.WaterBank)) || hf.BedAt(x,z)+1-q.Y<roof)return false;
        }
        return true;
    }
}
#endif
