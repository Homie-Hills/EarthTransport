using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using System.Reflection;
using EarthTransport.Latvia;
using HarmonyLib;
using Newtonsoft.Json;
using rnrworldgen.Logic;
using P=(double X,double Z);
using End=(double X,double Z,double Y);

namespace EarthTransport.Latvia {
    sealed class LatviaPlan {
        internal static readonly LatviaPlan Current=new();
        internal int Scale=10;
        internal readonly HashSet<string> PilotLinks=new();
        internal readonly Dictionary<(string,string),LinkSpec> Exits=new();
        internal readonly Dictionary<string,Crossing[]> Structures=new(),ShortBridges=new();
        internal readonly Dictionary<string,P[]> Tracks=new();
        internal readonly Dictionary<string,int> RoofClearance=new();
        internal readonly Dictionary<(int,int,int,int),string> Jobs=new();
        internal void Log(string msg)=>Console.WriteLine(msg);
    }
}
class Replay {
    class Span {public bool Tunnel,Pilot; public P[] Geometry;}
    class Capture {
        public string key;
        public Rect box;
        public End a,b;
        public P ad,bd;
        public RouteParams rp;
        public RouteMode mode;
        public P[] trace;
        public int roof;
        public Span[] spans;
        public byte[] raw;
    }
    static void Main(string[] argv){
        AppDomain.CurrentDomain.AssemblyResolve+=(_,e)=>{
            string name=new AssemblyName(e.Name).Name+".dll";
            foreach(var dir in argv.Take(3)){
                string f=Path.Combine(dir,name);
                if(File.Exists(f))return Assembly.LoadFrom(f);
            }
            return null;
        };
        Run(argv.Skip(3).ToArray());
    }
    static void Run(string[] files){
        var h=new Harmony("earthtransport.test.replay");
        Crossing.Install(h);
        foreach(string file in files){
            var c=JsonConvert.DeserializeObject<Capture>(File.ReadAllText(file));
            var hf=new HeightField(c.box);
            int k=0;
            for(int z=c.box.Z1;z<c.box.Z2;z++)for(int x=c.box.X1;x<c.box.X2;x++){
                hf.Set(x,z,BitConverter.ToInt16(c.raw,k),BitConverter.ToInt16(c.raw,k+2));
                hf.Blocked[k/5]=c.raw[k+4]>0;k+=5;
            }
            var initial=hf.Blocked.ToArray();
            var p=LatviaPlan.Current;
            p.Tracks[c.key]=c.trace;
            p.PilotLinks.Add(c.key);
            if(c.spans.Length>0)p.Structures[c.key]=c.spans.Select(t=>new Crossing(t.Tunnel,t.Geometry){Pilot=t.Pilot}).ToArray();
            p.RoofClearance[c.key]=c.roof;
            p.Jobs[((int)c.a.X,(int)c.a.Z,(int)c.b.X,(int)c.b.Z)]=c.key;
#if REFINEMENT
            foreach(bool fit in new[]{true}){
#else
            foreach(bool fit in new[]{false,true}){
#endif
                if(p.Structures.TryGetValue(c.key,out var spans))foreach(var s in spans)s.International=fit;
                var watch=System.Diagnostics.Stopwatch.StartNew();
                RoutePlan result=null;
                var rp=c.rp.Copy();
                Guide.Follow(hf,c.a,c.ad,c.b,c.bd,rp,c.mode,ref result);
                if(result?.Failure!=null){
                    Console.WriteLine("Approximate native second-pass grade, original terrain limits");
                    rp.MaxGradeLimit=.1; rp.MinRadius=Math.Min(24,rp.MinRadius);
                    Guide.Follow(hf,c.a,c.ad,c.b,c.bd,rp,c.mode,ref result);
                }
                if(!initial.SequenceEqual(hf.Blocked)||Crossing.Fitting||Crossing.Active!=null)
                    throw new Exception("Leaked trial state");
                if(result==null||result.Failure!=null){Console.WriteLine($"UNRESOLVED initial survey {c.key} {result?.Failure}");continue;}
                Console.WriteLine($"RESULT {c.key} fit={fit} {watch.ElapsedMilliseconds}ms {result.Describe()}");
            }
        }
    }
}
