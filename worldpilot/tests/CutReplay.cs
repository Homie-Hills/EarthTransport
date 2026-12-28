using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Threading.Tasks;
using Newtonsoft.Json;
using HarmonyLib;
using EarthTransport.Latvia;
using EarthMap.Core;
using rnrworldgen.Logic;
using P=(double X,double Z);
using End=(double X,double Z,double Y);

// This is a model-level test. It never claims that chunks or nodes were placed.
static class CutReplay {
    sealed class Segment {public int id,x1,x2,z1,z2;public int? levelA,levelB;public bool NS; public string Key,A,B;}
    sealed class Survey {public Segment line; public int x,z,w,d,step,nx,nz,sea;public bool ready;public byte[] raw;}
    static void Main(string[] args){
        AppDomain.CurrentDomain.AssemblyResolve+=(_,e)=>{
            foreach(var dir in args.Take(4)){
                var path=Path.Combine(dir,new AssemblyName(e.Name).Name+".dll");
                if(File.Exists(path))return Assembly.LoadFrom(path);
            }
            return null;
        };
        Run(args[4],args[5],args[6],int.Parse(args[7]));
    }
    [ThreadStatic] static List<string> notes;
    static void Run(string scan,string config,string output,int threads){
        var t=typeof(LatviaPlan);
        var geo=new EarthGeometry{RingStart=16384,RingLength=4007936,SeamLon0=-169.25,
            EquatorZ=1001984,BlocksPerDegreeZ=1001936d/90,Gutter=0};
        var p=new LatviaPlan(geo,715191,2560,msg=>notes?.Add(msg));
        var flags=BindingFlags.NonPublic|BindingFlags.Static|BindingFlags.Instance;
        t.GetField("Current",flags).SetValue(null,p);
        if(t.GetField("SurveyLimits",flags)?.GetValue(p) is Dictionary<string,int[]> limits)
            File.WriteAllText(Path.ChangeExtension(output,"limits.json"),JsonConvert.SerializeObject(limits));
        if(Environment.GetEnvironmentVariable("ET_COMPARE_LIMITS")=="1")return;
        var jobs=(ConcurrentDictionary<(int,int,int,int),string>)t.GetField("Jobs",flags).GetValue(p);
        var roofs=(ConcurrentDictionary<string,int>)t.GetField("RoofClearance",flags).GetValue(p);
        var crossing=t.Assembly.GetType("EarthTransport.Latvia.Crossing");
        var guide=t.Assembly.GetType("EarthTransport.Latvia.Guide").GetMethod("Follow");
        crossing.GetMethod("Install",flags).Invoke(null,new object[]{new Harmony("et.cutreplay")});
        var settings=JsonConvert.DeserializeObject<RouteParams>(File.ReadAllText(config));
        var data=File.ReadLines(scan).Select(x=>JsonConvert.DeserializeObject<Survey>(x)).ToList();
        using var file=new StreamWriter(output){AutoFlush=true};
        Parallel.ForEach(data,new ParallelOptions{MaxDegreeOfParallelism=threads},s=>{
            notes=new();
            var l=s.line;
            var line=p.Lines[l.id];
            if(!s.ready||line.Key!=l.Key||line.From.Name!=l.A||line.To.Name!=l.B||line.NS!=l.NS)throw new InvalidDataException($"{JsonConvert.SerializeObject(l)} actual {line.Key} {line.From.Name} {line.To.Name} {line.Ends()}");
            var hf=new HeightField(new Rect(s.x,s.z,s.x+s.w,s.z+s.d));
            double Read(int i,int j,int offset)=>BitConverter.ToInt16(s.raw,4*(i+j*s.nx)+offset);
            for(int z=0;z<s.d;z++)for(int x=0;x<s.w;x++){
                int i=Math.Min(s.nx-2,x/s.step),j=Math.Min(s.nz-2,z/s.step);
                double u=(x-i*s.step)/(double)Math.Min(s.step,s.w-1-i*s.step);
                double v=(z-j*s.step)/(double)Math.Min(s.step,s.d-1-j*s.step);
                int At(int k)=>(int)Math.Round((1-v)*((1-u)*Read(i,j,k)+u*Read(i+1,j,k))+v*((1-u)*Read(i,j+1,k)+u*Read(i+1,j+1,k)));
                hf.Set(s.x+x,s.z+z,At(0),At(2));
            }
            P dir=l.NS?(0,1):(1,0);
            int Level(int x,int z)=>Math.Max(s.sea,hf.SurfaceAt(x,z)+1);
            End a=(l.x1+.5,l.z1+.5,l.levelA??Level(l.x1,l.z1)),b=(l.x2+.5,l.z2+.5,l.levelB??Level(l.x2,l.z2));
            jobs[(l.x1,l.z1,l.x2,l.z2)]=l.Key;
            roofs[l.Key]=8;
            var rp=settings.Copy();
            rp.LoopPlainArea=new Rect(s.x+(l.NS?64:0),s.z+(l.NS?0:64),s.x+s.w-(l.NS?64:0),s.z+s.d-(l.NS?0:64));
            var mask=hf.Blocked.ToArray();
            RoutePlan plan=null;
            int attempt=0;
            for(;attempt<2;attempt++){
                if(attempt==1){rp.MaxGradeLimit=.1;rp.MinRadius=24;}
                object[] args={hf,a,dir,b,dir,rp,(RouteMode)(l.NS?1:0),null};
                if((bool)guide.Invoke(null,args))throw new InvalidOperationException("Bypassed guide");
                plan=(RoutePlan)args[7];
                if(!mask.SequenceEqual(hf.Blocked)||crossing.GetField("Active",flags).GetValue(null)!=null||
                    (bool)crossing.GetField("Fitting",flags).GetValue(null))throw new Exception("Leaked trial state");
                if(plan?.Nodes?.Count>=2&&plan.Failure==null)break;
            }
            var ok=attempt<2;
            var result=new {l.id,l.Key,s.step,livePortalDifference=line.Ends()!=(l.x1,l.z1,l.x2,l.z2),a=a.Y,b=b.Y,ok,attempt,reason=ok?null:plan?.Failure??"no route",
                notes=notes.Where(x=>x.StartsWith("Fit ")||x.StartsWith("Wet bridge hint")||x.Contains(" recovery ")).ToArray(),
                grade=ok?plan.GradeUsed:0,points=ok?plan.Points.Select(q=>new[]{Math.Round(q.X,2),Math.Round(q.Z,2),
                    (double)(q.Sub==Sub.Tunnel?1:q.Sub==Sub.Trestle?2:0)}).ToArray():null};
            lock(file)file.WriteLine(JsonConvert.SerializeObject(result));
        });
    }
}
