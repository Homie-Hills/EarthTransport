using System;
using System.Collections.Generic;
using System.Linq;
using System.Globalization;
using System.Text;
using Vintagestory.API.MathTools;
using rustandrailroads2;

namespace EarthTransport.Latvia;

// Search the live directed graph. A wave continues through all permitted switches
// before the next wave tries reversing or changing platforms at a named stop.
public sealed class Travel {
    readonly RailRoutingSystem routing;
    readonly Dictionary<string,List<string>> lookup=new();
    readonly Dictionary<string,string> hubs;
    readonly HashSet<string> names;
#if ADAPTIVE
    readonly Dictionary<string,string> shared=new(StringComparer.OrdinalIgnoreCase);
#endif
    static string Fold(string s)=>new string(s.Normalize(NormalizationForm.FormD).Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray());
    public Travel(Catalog plan,RailRoutingSystem routing){
        this.routing=routing;
        var ids=plan.stations.ToDictionary(s=>s.uid,s=>s.name);
        hubs=plan.stations.ToDictionary(s=>s.name,s=>ids[s.hub]);
        names=hubs.Keys.ToHashSet();
        foreach(var s in plan.stations){
#if ADAPTIVE
            foreach(var name in s.shared??Array.Empty<string>())shared.TryAdd(name,s.name);
#endif
            foreach(var v in new[]{s.name}.Concat(s.aliases??Array.Empty<string>())){
                string key=Fold(v);
                if(!lookup.TryGetValue(key,out var matches))lookup[key]=matches=new List<string>();
                if(!matches.Contains(s.name))matches.Add(s.name);
            }
        }
    }
    internal string Resolve(string value){
        var text=value.Trim();
        if(names.Contains(text))return text;
#if ADAPTIVE
        if(shared.TryGetValue(text,out var host))return host;
#endif
        var key=Fold(text);
        if(key=="riga" && names.Contains("Rīga Centrālā"))return "Rīga Centrālā";
        return lookup.TryGetValue(key,out var matches)&&matches.Count==1?matches[0]:null;
    }
    RailRoute Leg(string a,string b){
        var start=routing.Graph.FindByName(a);
        var end=routing.Graph.FindByName(b);
        if(start.Count==0||end.Count==0)return null;
        var options=start.SelectMany(n=>n.Out.Select(e=>(n.Pos,e.To,(double)e.Length))).ToList();
        return routing.FindRoute(options,end.Select(n=>n.Pos).ToList(),start[0].Gauge,out _,out _,null);
    }
    public string Find(string request){
        var q=(request??"").Split('>');
        const string help="Use exact station names. Try /etroute Riga > Valga or /etroute Valga. Search with /etfind.";
        if(q.Length>2)return help;
        string b=Resolve(q[^1]);
        if(b==null)return help;
        string a=q.Length==1?hubs[b]:Resolve(q[0]);
        if(a==null)return help;
        if(a==b)return a+" is the starting station.";
        var g=routing.Graph;
        if(g.FindByName(a).Count==0 || g.FindByName(b).Count==0)return "Both endpoints must be built first.";
        var direct=Leg(a,b);
        if(direct!=null)return $"{a} → {b} · direct · {direct.Length:N0} blocks";
        var parents=new Dictionary<string,string>{{a,null}};
        var wave=new List<string>{a};
        var seen=new HashSet<(BlockPos,BlockPos)>();
        var limit=RnrServerConfig.Current.RouteMaxSwitchAngle;
        var todo=new Queue<(BlockPos prev,BlockPos at,string source)>();
        // Each directed rail enters the queue at most once. A fixed edge budget
        // cut off valid journeys on larger maps during the last transfer wave.
        while(wave.Count>0&&!parents.ContainsKey(b)){
            foreach(var station in wave)
                foreach(var node in g.FindByName(station))
                    foreach(var edge in node.Out)
                        if(seen.Add((node.Pos,edge.To)))todo.Enqueue((node.Pos,edge.To,station));
            wave.Clear();
            while(todo.Count>0){
                var (prev,at,source)=todo.Dequeue();
                var n=g.Get(at);if(n==null)continue;
                if(!string.IsNullOrEmpty(n.Name)&&names.Contains(n.Name)&&parents.TryAdd(n.Name,source)){
                    wave.Add(n.Name);
                    if(n.Name==b)break;
                }
                foreach(var next in g.WaysOut(n,prev)){
                    if(g.Get(next)?.GaugeMatches(n.Gauge)!=true || !g.TurnAllowed(prev,n,next,limit) ||
                       n.OneWayForbids(prev,next))continue;
                    if(seen.Add((at,next)))todo.Enqueue((at,next,source));
                }
            }
        }
        if(!parents.ContainsKey(b))return "No route on the currently built network.";
        var stops=new List<string>();
        for(string v=b;v!=null;v=parents[v])stops.Add(v);
        stops.Reverse();
        double total=0;
        for(int i=1;i<stops.Count;i++){
            var leg=Leg(stops[i-1],stops[i]);
            if(leg==null)return $"Unable to confirm {stops[i-1]} → {stops[i]} in Rust & Railroads.";
            total+=leg.Length;
        }
        string changes=stops.Count==3?"1 change":$"{stops.Count-2} changes";
        return string.Join(" → ",stops)+$" · {changes} · {total:N0} blocks. Start a new route at each intermediate stop.";
    }
}
