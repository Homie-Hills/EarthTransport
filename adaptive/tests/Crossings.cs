using System;
using System.IO;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using rnrworldgen.Logic;
using EarthTransport.Latvia;

namespace EarthTransport.Latvia {
    sealed class LatviaPlan {
        internal static readonly LatviaPlan Current=new();
        internal void Log(string msg)=>Console.WriteLine(msg);
    }
}
class Crossings {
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
    static void Run(){
        var h=new Harmony("earthtransport.test.earthworks");
        Crossing.Install(h);
        try{
            foreach(string type in new[]{"ridge","shallow","gully","water","limited"}){
                bool bore=type=="ridge"||type=="shallow"||type=="limited";
                var field=new HeightField(new Rect(0,0,480,96));
                for(int x=0;x<480;x++)for(int z=0;z<96;z++){
                    int level=100;
                    if(x>=160&&x<=320)level+=type switch{"shallow"=>1,"gully"=>-4,"water"=>-10,_=>20};
                    field.Set(x,z,level,type=="water"?100:level);
                }
                Crossing.Roof=8;
                Crossing.Active=new[]{new Crossing(bore,new (double,double)[]{(160,48),(320,48)})};
                var p=new RouteParams{MaxTunnelSpan=type=="limited"?30:0};
                var r=RoutePlanner.Plan(field,(40.5,48.5,101),(1,0),(440.5,48.5,101),(1,0),p,RouteMode.East);
                if(r.Failure==null)Crossing.Accept(field,r,type);
                Console.WriteLine(type+" "+r.Describe());
                if(type=="limited"){
                    if(r.Failure==null)throw new Exception("Span limit bypassed");
                    continue;
                }
                if(r.Failure!=null)throw new Exception(r.Failure);
                int count=r.Points.Count(q=>q.Sub==(bore?Sub.Tunnel:Sub.Trestle));
                if(type=="shallow"?count!=0:count<100)throw new Exception("Unexpected span "+count);
                if(r.Points[0].Y!=101||r.Points[^1].Y!=101)throw new Exception("Moved portals");
                if(r.Points.Zip(r.Points.Skip(1),(a,b)=>Math.Abs(a.Y-b.Y)).Max()>p.MaxGradeLimit+1e-6)
                    throw new Exception("Grade too steep");
            }
        }finally{Crossing.Active=null;h.UnpatchAll(h.Id);}
    }
}
