using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using EarthTransport.Latvia;
using HarmonyLib;
using rnrworldgen.Logic;
using Vintagestory.API.MathTools;

class BridgeFitTest {
    static void Main(string[] args){
        AppDomain.CurrentDomain.AssemblyResolve+=(_,e)=>{
            string name=new AssemblyName(e.Name).Name+".dll";
            foreach(var dir in args){
                string f=Path.Combine(dir,name);
                if(File.Exists(f))return Assembly.LoadFrom(f);
            }
            return null;
        };
        Run();
    }
    static void Check(bool ok,string label){
        if(!ok)throw new Exception(label);
    }
#if CRITICAL
    static void ShortBridges(){
        var field=new HeightField(new Rect(0,0,480,96));
        var bridge=new Crossing(false,new[]{(237d,48d),(243d,48d)}){International=true};
        var spans=new[]{bridge};
        void Bed(int y,int surface){
            for(int x=0;x<480;x++)for(int z=0;z<96;z++){
                bool channel=x>=237&&x<243;
                field.Set(x,z,channel?y:100,channel?surface:100);
            }
        }
        Bed(100,100);
        Check(!BridgeFit.WorthRetry(field,bridge),"Flat short span");
        Bed(100,101);
        Check(BridgeFit.WorthRetry(field,bridge),"Measured water crossing");
        Bed(99,99);
        Check(BridgeFit.WorthRetry(field,bridge),"Shallow valley");
        bridge.International=false;
        Check(!BridgeFit.WorthRetry(field,bridge),"European bridge reconsidered");
        bridge.International=true;
        Check(!BridgeFit.WorthRetry(field,new Crossing(false,new[]{(238d,48d),(242d,48d)}){International=true}),
              "Sub-minimum span");
        var p=new RouteParams();
        RoutePlan Search(bool fitting){
            Crossing.Active=spans;
            Crossing.Fitting=fitting;
            var plan=RoutePlanner.Plan(field,(40.5,48.5,101),(1,0),(440.5,48.5,101),(1,0),p,RouteMode.East);
            Check(plan.Failure==null&&Crossing.Accept(field,plan,"shallow"),"Native shallow crossing");
            Crossing.Active=null;
            Crossing.Fitting=false;
            return plan;
        }
        var baseline=Search(false);
        var trial=Search(true);
        Check(!baseline.Points.Any(q=>q.Sub==Sub.Trestle),"Baseline changed");
        Check(trial.Points.Count(q=>q.Sub==Sub.Trestle)==6,"Short bridge not classified");
        Check(BridgeFit.Preserves(field,baseline,trial,spans),"Improvement rejected");
        Check(!BridgeFit.Preserves(field,trial,baseline,spans),"Lost bridge not detected");
        Check(trial.GradeUsed==baseline.GradeUsed&&trial.Points.Zip(trial.Points.Skip(1),
            (a,b)=>Math.Abs(a.Y-b.Y)).Max()<=p.MaxGrade+1e-6,"Grade changed");
        var rail=trial.Points.Select(q=>new Vec3d(q.X,q.Y+.5,q.Z)).ToList();
        var runs=new List<(Sub,int,int)>{(Sub.Embankment,0,rail.Count-1)};
        int promoted=BridgeFit.Supports(trial,field,rail,runs);
        Check(promoted==6&&runs.Count==3&&runs[1].Item1==Sub.Trestle,"No short deck");
        Check(runs.Sum(x=>x.Item3-x.Item2+1)==rail.Count,"Broken partition");
        runs.Clear();
        runs.Add((Sub.Tunnel,0,rail.Count-1));
        Check(BridgeFit.Supports(trial,field,rail,runs)==0&&runs.Single().Item1==Sub.Tunnel,"Changed tunnel");
        runs.Clear();
        runs.Add((Sub.Embankment,0,rail.Count-1));
        foreach(var q in rail)q.Y=101;
        Check(BridgeFit.Supports(trial,field,rail,runs)==0,"Insufficient final clearance");
        Console.WriteLine("Critical short crossings and no-loss checks passed");
    }
#endif
    static void Run(){
        var h=new Harmony("earthtransport.test.bridgefit");
        Crossing.Install(h);
        try{
#if CRITICAL
            ShortBridges();
#endif
            foreach(string type in new[]{"baseline","dry","water","reverse","sideways","offset","limited","close","short","strict","viaduct"}){
                var field=new HeightField(new Rect(0,0,480,96));
                for(int x=0;x<480;x++)for(int z=0;z<96;z++){
                    bool water=type=="water"&&x>=235&&x<=245;
                    field.Set(x,z,water?95:100,100);
                }
                var controls=type switch{
                    "offset"=>new[]{(230d,61d),(250d,61d)},
                    "sideways"=>new[]{(240d,38d),(240d,58d)},
                    "reverse"=>new[]{(250d,48d),(230d,48d)},
                    "close"=>new[]{(52d,48d),(74d,48d)},
                    "short"=>new[]{(234d,48d),(240d,48d)},
                    "viaduct"=>new[]{(120d,48d),(360d,48d)},
                    _=>new[]{(230d,48d),(250d,48d)}};
                var spans=new[]{new Crossing(false,controls){Pilot=type=="viaduct",International=type!="baseline"}};
                Crossing.Active=spans;
                Crossing.Roof=8;
                Crossing.Fitting=type!="baseline";
                var p=new RouteParams{MaxTrestleSpan=type=="limited"?10:0};
                if(type=="strict")p.MaxGrade=p.MaxGradeLimit=1d/100;
                var r=RoutePlanner.Plan(field,(40.5,48.5,101),(1,0),(440.5,48.5,101),(1,0),p,RouteMode.East);
                if(r.Failure==null)Crossing.Accept(field,r,type);
                Crossing.Active=null;
                Crossing.Fitting=false;
                if(type=="limited"&&r.Failure!=null)continue;
                Check(r.Failure==null,r.Failure);
                var pts=r.Points;
                int count=pts.Count(q=>q.Sub==Sub.Trestle);
                double score=BridgeFit.Score(field,r,spans);
                Console.WriteLine($"{type} score={score:F3} trestle={count} peak={pts.Max(q=>q.Y)-101:F2}");
                Check(pts.Take(29).Concat(pts.TakeLast(29)).All(q=>q.Y==101),"Moved station leads");
                Check(pts.Zip(pts.Skip(1),(a,b)=>Math.Abs(a.Y-b.Y)).Max()<=r.GradeUsed+1e-6,"Excessive grade");
                Check(pts.All(q=>field.WaterAt((int)q.X,(int)q.Z)==(type=="water"&&q.X>=235&&q.X<246)),
                      "Changed water");
                if(type is "dry" or "reverse" or "water"){
                    Check(count>=8&&score>.65,"Missed bridge");
                }else if(type=="viaduct"){
                    Check(count>=100,"Viaduct regression");
                }else if(type=="limited"){
                    Check(count<=10,"Span limit bypassed");
                }else{
                    Check(count==0&&pts.All(q=>q.Y==101),"Unsubstantiated lift");
                    if(type is "sideways" or "offset")Check(score==0,"Poor match rewarded");
                }
                if(type is not ("dry" or "reverse"))continue;
                var rail=new List<Vec3d>();
                foreach(var q in pts){
                    // Highly uneven sampling tests mapping by position instead of index.
                    if(q.X<200)for(int k=1;k<=4;k++)rail.Add(new Vec3d(q.X-1+k*.2,q.Y+.5,q.Z));
                    rail.Add(new Vec3d(q.X,q.Y+.5,q.Z));
                }
                var runs=new List<(Sub,int,int)>{(Sub.Embankment,0,rail.Count-1)};
                int added=BridgeFit.Supports(r,field,rail,runs);
                Check(added>=8,"No supports after planning scope ended");
                foreach(var (sub,first,last) in runs.Where(x=>x.Item1==Sub.Trestle))
                    Check(rail[first].X>=230&&rail[last].X<=250,"Deck outside mapped span");
                foreach(var q in rail)q.Y=101.5;
                runs.Clear();runs.Add((Sub.Embankment,0,rail.Count-1));
                Check(BridgeFit.Supports(r,field,rail,runs)==0,"No fitted clearance");
            }
        }finally{Crossing.Active=null;Crossing.Fitting=false;h.UnpatchAll(h.Id);}
    }
}
