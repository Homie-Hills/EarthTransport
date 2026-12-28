using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;
using EarthTransport.Latvia;
using EarthMap.Core;
class Inspect {
    static void Main(string[] args){
        AppDomain.CurrentDomain.AssemblyResolve+=(_,e)=>{
            string name=new AssemblyName(e.Name).Name+".dll";
            foreach(var dir in args){
                string f=Path.Combine(dir,name);
                if(File.Exists(f))return Assembly.LoadFrom(f);
            }
            return null;
        };
        foreach(int size in new[]{100,50,25,10,5}) Check(size);
    }
    static void Check(int scale){
        double z=512*Math.Round(40075017d/(1024*scale));
        var geo=new EarthGeometry{RingStart=16384,RingLength=z*2,SeamLon0=-169.25,
            EquatorZ=z/2,BlocksPerDegreeZ=(z/2-48)/90,Gutter=0};
        var p=new LatviaPlan(geo,12345,2560,Console.WriteLine);
        if(p.Scale!=scale||p.Lines.Count*2!=p.Exits.Count)throw new Exception("projection");
        if(p.Data.airports.Any(t=>string.IsNullOrWhiteSpace(t.name)))throw new Exception("Unsearchable airfield");
        var deferred=(HashSet<string>)typeof(LatviaPlan).GetField("DeferredAirports",BindingFlags.NonPublic|BindingFlags.Instance).GetValue(p);
        int minGap=int.MaxValue;
        foreach(var e in p.Lines)minGap=Math.Min(minGap,e.NS?e.To.Z-e.From.Z:e.To.X-e.From.X);
        if(minGap<=0)throw new Exception("invalid portal direction "+minGap);
        var a=p.Airports.Where(f=>!deferred.Contains(f.Key)).ToArray();
        int overlaps=0;
        for(int i=0;i<a.Length;i++)for(int j=0;j<i;j++)
            if(a[i].LevelRect.Intersects(a[j].LevelRect))overlaps++;
        if(overlaps>0)throw new Exception("runway overlaps "+overlaps);
        var snapshot=new {
            stations=p.Data.stations.Select(s=>new {s.uid,s.build,s.shared}),
            fields=p.Data.airports.Select((s,i)=>new {s.uid,s.build,s.length,deferred=deferred.Contains(p.Airports[i].Key)})
        };
        File.WriteAllText(Path.Combine(AppContext.BaseDirectory,"sites-"+scale+".json"),System.Text.Json.JsonSerializer.Serialize(snapshot));
        var codes=new[]{"EVRA","LZPP","LKPR","EDDB","EPWA","EETN","EYVI"};
        Console.WriteLine($"{scale} sites={p.Stations.Length} links={p.Lines.Count} gap={minGap} runways={a.Length} unavailable="+string.Join(",",p.Data.airports.Where((v,i)=>codes.Contains(v.code)&&deferred.Contains(p.Airports[i].Key)).Select(t=>t.code)));
    }
}

