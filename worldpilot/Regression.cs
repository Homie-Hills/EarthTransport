using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using EarthMap.Core;
using EarthTransport.Latvia;

static class Regression {
    static void Main(string[] paths){
        AppDomain.CurrentDomain.AssemblyResolve+=(_,e)=>{
            string name=new AssemblyName(e.Name).Name+".dll";
            foreach(var dir in paths){
                string f=Path.Combine(dir,name);
                if(File.Exists(f))return Assembly.LoadFrom(f);
            }
            return null;
        };
        Audit();
    }
    static void Audit(){
        const int ns=23433, ne=24194, na=1771;
        var geo=new EarthGeometry{RingStart=16384,RingLength=4007936,SeamLon0=-169.25,
            EquatorZ=1001984,BlocksPerDegreeZ=1001936d/90,Gutter=0};
        var p=new LatviaPlan(geo,715191,2560,s=>{if(s.StartsWith("Pilot airfield "))Console.Error.WriteLine(s);});
        if(p.Scale!=10||p.Lines.Count*2!=p.Exits.Count)throw new Exception("Exit count");
        if(p.Lines.Count>ne){
            var adjacent=p.Exits.Keys.GroupBy(k=>k.Item1).ToDictionary(g=>g.Key,g=>g.Count());
            if(p.Stations.Any(s=>!adjacent.ContainsKey(s.Key)||adjacent[s.Key]>4))
                throw new Exception("Orphan or overloaded station");
            foreach(var line in p.Lines.Skip(ne)){
                if(p.Exits[(line.From.Key,line.NS?"SouthLink":"EastLink")]!=line||
                   p.Exits[(line.To.Key,line.NS?"NorthLink":"WestLink")]!=line||
                   (line.NS?line.To.Z-line.From.Z:line.To.X-line.From.X)<=0)
                    throw new Exception("Invalid pilot exits "+line.Key);
            }
            var deferred=(System.Collections.Generic.HashSet<string>)typeof(LatviaPlan)
                .GetField("DeferredAirports",BindingFlags.NonPublic|BindingFlags.Instance).GetValue(p);
            foreach(var f in p.Airports.Skip(na)){
                if(deferred.Contains(f.Key)||p.Airports.Any(b=>b.Key!=f.Key && !deferred.Contains(b.Key) && b.LevelRect.Intersects(f.LevelRect)))
                    throw new Exception("Unavailable pilot field "+f.Key);
            }
            File.WriteAllText(Path.Combine(AppContext.BaseDirectory,"pilot-plan.json"),
                JsonSerializer.Serialize(new {stations=p.Stations.Length-ns,lines=p.Lines.Count-ne,fields=p.Airports.Length-na,exits=p.Exits.Count-2*ne}));
        }
        var structs=(IDictionary)typeof(LatviaPlan).GetField("Structures",BindingFlags.NonPublic|BindingFlags.Instance).GetValue(p);
        var options=new JsonSerializerOptions{IncludeFields=true};
        string Fingerprint(object value)=>Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(value,options)));
        if(p.Lines.Count>ne){
            var catalog=new {
                stations=Fingerprint(p.Stations.Skip(ns).Select(s=>new {s.Key,s.Name,s.X,s.Z,s.Rot,s.Rank,s.Kind,s.HasNorth,s.HasSouth,s.LayoutCode,s.LayoutArgs})),
                links=Fingerprint(p.Lines.Skip(ne).Select(l=>new {l.Key,l.NS,l.Hash,path=p.Tracks[l.Key]})),
                fields=p.Airports.Skip(na).Select((a,i)=>new {p.Data.airports[na+i].code,a.Key,a.CenterX,a.CenterZ,a.Side,a.PlannedLength,a.AxisX,a.Width})
            };
            File.WriteAllText(Path.Combine(AppContext.BaseDirectory,"international.json"),JsonSerializer.Serialize(catalog));
        }
        var sites=p.Stations.Take(ns).Select((s,i)=>new {s.Key,s.Name,s.X,s.Z,s.Rot,s.Rank,s.Kind,s.HasNorth,s.HasSouth,s.LayoutCode,s.LayoutArgs,p.Data.stations[i].uid});
        var edges=p.Lines.Take(ne).Select(e=>{
            if(p.Exits[(e.From.Key,e.NS?"SouthLink":"EastLink")]!=e||p.Exits[(e.To.Key,e.NS?"NorthLink":"WestLink")]!=e)
                throw new Exception(e.Key);
            var spans=((Array)structs[e.Key])?.Cast<object>().Select(span=>{
                var type=span.GetType();
                var flags=BindingFlags.NonPublic|BindingFlags.Instance;
                if((bool?)type.GetField("Pilot",flags)?.GetValue(span)==true)throw new Exception("European viaduct flag");
                return new {tunnel=type.GetField("Tunnel",flags).GetValue(span),path=type.GetField("path",flags).GetValue(span)};
            });
            return new {e.Key,from=e.From.Key,to=e.To.Key,e.NS,e.Rank,e.Hash,trace=p.Tracks[e.Key],spans};
        });
        var fields=p.Airports.Take(na).Select(a=>new {a.Key,a.CenterX,a.CenterZ,a.AxisX,a.Side,a.PlannedLength,a.Width,a.Size});
        if(sites.Count()!=ns||edges.Count()!=ne||fields.Count()!=na)throw new Exception("Incomplete catalog");
        Console.WriteLine(JsonSerializer.Serialize(new {stations=ns,lines=ne,fields=na,stationHash=Fingerprint(sites),
            lineHash=Fingerprint(edges),airportHash=Fingerprint(fields)}));
    }
}
