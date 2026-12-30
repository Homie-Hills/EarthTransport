// Admin requests use the very same native registry and job queue as terrain discovery.
using System;
using System.Linq;
using System.Collections.Generic;
using RailState=rnrworldgen.Game.SiteState;
using AirState=VpAirfields.Game.SiteState;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem
{
    const int Limit=512;
    List<(int to,int edge,double weight)>[] neighbours;
    readonly Dictionary<string,int> stationIds=new();
    readonly Dictionary<string,int> edgeIds=new();
    readonly Queue<string> problems=new();
    int completed,failed;

    void PrepareDemand(){
        var sites=Plan.Stations;
        neighbours=new List<(int,int,double)>[sites.Length];
        for(int i=0;i<sites.Length;i++){
            neighbours[i]=new();
            stationIds.Add(sites[i].Name,i);
        }
        for(int i=0;i<Plan.Lines.Count;i++){
            var e=Plan.Data.links[i];
            var key=Plan.Lines[i].Key;
            edgeIds.Add(key,i);
            var path=Plan.Tracks[key];
            double weight=0;
            for(int k=1;k<path.Length;k++){
                var (x,z)=path[k];
                var (u,v)=path[k-1];
                weight+=Math.Sqrt((x-u)*(x-u)+(z-v)*(z-v));
            }
            neighbours[e.a].Add((e.b,i,weight));
            neighbours[e.b].Add((e.a,i,weight));
        }
    }

    List<int> PathBetween(int start,int end){
        var previous=new (int from,int edge)[neighbours.Length];
        var distance=Enumerable.Repeat(double.PositiveInfinity,neighbours.Length).ToArray();
        var open=new PriorityQueue<int,double>();
        distance[start]=0;open.Enqueue(start,0);
        while(open.TryDequeue(out var here,out var cost)){
            if(cost>distance[here])continue;
            if(here==end){
                var result=new List<int>();
                for(int v=end;v!=start;v=previous[v].from)result.Add(previous[v].edge);
                result.Reverse();
                return result;
            }
            foreach(var (to,edge,weight) in neighbours[here]){
                if(cost+weight>=distance[to])continue;
                previous[to]=(here,edge);
                distance[to]=cost+weight;
                open.Enqueue(to,distance[to]);
            }
        }
        return null;
    }

    internal string Demand(string target){
        if(neighbours==null)return "Generation is inactive. Select Earth Transport in a new Earth world.";
        string text=(target??"").Trim();
#if HARBORS
        if(text.StartsWith("harbor ",StringComparison.OrdinalIgnoreCase))return RequestHarbor(text.Substring(7));
#endif
        if(text.Equals("status",StringComparison.OrdinalIgnoreCase))
            return $"{queue.Count} pending, {completed} placed, {failed} unsuccessful this session. "+string.Join(" / ",problems);
        if(text.Equals("cancel",StringComparison.OrdinalIgnoreCase)){
            var current=queue.Count>0 && ticks>0 ? queue.Peek() : default;
            queue.Clear();
            if(current.key!=null)queue.Enqueue(current);
            return "Waiting requests cleared. Native work already started may finish.";
        }
        const string help="Use /etbuild STATION, /etbuild FROM > TO or /etbuild AIRPORT_CODE. Use /etfind to check names.";
        if(text.Length==0)return help;
        var pending=queue.Select(t=>t.key).ToHashSet();
        var additions=new List<(string key,int x,int z,int field)>();
        string refused=null;
        void Rail(string key,int x,int z,string name){
            var state=rail.Registry.Get(key)?.State;
#if REJOIN
            if(state==RailState.Placed&&Broken(key)){
                if(pending.Add(key))additions.Add((key,x,z,-1));
                return;
            }
#endif
            if(state==RailState.Placed || !pending.Add(key))return;
            if(state!=null && state!=RailState.Planned){
                refused??=name+" is "+state+". Check the generator's survey before retrying.";return;
            }
            additions.Add((key,x,z,-1));
        }
        void Station(int i){
            var s=Plan.Stations[i]; Rail(s.Key,s.X,s.Z,s.Name);
        }
        var parts=text.Split('>');
        if(parts.Length>2)return help;
        int f=parts.Length==1?Array.FindIndex(Plan.Data.airports,t=>string.Equals(t.code,text,StringComparison.OrdinalIgnoreCase)):-1;
        if(f>=0){
            var a=Plan.Airports[f];
#if ADAPTIVE
            if(Plan.DeferredAirports.Contains(a.Key))return text+" deferred. Insufficient space at this scale.";
#endif
            var state=air.Registry.Get(a.Key)?.State;
            if(state!=null && state!=AirState.Planned)return text+" is "+state+".";
            if(pending.Add(a.Key))additions.Add((a.Key,a.CenterX,a.CenterZ,f));
        }else{
            var from=Router.Resolve(parts[0]);var to=Router.Resolve(parts[^1]);
            if(from==null||to==null)return "Unknown or ambiguous station. "+help;
            int start=stationIds[from],end=stationIds[to];
            var path=PathBetween(start,end);
            if(path==null)return "Separate rail networks. No track was queued.";
            Station(start);
            int current=start;
            foreach(int id in path){
                var e=Plan.Data.links[id];
                current=current==e.a?e.b:e.a;
                Station(current);
                var line=Plan.Lines[id];
                Rail(line.Key,(line.From.X+line.To.X)/2,(line.From.Z+line.To.Z)/2,line.From.Name+" – "+line.To.Name);
            }
        }
        if(refused!=null)return refused;
        if(queue.Count+additions.Count>Limit)
            return $"Request needs {additions.Count} new jobs. Queue limit is {Limit}. Choose a shorter leg.";
        if(additions.Count==0)return "Already placed or queued. Check /etbuild status.";
        foreach(var item in additions)queue.Enqueue(item);
        string count=additions.Count==1?"1 job":$"{additions.Count} jobs";
        return $"Queued {count}. Check /etbuild status."+(parts.Length==2?" Use /etroute after placement.":"");
    }

    bool ReadyForWork(string key,int field){
        if(field>=0){
            var state=air.Registry.Get(key)?.State;
            if(state==null || state==AirState.Planned)return true;
            FinishWork(state.ToString());
        }else{
            var state=rail.Registry.Get(key)?.State;
#if REJOIN
            if(state==RailState.Placed&&Broken(key)){
                rechecks[key]=0;
                return true;
            }
#endif
            if(state!=null && state!=RailState.Planned)FinishWork(state.ToString());
            else if(edgeIds.TryGetValue(key,out int id) &&
                    (rail.Registry.Get(Plan.Lines[id].From.Key)?.State!=RailState.Placed ||
                     rail.Registry.Get(Plan.Lines[id].To.Key)?.State!=RailState.Placed))
                FinishWork("station unavailable");
            else return true;
        }
        queue.Dequeue();
        return false;
    }
    void FinishWork(string result){
        if(result=="Placed"){completed++;return;}
        var (key,x,z,f)=queue.Peek();
        var label=f>=0?Plan.Data.airports[f].code:
            edgeIds.TryGetValue(key,out int id)?Plan.Lines[id].From.Name+" – "+Plan.Lines[id].To.Name:
            Plan.Stations.First(s=>s.Key==key).Name;
        failed++;
        problems.Enqueue(label+" "+result);
        if(problems.Count>4)problems.Dequeue();
        Log("Demand failed "+label+" "+result);
    }
}
