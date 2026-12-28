using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using EarthTransport.Latvia;
using HarmonyLib;
using rnrworldgen.Logic;

namespace EarthTransport.Latvia {
    // Isolate vertical bore fitting from the independent bridge trial.
    static class BridgeFit {
        internal static void Profile(HeightField h,RoutePlan p,RouteParams r,Crossing[] s){}
        internal static void Classify(HeightField h,RoutePlan p,RouteParams r,Crossing[] s){}
        internal static void Mark(RoutePlan p,Crossing[] s){}
        internal static int Supports(RoutePlan p,HeightField h,List<Vintagestory.API.MathTools.Vec3d> v,
                                     List<(Sub,int,int)> runs)=>0;
    }
    sealed class LatviaPlan {
        internal static readonly LatviaPlan Current=new();
        internal int Scale=10;
        internal readonly Dictionary<(string,string),LinkSpec> Exits=new();
        internal readonly Dictionary<string,Crossing[]> Structures=new();
        internal readonly Dictionary<string,(double X,double Z)[]> Tracks=new();
        internal void Log(string msg)=>Console.WriteLine(msg);
    }
}

class TunnelFitTest {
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
    static void Check(bool ok,string msg){
        if(!ok)throw new Exception(msg);
    }
    static void CheckShortGates(){
        foreach(bool ns in new[]{true,false})
        foreach(bool reverse in new[]{true,false})
        foreach(string mode in new[]{"ridge","flat","wet","obstacle","European","baseline","portal","short","bridge"}){
            var field=new HeightField(new Rect(0,0,256,256));
            int X(int u,int v)=>ns?v:u;
            int Z(int u,int v)=>ns?u:v;
            for(int u=0;u<256;u++)for(int v=0;v<256;v++){
                int bed=200+(mode!="flat" && v==120 && Math.Abs(u-128)<=5?12:0);
                field.Set(X(u,v),Z(u,v),bed,mode=="wet"&&v==120?bed+1:bed);
            }
            int obstacle=Z(128,mode=="obstacle"?120:124)*256+X(128,mode=="obstacle"?120:124);
            field.Blocked[obstacle]=true;
            var before=field.Blocked.ToArray();
            int left=mode=="portal"?36:112,right=mode=="short"?134:left+32;
            var path=new (double,double)[]{(X(left,128),Z(left,128)),(X(right,128),Z(right,128))};
            if(reverse)Array.Reverse(path);
            var span=new Crossing(mode!="bridge",path){International=mode!="European"};
            Crossing.Fitting=mode!="baseline";
            Crossing.Roof=8;
            var gates=TunnelFit.Gates(field,span,(X(20,128),Z(20,128),reverse?201:203),
                                      (X(236,128),Z(236,128),reverse?203:201),ns);
#if CRITICAL
            bool expected=mode=="ridge";
#else
            bool expected=false;
#endif
            Check(gates==expected,"Short ridge activation "+mode);
            Check(field.Blocked[obstacle],"Removed a reservation");
            Check(field.Blocked.SequenceEqual(before)!=expected,"Wrong gate mask "+mode);
        }
        Console.WriteLine("36 short bore gate scenarios passed");
    }
    static void Run(){
        var h=new Harmony("earthtransport.test.tunnelfit");
        Crossing.Install(h);
        try{
            CheckShortGates();
            foreach(string type in new[]{"ridge","strict","flat","offset","bank","short","bridge","limit","highRoof","steep"}){
                var field=new HeightField(new Rect(0,0,400,128));
                bool steep=type=="steep";
                int rise=steep?16:0;
                for(int x=0;x<400;x++)for(int z=0;z<128;z++){
                    int ridge=x>=158 && x<=(type=="short"?163:222)?(type=="flat"?0:steep?5:3):0;
                    int bed=200+(int)Math.Round(rise*Math.Clamp((x-68)/244.0,0,1))+ridge;
                    field.Set(x,z,bed,type=="bank" && x>=158 && x<=222 && z==68?bed+1:bed);
                }
                Crossing.Roof=type=="highRoof"?11:8;
                int axis=type=="offset"?24:64;
                var span=new Crossing(true,new (double,double)[]{(158,axis),(223,axis)});
                Crossing.Active=type=="bridge"?new[]{span,new Crossing(false,new (double,double)[]{(156,64),(225,64)})}:new[]{span};
                var p=new RouteParams{MaxTunnelSpan=type=="limit"?10:0};
                if(type=="strict")p.MaxGradeLimit=p.MaxGrade;
                if(steep)p.MaxGradeLimit=.10;
                RoutePlan Plan(bool fit){
                    Crossing.Fitting=fit;
                    return RoutePlanner.Plan(field,(40.5,64.5,201),(1,0),(340.5,64.5,201+rise),(1,0),p,RouteMode.East);
                }
                var before=Plan(false);
                var r=Plan(true);
                Check(before.Failure==null,"Baseline failed "+type);
                int Count(RoutePlan route)=>route.Points.Count(q=>q.Sub==Sub.Tunnel && span.Covers(q));
                Console.WriteLine($"{type}: {Count(before)} -> {Count(r)}, grade {r.GradeUsed:F4}, {r.Failure}");
                if(type=="limit"){
                    Check(r.Failure!=null || RoutePlanner.LongestTunnel(r).len<=10,"Span limit bypassed");
                    continue;
                }
                Check(r.Failure==null,r.Failure);
                var pts=r.Points;
                bool Safe()=>TunnelFit.Safe(field,r,p,Crossing.Active,Crossing.Roof);
                Check(Safe(),"Unsafe profile "+type);
                Check(pts.Take(29).All(q=>q.Y==201)&&pts.TakeLast(29).All(q=>q.Y==201+rise),"Flat leads moved");
                Check(r.GradeUsed<=p.MaxGradeLimit+1e-8,"Grade limit");
                if(type=="ridge"||steep){
                    Check(Count(before)==0 && Count(r)>=8,"No mapped bore gain "+type);
                    int i=pts.FindIndex(q=>q.Sub==Sub.Tunnel);
                    var original=pts[i];
                    var bad=original;
                    bad.Y+=.3;
                    pts[i]=bad;
                    Check(!Safe(),"Grade violation accepted");
                    pts[i]=original;
                    int x=(int)original.X,z=(int)original.Z;
                    field.Set(x,z,(int)original.Y+6,(int)original.Y+6);
                    Check(!Safe(),"Lost roof accepted");
                }else{
                    Check(Count(r)==0 && before.Points.SequenceEqual(pts),"Unexpected profile change "+type);
                }
            }
        }finally{
            Crossing.Active=null;
            Crossing.Fitting=false;
            h.UnpatchAll(h.Id);
        }
    }
}
