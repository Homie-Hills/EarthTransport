#if RELIEF
using System;
using System.Linq;
using rnrworldgen.Logic;
using P=(double X,double Z);
using End=(double X,double Z,double Y);
namespace EarthTransport.Latvia;

// Last resort on short steep links. Add run by following a slope around
// either side. Never change a station, the height field or the grade ceiling.
internal static class Relief {
#if !REPLAY
    // A yard that shifts toward the opposite yard can take away the run for
    // both bends. Share the spare run between the two station surveys.
    internal static void Reserve(LatviaPlan p,LinkSpec link){
#if CLEARPATH
        // A short untagged bend can share a coastal yard with a second
        // line. Leave the native survey free to find its only dry footprint.
        if(!p.Structures.ContainsKey(link.Key) && !p.ShortBridges.ContainsKey(link.Key)){
#if APPROACH
            // A terminal has just one way out. Losing room for that turn
            // strands the station even if there is no mapped bridge.
            bool EndOfLine(string key){
                int count=0;
                foreach(string d in new[]{"NorthLink","WestLink","SouthLink","EastLink"})
                    if(p.Exits.ContainsKey((key,d)))count++;
                return count==1;
            }
            if(!EndOfLine(link.From.Key) && !EndOfLine(link.To.Key))return;
#else
            return;
#endif
        }
#endif
        var (x,z,u,v)=link.Ends();
        int run=link.NS?v-z:u-x,side=Math.Abs(link.NS?u-x:v-z);
        if(run>=128||side<run*.55)return;
        int half=Math.Max(0,(run-Math.Max(96,side+24))/2);
        void Limit(string key,int i){
            if(!p.SurveyLimits.TryGetValue(key,out var values))
                p.SurveyLimits.Add(key,values=new[]{96,96,80,80});
            values[i]=Math.Min(half,values[i]);
        }
        int axis=link.NS?2:0;
        Limit(link.From.Key,axis+1);
        Limit(link.To.Key,axis);
    }
#endif
    internal static RoutePlan Recover(HeightField hf,bool[] original,End a,P ad,End b,P bd,
                                      RouteParams rp,string key,P[] trace,double mapped,double direct,bool shorten=false){
        double rise=Math.Abs(b.Y-a.Y);
#if REFINEMENT
        if(direct>350 || original.Length>420000 || rp.MaxGradeLimit<(shorten?.06:.099) ||
#else
        if(direct>350 || original.Length>420000 || rp.MaxGradeLimit<.099 ||
#endif
           rise<Math.Max(5,(direct-2*rp.FlatLead)*rp.MaxGradeLimit))return null;
        bool ns=Math.Abs(ad.Z)>Math.Abs(ad.X);
        double u=ns?(a.Z+b.Z)*.5:(a.X+b.X)*.5, v=ns?(a.X+b.X)*.5:(a.Z+b.Z)*.5;
        double along=ns?Math.Abs(a.Z-b.Z):Math.Abs(a.X-b.X);
        if(along<50)return null;
        var field=hf.Area;
        var spans=Crossing.Active;
        double maxLength=Math.Max(mapped,direct)*1.65+40;
        double needed=rise/Math.Min(.1,rp.MaxGradeLimit)+20;
        if(needed>maxLength)return null;
        double height=Math.Sqrt(Math.Max(0,needed*needed-direct*direct))*.5;
#if REFINEMENT
        // Intersect the ellipse of paths with the required length with the
        // gate axis. Off-axis exits can need much less offset than a right triangle.
        double transverse=ns?Math.Abs(a.X-b.X):Math.Abs(a.Z-b.Z);
        double min=Math.Max(22,height*direct/Math.Sqrt(along*along+
            transverse*transverse*4*height*height/(needed*needed)));
#else
        double min=Math.Max(22,height*direct/along);
#endif
        var center=(X:(a.X+b.X)*.5,Z:(a.Z+b.Z)*.5);
        double Error(double d)=>Guide.Offset(ns?(center.X+d,center.Z):(center.X,center.Z+d),trace);
        double sign=Error(min)<=Error(-min)?1:-1;
        var prior=hf.Blocked.ToArray();
        RoutePlan best=null;
        double value=double.MaxValue;
        try{
            Crossing.Fitting=true;
#if REFINEMENT
            // A very long existing loop can be shortened by bending twice.
            // Keep useful monotone grades without moving a protected endpoint.
            bool two=min>124&&along>=96;
            foreach(double shift in two?new[]{82d,94,106,116}:new[]{min+9,min+1,min+21,min+34}){
#else
            foreach(double shift in new[]{min+9,min+23,min+39}){
#endif
                if(shift>124)continue;
                foreach(double side in new[]{sign,-sign}){
                    original.CopyTo(hf.Blocked,0);
                    bool Fence(double at,double mid){
                    if(!field.Contains((int)(ns?mid:at),(int)(ns?at:mid)))return false;
                    for(int i=(int)at-3;i<=(int)at+3;i++){
                        for(int j=ns?field.X1:field.Z1;j<(ns?field.X2:field.Z2);j++){
                            int x=ns?j:i,z=ns?i:j;
                            if(Math.Abs(j-mid)>5&&field.Contains(x,z))
                                hf.Blocked[(z-field.Z1)*field.Width+x-field.X1]=true;
                        }
                    }
                    return true;
                    }
#if REFINEMENT
                    if(two){
                        double start=ns?a.X:a.Z,end=ns?b.X:b.Z;
                        if(!Fence(u-along/6,(2*start+end)/3+side*shift)||
                            !Fence(u+along/6,(start+2*end)/3-side*shift))continue;
                    }else
#endif
                    if(!Fence(u,v+side*shift))continue;
                    var r=rp.Copy();
                    r.Loops=false;r.Lead=6;r.FlatLead=10;r.Grid=2;r.NodeSpacing=8;
#if REFINEMENT
                    // A six-block lead can still end inside a protected yard.
                    // Extend it beyond the reservation without clearing its cells.
                    bool Blocked(End at,P dir,int sign){
                        int x=(int)(at.X+6*dir.X*sign),z=(int)(at.Z+6*dir.Z*sign);
                        return !field.Contains(x,z)||original[(z-field.Z1)*field.Width+x-field.X1];
                    }
                    if(Blocked(a,ad,1)||Blocked(b,bd,-1)){r.Lead=16;r.FlatLead=20;}
#endif
                    r.MinRadius=Math.Min(24,r.MinRadius);r.MaxGradeLimit=Math.Min(.1,rp.MaxGradeLimit);
                    var trial=RoutePlanner.Plan(hf,a,ad,b,bd,r,RouteMode.Free);
#if REPLAY
                    if(trial?.Failure==null&&trial?.Points?.Count>=2){
                        var y=trial.Points;
                        Console.WriteLine($"relief grade {trial.GradeUsed} vs {y.Zip(y.Skip(1),(u,v)=>Math.Abs(u.Y-v.Y)).Max()} tunnel clearance {y.Where(q=>q.Sub==Sub.Tunnel).Select(q=>hf.BedAt((int)q.X,(int)q.Z)+1-q.Y).DefaultIfEmpty(0).Min()}");
                    }
                    Console.WriteLine($"relief {side*shift} {trial?.Failure} L={trial?.Length} safe={TunnelFit.Safe(hf,trial,r,spans,Crossing.Roof)}");
#endif
                    if(trial?.Points==null||trial.Nodes.Count<2||trial.Failure!=null||
                       trial.Length>maxLength||trial.GradeUsed>r.MaxGradeLimit+1e-8||
                       RoutePlanner.CrossesItself(trial)||!TunnelFit.Safe(hf,trial,r,spans,Crossing.Roof)||
                       !Crossing.Accept(hf,trial,key,true))continue;
                    var dist=trial.Points.Select(q=>Guide.Offset((q.X,q.Z),trace)).ToArray();
#if REPLAY
                    Console.WriteLine($"offset {dist.Max()} avg {dist.Average()}");
#endif
                    if(dist.Max()>100||dist.Average()>50)continue;
                    double cost=dist.Average()+.25*dist.Max()+.075*trial.Length;
                    if(cost>=value)continue;
                    best=trial;value=cost;
                }
                if(best!=null)break;
            }
            if(best==null||!Crossing.Accept(hf,best,key))return null;
            var off=best.Points.Select(q=>Guide.Offset((q.X,q.Z),trace)).ToArray();
            LatviaPlan.Current.Log($"Route {key} grade recovery mean={off.Average():F1} max={off.Max():F1} blocks");
            return best;
        }finally{
            Crossing.Fitting=false;prior.CopyTo(hf.Blocked,0);
        }
    }
}
#endif
