#if FIT
using System;
using System.Linq;
using System.Collections.Generic;
using rnrworldgen.Logic;
using P=(double X,double Z);
using End=(double X,double Z,double Y);

namespace EarthTransport.Latvia;

// Keep the first accepted route as a fallback. Alternatives run on copies
// of the original survey mask and pass through the same native planner.
internal static class Fit {
    sealed record Score(double Mean,double Peak,double P95,double Quality,int[] Match,int[] Built);
    static Score Measure(HeightField hf,RoutePlan plan,P[] guide){
        var spans=Crossing.Active;
        var pts=plan.Points;
        var distances=pts.Select(q=>Guide.Offset((q.X,q.Z),guide)).ToArray();
        var errors=plan.Nodes.Select(i=>distances[i]).OrderBy(x=>x).ToArray();
        var match=new int[spans.Length];
        var built=new int[spans.Length];
        double quality=0;
        for(int j=0;j<spans.Length;j++){
            var span=spans[j];
            var type=span.Tunnel?Sub.Tunnel:Sub.Trestle;
            foreach(var pt in pts){
                if(!span.Covers(pt))continue;
                match[j]++;
                if(pt.Sub==type)built[j]++;
            }
            // Cap credit by mapped length. Do not reward extra track inside a buffer.
            quality+=Math.Min(span.Length,built[j])*3+Math.Min(span.Length,match[j])*.35;
        }
        quality+=BridgeFit.Score(hf,plan,spans)*16;
        double mean=distances.Average();
        return new Score(mean,distances.Max(),errors[(errors.Length-1)*95/100],
            quality-.5*mean,match,built);
    }
    // Fence only a thin cross section perpendicular to the direction of
    // travel. Let the native search choose curves and approach the opening.
    static bool Gate(HeightField hf,Crossing s,End a,End b,bool ns,int radius,int offset=0,bool along=false){
        var vertices=s.Geometry;
        var start=vertices[0];var end=vertices[^1];
        double x=(start.X+end.X)*.5,z=(start.Z+end.Z)*.5;
#if CRITICAL
        if(along){
            // A curved or clipped OSM span's endpoint chord can miss its ridge.
            // Choose the guide point nearest the middle along the station axis.
            double mid=ns?(a.Z+b.Z)*.5:(a.X+b.X)*.5, best=double.MaxValue;
            for(int i=1;i<vertices.Length;i++){
                var l=vertices[i-1];var r=vertices[i];
                double lo=ns?l.Z:l.X,hi=ns?r.Z:r.X;
                double t=hi==lo?.5:Math.Clamp((mid-lo)/(hi-lo),0,1);
                double d=Math.Abs(lo+t*(hi-lo)-mid);
                if(d>=best)continue;
                best=d;x=l.X+t*(r.X-l.X);z=l.Z+t*(r.Z-l.Z);
            }
        }
#endif
        double u=ns?z:x,v=(ns?x:z)+offset;
        if(u-Math.Min(ns?a.Z:a.X,ns?b.Z:b.X)<12||
           Math.Max(ns?a.Z:a.X,ns?b.Z:b.X)-u<12)return false;
        var area=hf.Area;
        if(!area.Contains((int)x,(int)z))return false;
        for(int i=(int)u-3;i<=(int)u+3;i++)
            for(int j=ns?area.X1:area.Z1;j<(ns?area.X2:area.Z2);j++){
                int gx=ns?j:i,gz=ns?i:j;
                if(Math.Abs(j-v)>radius&&area.Contains(gx,gz))hf.Blocked[(gz-area.Z1)*area.Width+gx-area.X1]=true;
            }
        return true;
    }

#if CRITICAL
    // Source geometry stays unchanged. For a tiny wet crossing only, test a
    // minimum-length native deck centred on the tag, along its original axis.
    internal static Crossing WetHint(HeightField hf,Crossing s){
        if(!s.International||s.Tunnel||s.Length>=5||s.Length<.5)return null;
        var a=s.Geometry[0];var b=s.Geometry[^1];
        double dx=b.X-a.X,dz=b.Z-a.Z,n=Math.Sqrt(dx*dx+dz*dz);
        if(n<s.Length*.95)return null;
        double x=(a.X+b.X)*.5,z=(a.Z+b.Z)*.5;
        P At(double t)=>(x+t*dx/n,z+t*dz/n);
        bool Wet(double t){
            var q=At(t);
            int i=(int)Math.Floor(q.X),j=(int)Math.Floor(q.Z);
            return hf.Area.Contains(i,j)&&hf.WaterAt(i,j);
        }
        if(!Wet(0)||(!Wet(-1)&&!Wet(1)))return null;
        var cells=new[]{-1d,0,1d}.Where(Wet).Select(t=>At(t)).Select(q=>((int)q.X,(int)q.Z)).Distinct();
        if(cells.Count()<2)return null;
        return new Crossing(false,new[]{At(-3),At(3)}){International=true};
    }
    // Called only when every ordinary corridor and the short-route retries
    // failed. A displaced portal can put the entire bore outside those masks.
    internal static RoutePlan Recover(HeightField hf,bool[] original,End a,P ad,End b,P bd,
                                      RouteParams rp,string key,P[] trace,double mapped,double direct){
        var spans=Crossing.Active;
        if(spans==null||!spans[0].International||direct>520||original.Length>330000)return null;
        var targets=spans.Where(s=>s.Tunnel&&s.Length>=50).OrderByDescending(s=>s.Length).Take(2);
        bool ns=Math.Abs(ad.Z)>Math.Abs(ad.X);
        try{
            Crossing.Fitting=true;
            foreach(var target in targets){
                foreach(var (width,along) in new[]{(5,false),(5,true),(10,true)}){
                    original.CopyTo(hf.Blocked,0);
                    if(!Gate(hf,target,a,b,ns,width,along:along))continue;
                    foreach(int lead in new[]{8,16,6}){
                        var r=rp.Copy();
                        r.Loops=false;r.Lead=lead;r.FlatLead=lead+4;r.Grid=2;
                        r.NodeSpacing=8;r.MinRadius=Math.Min(24,r.MinRadius);
                        r.Taut=false;

                        var trial=RoutePlanner.Plan(hf,a,ad,b,bd,r,RouteMode.Free);
#if REPLAY
                        if(trial?.Points?.Count>1&&trial.Nodes?.Count>=2){
                            var diag=Measure(hf,trial,trace);
                            Console.WriteLine($"bypass gate={width}/{along} lead={lead} L={trial.Length} mean={diag.Mean:F1} peak={diag.Peak:F1} matches={string.Join(",",diag.Match)} classified={string.Join(",",diag.Built)} safe={TunnelFit.Safe(hf,trial,r,spans,Crossing.Roof)} {trial.Failure}");
                        }else Console.WriteLine($"bypass lead={lead} {trial?.Failure}");
#endif
                        if(trial?.Points==null||trial.Nodes.Count<2||trial.Failure!=null||
                           trial.Length>Math.Max(mapped,direct)*1.65+40||RoutePlanner.CrossesItself(trial)||
                           !TunnelFit.Safe(hf,trial,r,spans,Crossing.Roof))continue;
                        var score=Measure(hf,trial,trace);
                        double limit=Math.Max(65,Math.Max(Guide.Offset((a.X,a.Z),trace),Guide.Offset((b.X,b.Z),trace))+24);
#if REFINEMENT
                        // On a clipped, curved bore longer than the portal run,
                        // permit the normal fine-grid ceiling only when most of
                        // the mapped span is followed and mean error stays low.
                        if(along && target.Length>direct && score.Mean<=32 && trial.Length<=mapped*1.55 &&
                           score.Match[Array.IndexOf(spans,target)]>=target.Length*.6)limit=Math.Max(80,limit);
#endif
                        if(score.Peak>limit||!Crossing.Accept(hf,trial,key,true))continue;
                        if(!Crossing.Accept(hf,trial,key))continue;
                        LatviaPlan.Current.Log($"Route {key} ridge recovery width={width} lead={lead} mean={score.Mean:F1} max={score.Peak:F1} blocks");
                        return trial;
                    }
                }
            }
            return null;
        }finally{Crossing.Fitting=false;original.CopyTo(hf.Blocked,0);}
    }
    internal static RoutePlan Choose(HeightField hf,bool[] original,End a,P ad,End b,P bd,
                                      RouteParams rp,RouteMode mode,string key,P[] trace,RoutePlan baseline){
        var saved=Crossing.Active;
        try{
            if(saved==null&&LatviaPlan.Current.ShortBridges.TryGetValue(key,out var hints)){
                var wet=hints.Select(s=>WetHint(hf,s)).Where(s=>s!=null).ToArray();
                if(wet.Length==0)return baseline;
                Crossing.Active=wet;
            }
            return Select(hf,original,a,ad,b,bd,rp,mode,key,trace,baseline,saved==null);
        }finally{Crossing.Active=saved;}
    }
    static RoutePlan Select(HeightField hf,bool[] original,End a,P ad,End b,P bd,
                            RouteParams rp,RouteMode mode,string key,P[] trace,RoutePlan baseline,bool hintsOnly){
#else
    internal static RoutePlan Choose(HeightField hf,bool[] original,End a,P ad,End b,P bd,
                                      RouteParams rp,RouteMode mode,string key,P[] trace,RoutePlan baseline){
#endif
        var spans=Crossing.Active;
        if(spans==null||spans.Length==0||!spans[0].International||baseline.Nodes.Count<2||
           baseline.Length>1200||original.Length>1400000)return baseline;
        var prior=hf.Blocked.ToArray();
        try{
            var initial=Measure(hf,baseline,trace);
            var targets=Enumerable.Range(0,spans.Length).Where(i=>
#if CRITICAL
                BridgeFit.WorthRetry(hf,spans[i])&&
#else
                spans[i].Length>=8&&
#endif
                initial.Built[i]<spans[i].Length*.8).OrderByDescending(i=>spans[i].Length-initial.Built[i]).Take(2).ToArray();
            if(targets.Length==0)return baseline;
            var chosen=baseline;var best=initial;
            string label="baseline";
            Crossing.Fitting=true;
            void Test(string description,RouteParams settings,RouteMode direction){
                var trial=RoutePlanner.Plan(hf,a,ad,b,bd,settings,direction);
                if(trial?.Points==null||trial.Nodes.Count<2||trial.Failure!=null||RoutePlanner.CrossesItself(trial)){
#if REPLAY
                    Console.WriteLine($"  {description} fail {trial?.Failure}");
#endif
                    return;
                }
                if(trial.Length>baseline.Length*1.15+8)return;
                var score=Measure(hf,trial,trace);
                bool valid=TunnelFit.Safe(hf,trial,settings,spans,Crossing.Roof)&&Crossing.Accept(hf,trial,key,true);
#if REPLAY
                Console.WriteLine($"  {description} L={trial.Length:F0} grade={trial.GradeUsed:F3} mean={score.Mean:F1} max={score.Peak:F1} p95={score.P95:F1} [{string.Join(",",score.Match)}] [{string.Join(",",score.Built)}] valid={valid}");
#endif
                if(!valid||score.Quality<=best.Quality+1||score.Mean>initial.Mean+2||
                    score.Peak>initial.Peak+5||score.P95>initial.P95+5)return;
#if CRITICAL
                if(!BridgeFit.Preserves(hf,baseline,trial,spans))return;
                if(hintsOnly){
                    int WetCount(RoutePlan link,Crossing span)=>link.Points
                        .Where(q=>q.Sub==Sub.Trestle&&span.Covers(q)&&hf.WaterAt((int)q.X,(int)q.Z))
                        .Select(q=>((int)q.X,(int)q.Z)).Distinct().Count();
                    if(score.Mean>initial.Mean||!Enumerable.Range(0,spans.Length).Any(i=>
                        score.Built[i]>initial.Built[i]&&WetCount(trial,spans[i])>Math.Max(1,WetCount(baseline,spans[i]))))return;
                }
#endif
                bool improves=false;
                for(int i=0;i<spans.Length;i++){
                    if(score.Built[i]<initial.Built[i]||
                       (initial.Match[i]>=5&&score.Match[i]<Math.Min(initial.Match[i],(int)(spans[i].Length*.75))))return;
                    improves|=score.Built[i]>initial.Built[i] || score.Match[i]>=initial.Match[i]+5;
                }
                if(!improves)return;
                // If only horizontal alignment improved, the guide error must
                // decrease as well. Never trade a built crossing for proximity.
                if(score.Built.Sum()==initial.Built.Sum()&&score.Mean>=initial.Mean)return;
                best=score;chosen=trial;label=description;
            }
            Test("profile",rp.Copy(),mode);
            var fine=rp.Copy();
            fine.Loops=false;fine.Lead=Math.Min(fine.Lead,8);fine.FlatLead=Math.Min(fine.FlatLead,12);
            fine.Grid=Math.Min(fine.Grid,4);
            prior.CopyTo(hf.Blocked,0);
            Test("approach",fine.Copy(),mode);
            // Avoid fine, unrestricted searches on long links or wide surveys.
            // The original planner and the two directional retries still apply.
            bool local=baseline.Length<=520&&original.Length<=330000;
            foreach(int id in targets){
                prior.CopyTo(hf.Blocked,0);
                bool ns=Math.Abs(b.Z-a.Z)>Math.Abs(b.X-a.X);
                if(!Gate(hf,spans[id],a,b,ns,5))continue;
                Test("gate"+id,fine.Copy(),mode);
                if(!local)continue;
                var free=fine.Copy();
                free.Grid=2;
                Test("turn"+id,free,RouteMode.Free);
                if(spans[id].Tunnel){
                    var longer=free.Copy();
                    longer.Lead=Math.Min(rp.Lead,16);longer.FlatLead=Math.Min(rp.FlatLead,20);
                    Test("lead"+id,longer,RouteMode.Free);
                    original.CopyTo(hf.Blocked,0);
                    if(TunnelFit.Gates(hf,spans[id],a,b,ns)){
                        var bore=longer.Copy();
                        bore.Taut=false;bore.HeightCost=0;
                        Test("bore"+id,bore,RouteMode.Free);
                    }
                    // Look for genuine cover on either side of the centreline.
                    int shift=(int)Math.Min(16,spans[id].Length*.19);
                    if(shift>=5&&best.Built[id]<spans[id].Length*.5){
                        foreach(int dx in new[]{-shift,shift}){
                            const int rad=4;
                            prior.CopyTo(hf.Blocked,0);
                            if(!Gate(hf,spans[id],a,b,ns,rad,dx))continue;
                            foreach(int i in targets)if(i!=id&&initial.Match[i]>0)
                                Gate(hf,spans[i],a,b,ns,rad);
                            Test($"ridge{id}/{dx}/{rad}",longer.Copy(),RouteMode.Free);
                        }
                    }
                }
            }
            if(chosen!=baseline){
                LatviaPlan.Current.Log($"Fit {key} {label} matched {string.Join(",",initial.Match)} -> {string.Join(",",best.Match)}, structures {string.Join(",",initial.Built)} -> {string.Join(",",best.Built)}");
#if CRITICAL
                if(hintsOnly){
                    LatviaPlan.Current.Log($"Wet bridge hint {key}, {best.Built.Sum()} classified samples");
                    if(!Crossing.Accept(hf,chosen,key,true))return baseline;
                }else
#endif
                if(!Crossing.Accept(hf,chosen,key))return baseline;
            }
            return chosen;
        }catch(Exception e){
            LatviaPlan.Current.Log($"Fit retained original {key}: {e.Message}");
            return baseline;
        }finally{
            Crossing.Fitting=false;
            prior.CopyTo(hf.Blocked,0);
        }
    }
}
#endif
