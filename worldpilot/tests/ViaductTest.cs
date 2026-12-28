using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using EarthTransport.Latvia;
using HarmonyLib;
using rnrworldgen.Logic;
using Vintagestory.API.MathTools;

namespace EarthTransport.Latvia {
    sealed class LatviaPlan {
        internal static readonly LatviaPlan Current=new();
        internal int Scale=10;
        internal readonly Dictionary<(string,string),LinkSpec> Exits=new();
        internal readonly Dictionary<string,Crossing[]> Structures=new();
        internal readonly Dictionary<string,(double X,double Z)[]> Tracks=new();
        internal void Log(string msg)=>Console.WriteLine(msg);
    }
}

class ViaductTest {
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
    static void Run(){
        var h=new Harmony("earthtransport.test.viaduct");
        Crossing.Install(h);
        try{
            var trace=new (double,double)[]{(0,0),(30,0),(30,80)};
            Check(Viaduct.Approach(trace,(30,30),true)==60,"Bend approach");
            Check(Viaduct.Approach(trace,(30,30),false)==50,"Reverse approach");
            Check(double.IsInfinity(Viaduct.Approach(trace,(10,20),true)),"Unrelated guide");
            Check(Viaduct.NeededLift(0,233,233,100)==3,"Unseen elevation");
            Check(Viaduct.NeededLift(58,100,100,100)==2,"Approach consumes one block of lift");
            Check(Viaduct.NeededLift(118,100,100,100)==0,"Long approach needs no lift");
            Check(Viaduct.NeededLift(0,97,100,100)==0,"Existing clearance");
            Check(Viaduct.NeededLift(0,101,101,104)==0,"Sea floor already covers deck");
            var survey=new HeightField(new Rect(0,0,320,128));
            for(int x=0;x<320;x++)for(int z=0;z<128;z++)survey.Set(x,z,164,164);
            survey.Set(80,40,177,177);
            Check(Viaduct.ApproachLevel(survey,80,40,false,1,10)==165,"Median terrain level");
            Check(Viaduct.ApproachLevel(survey,330,40,false,1,10)==10,"Missing survey fallback");
            var site=new StationSpec{CellX=1,CellZ=1,X=80,Z=40};
            var other=new StationSpec{CellX=2,CellZ=1,X=252,Z=40};
            var link=new LinkSpec{From=site,To=other};
            var plan=LatviaPlan.Current;
            plan.Exits.Add((site.Key,"EastLink"),link);
            plan.Exits.Add((other.Key,"WestLink"),link);
            plan.Tracks[link.Key]=new (double,double)[]{(80,40),(252,40)};
            var bridge=new Crossing(false,new (double,double)[]{(80,40),(252,40)});
            plan.Structures[link.Key]=new[]{bridge};
            Check(Viaduct.Lift(plan,site,165,100,survey)==0,"Unmarked station");
            bridge.Pilot=true;
            Check(Viaduct.Lift(plan,site,165,100,survey)==3,"Measured station lift");
            Check(Viaduct.Lift(plan,other,166,100,survey)==2,"Measured opposite lift");
            Check(Viaduct.Lift(plan,other,166,100)==3,"Unplaced forecast");
            plan.Scale=25;
            Check(Viaduct.Lift(plan,site,165,100,survey)==0,"Other scale");
            plan.Scale=10;
            foreach(string type in new[]{"untagged","flat","ridge","short","limited","strict","lifted","offset"}){
                var field=new HeightField(new Rect(0,0,320,128));
                for(int x=0;x<320;x++)for(int z=0;z<128;z++){
                    int ground=type=="ridge"&&x>119&&x<175?111:110;
                    field.Set(x,z,ground,ground);
                }
                bool pilot=type!="untagged";
                Crossing.Roof=8;
                Crossing.Active=type=="offset"
                    ?new[]{new Crossing(false,new (double,double)[]{(110,5),(200,5)}){Pilot=true}}
                    :type=="short"?new[]{new Crossing(false,new (double,double)[]{(110,64),(140,64)}){Pilot=true}}
                    :new[]{
                        new Crossing(false,new (double,double)[]{(8,64),(145,64)}){Pilot=pilot},
                        new Crossing(false,new (double,double)[]{(155,64),(313,64)}){Pilot=pilot}};
                var p=new RouteParams{MaxTrestleSpan=type=="limited"?10:0};
                if(type=="strict")p.MaxGradeLimit=1.0/30;
                int y=type=="lifted"?114:111;
                var r=RoutePlanner.Plan(field,(40.5,64.5,y),(1,0),(272.5,64.5,y),(1,0),p,RouteMode.East);
                if(r.Failure==null)Crossing.Accept(field,r,type);
                Console.WriteLine(type+" "+r.Describe());
                var pts=r.Points;
                var mask=pts.Select(q=>q.Sub==Sub.Trestle).ToArray();
                if(type=="limited"){
                    Check(r.Failure!=null||!mask.Skip(10).Where((_,i)=>mask.Skip(i).Take(11).All(x=>x)).Any(),
                        "Span limit bypassed");
                    continue;
                }
                Check(r.Failure==null,r.Failure);
                Check(pts.Take(29).Concat(pts.TakeLast(29)).All(q=>q.Y==y),"Moved station leads");
                double grade=pts.Zip(pts.Skip(1),(a,b)=>Math.Abs(a.Y-b.Y)).Max();
                Check(grade<=Math.Min(.05,p.MaxGradeLimit)+1e-6,"Grade too steep");
                if(!pilot||type=="short"||type=="offset"){
                    Check(!mask.Any(v=>v)&&pts.All(q=>q.Y==111),"Unexpected raised approach");
                    Check(r.GradeUsed==p.MaxGrade,"Unused grade relaxation");
                    continue;
                }
                if(type=="lifted"){
                    Check(r.GradeUsed==p.MaxGrade,"Already elevated flat route needs no steeper grade");
                    Check(mask.Count(v=>v)>=200,"Shortened elevated deck");
                }
                var rail=pts.Select(q=>new Vec3d(q.X,q.Y+.5,q.Z)).ToList();
                var runs=new List<(Sub,int,int)>{(Sub.Embankment,0,rail.Count-1)};
                int changed=Viaduct.Promote(field,rail,mask,runs);
                Check(changed>=8,"Missing supported deck");
                Check(runs.Sum(s=>s.Item3-s.Item2+1)==rail.Count,"Run partition changed");
                var ends=type=="lifted"?Sub.Trestle:Sub.Embankment;
                Check(runs.First().Item1==ends&&runs.Last().Item1==ends,"Station supports");
                foreach(var q in rail)q.Y=111.5;
                runs.Clear();
                runs.Add((Sub.Embankment,0,rail.Count-1));
                Check(Viaduct.Promote(field,rail,mask,runs)==0,"Fitted rail too low for a bridge");
            }
        }finally{Crossing.Active=null;h.UnpatchAll(h.Id);}
    }
}
