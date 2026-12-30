using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Newtonsoft.Json;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem
{
    sealed class Anchor { public double lat {get;set;} public double lon {get;set;} public string @ref {get;set;} [JsonIgnore] public int x,z; }
    sealed class Port { public string country {get;set;}="LV"; public string id {get;set;} public string name {get;set;} public string kind {get;set;} public Anchor[] candidates {get;set;} }
    sealed class Ports { public Port[] ports {get;set;} }
    const string HarborKey="earthtransport.harbors.lv.v1";
    const int Radius=4, Span=(2*Radius+1)*32;
    readonly Dictionary<string,Dock> built=new();
    readonly Queue<Port> requests=new();
    readonly HashSet<string> asked=new();
    Port[] ports;
    long harborListener;
    int candidate,wait,scanPlayers,columns;
    bool expansion;
    IEnumerator<bool> survey;
    readonly System.Diagnostics.Stopwatch slice=new();
    double worstSlice;
    int slices;
    bool lab=false;
    public IReadOnlyList<Dock> Harbors=>built.Values.ToArray();
    // External planners may veto before any edits. Committed harbor envelopes
    // include the approach and a separate land-side road connection point.
    public event System.Func<Dock,bool> AcceptHarbor;
    public event System.Action<Dock> HarborPlaced;
    static T ReadHarborData<T>(string file){
        using var reader=new StreamReader(typeof(LatviaSystem).Assembly.GetManifestResourceStream(file));
        return JsonConvert.DeserializeObject<T>(reader.ReadToEnd());
    }
    void StartHarbors(){
        if(Plan.Scale!=10)return;
        ports=ReadHarborData<Ports>("ports.json").ports.Concat(ReadHarborData<Ports>("baltic-ports.json").ports).ToArray();
        if(ports.Select(p=>p.id).Distinct().Count()!=ports.Length)throw new InvalidDataException("Duplicate Baltic port ID");
        ReadIndustry();
        // Prefer working quays to passenger landings. Stable ties preserve the original order.
        foreach(var p in ports)if(industry.TryGetValue(p.id,out var terminal)){
            p.candidates=p.candidates.OrderByDescending(a=>
                terminal.candidates.FirstOrDefault(c=>c.@ref==a.@ref)?.score??0).ToArray();
        }
        foreach(var p in ports)foreach(var a in p.candidates){
            geometry.FromGeo(a.lat,a.lon,out double x,out double z);
            a.x=(int)Math.Round(x);a.z=(int)Math.Round(z);
        }
        if(api.WorldManager.SaveGame.GetData(HarborKey) is {Length:>0} data)
            foreach(var d in JsonConvert.DeserializeObject<Dock[]>(Encoding.UTF8.GetString(data)))built.Add(d.id,d);
        foreach(var d in built.Values)
            if(!HarborReservation(d,true))Log($"Harbor {d.id} could not restore shared reservation");
#if HARBORLAB
        string selected=Environment.GetEnvironmentVariable("ET_HARBOR_LAB");
        if(!string.IsNullOrWhiteSpace(selected)){
            lab=true;
            foreach(string id in selected.Split(',',StringSplitOptions.TrimEntries)){
                var p=ports.FirstOrDefault(t=>t.id==id);
                if(p==null){Log($"Harbor unknown {id}");continue;}
                if(built.TryGetValue(id,out var d)){
                    LoadArea(d.x,d.z);
                    Log($"Harbor restored {id} {d.x},{d.y},{d.z}");
                }else if(asked.Add(p.id))requests.Enqueue(p);
            }
            ReportHarbors();
        }
#endif
        Log($"Harbor catalogue {ports.Length}, restored {built.Count}, queued {requests.Count}, sea {api.World.SeaLevel}");
        harborListener=api.Event.RegisterGameTickListener(HarborTick,100);
    }
#if HARBORLAB
    void ReportHarbors(){
        var path=Path.Combine(api.GetOrCreateDataPath("HarborProbe"),"ports.json");
        File.WriteAllText(path+".tmp",JsonConvert.SerializeObject(built.Values));
        File.Move(path+".tmp",path,true);
    }
#endif
    string HarborInfo(string term){
        if(ports==null)return "Harbors inactive.";
        var key=Fold(term??"");
        key=built.Keys.FirstOrDefault(k=>Fold(k)==key)??key;
        if(key.Length==0 || ports.Any(t=>t.country.Equals(key,StringComparison.OrdinalIgnoreCase)))
            return "Try /etharbor NAME\n"+string.Join("\n",ports.GroupBy(t=>t.country)
                .Where(g=>key.Length==0||g.Key.Equals(key,StringComparison.OrdinalIgnoreCase))
                .Select(g=>g.Key+" · "+string.Join(", ",g.Select(t=>t.name))));
        var lines=new List<string>();
        foreach(var p in ports.Where(t=>Fold(t.name).Contains(key)||t.id.Contains(key)||key.StartsWith(t.id+"-"))){
            var a=p.candidates[0];
            string state=requests.Contains(p)?"survey pending":asked.Contains(p.id)?"deferred":"unexplored";
            double lat=a.lat,lon=a.lon;
            string id=key.StartsWith(p.id+"-")?key:p.id;
            if(id!=p.id&&!built.ContainsKey(id))continue;
            if(built.TryGetValue(id,out var d)){
                var loc=geometry.ToGeo(d.X(-12),d.Z(-12));
                lat=loc.Lat;lon=loc.Lon;
                string side=d.dx>0?"south":d.dx<0?"north":d.dz>0?"west":"east";
                state=$"{d.length} block pier, berth to the {side}";
                if(id==p.id){
                    var others=built.Keys.Where(k=>k.StartsWith(p.id+"-")).ToArray();
                    if(others.Length>0)state+=$" · {others.Length+1} berths · see /etharbor {string.Join(", ",others)}";
                }else state=id+" · "+state;
            }
            lines.Add(FormattableString.Invariant($"{p.name} ({p.country}) · {p.kind} · {state} · /earth tp {lat:F6} {lon:F6}"));
        }
        return lines.Count==0?"No matching Baltic port.":string.Join("\n",lines);
    }
    string RequestHarbor(string name){
        if(ports==null)return "Harbors inactive.";
        var key=Fold(name);
        key=built.Keys.FirstOrDefault(k=>Fold(k)==key)??key;
        if(built.ContainsKey(key))return HarborInfo(key);
        var p=ports.FirstOrDefault(t=>t.id==key || Fold(t.name)==key);
        if(p==null)return "Use /etbuild harbor NAME. See /etharbor for the list.";
        if(!built.ContainsKey(p.id)&&!requests.Contains(p)){
            asked.Add(p.id);
            requests.Enqueue(p);
        }
        return HarborInfo(p.id);
    }
    void LoadArea(int x,int z){
        for(int cx=(x>>5)-Radius;cx<=(x>>5)+Radius;cx++)
        for(int cz=(z>>5)-Radius;cz<=(z>>5)+Radius;cz++)
            api.WorldManager.LoadChunkColumn(cx,cz,lab);
    }
    // Keep all game reads and writes on the server thread. Limit new terrain
    // requests and split costly surveys at safe boundaries between operations.
    void HarborTick(float dt){
        slice.Restart();
        try{ StepHarbor(dt); }
        finally{
            slice.Stop();
            if(requests.Count>0||wait>0||slices>0){
                worstSlice=Math.Max(worstSlice,slice.Elapsed.TotalMilliseconds);
                slices++;
                if(requests.Count==0){
                    Log($"Harbor work completed in {slices} callbacks, longest {worstSlice:F2} ms");
                    slices=0;worstSlice=0;
                }
            }
        }
    }
    void StepHarbor(float dt){
        if(!lab && ++scanPlayers%5==0)foreach(var player in api.World.AllOnlinePlayers){
            if(player.Entity==null)continue;
            var pos=player.Entity.Pos;
            foreach(var p in ports){
                if(built.ContainsKey(p.id)||asked.Contains(p.id))continue;
                if(!p.candidates.Any(a=>Math.Abs(pos.X-a.x)<320 && Math.Abs(pos.Z-a.z)<320))continue;
                asked.Add(p.id);requests.Enqueue(p);
            }
        }
        if(requests.Count==0)return;
        var site=requests.Peek();
        var anchor=site.candidates[candidate];
        // If the main pier fit close to a survey edge, give companions one
        // more bounded search centered on that same quay, not a remote port.
        // Keep the origin stable between yields even after committing the
        // first pier. Switch windows only after the current survey completes.
        if(columns==0)expansion=built.ContainsKey(site.id);
        var main=expansion?built[site.id]:null;
        int cx0=expansion?main.X(-main.length/2):anchor.x;
        int cz0=expansion?main.Z(-main.length/2):anchor.z;
        try{
            var x0=((cx0>>5)-Radius)*32;
            var z0=((cz0>>5)-Radius)*32;
            const int size=Span/32;
            if(columns<size*size){
                if(columns==0)Log($"Harbor {site.id} survey {candidate+1} at {cx0},{cz0}");
                int end=Math.Min(size*size,columns+(dt>0.25?1:4));
                while(columns<end){
                    int index=columns++;
                    api.WorldManager.LoadChunkColumn((x0>>5)+index/size,(z0>>5)+index%size,lab);
                    if(slice.ElapsedMilliseconds>=5)break;
                }
                return;
            }
            var ba=api.World.BlockAccessor;
            bool ready=true;
            for(int i=0;i<Span && ready;i+=32)
            for(int j=0;j<Span;j+=32){
                if(ba.GetChunkAtBlockPos(x0+i,api.World.SeaLevel,z0+j)==null||
                   api.WorldManager.GetMapChunk((x0+i)>>5,(z0+j)>>5)?.WorldGenTerrainHeightMap==null){ready=false;break;}
            }
            if(!ready && ++wait<1200){
                // A remote request can overlap a previous survey whose
                // columns have expired. Refresh missing columns as a group
                // without pinning the area or unloading a player's chunks.
                if(wait is 160 or 400 or 800){
                    int missing=0;
                    for(int x=x0>>5;x<((x0+Span)>>5);x++)
                    for(int z=z0>>5;z<((z0+Span)>>5);z++){
                        if(ba.GetChunkAtBlockPos(x*32,api.World.SeaLevel,z*32)!=null &&
                           api.WorldManager.GetMapChunk(x,z)?.WorldGenTerrainHeightMap!=null)continue;
                        api.WorldManager.LoadChunkColumnPriority(x,z,new ChunkLoadOptions{KeepLoaded=false});
                        missing++;
                    }
                    Log($"Harbor {site.id} refreshing {missing} missing columns");
                }
                return;
            }
            if(!ready)Log($"Harbor {site.id} survey timed out");
            else{
                survey??=SurveyHarbor(site,anchor,x0,z0).GetEnumerator();
                if(survey.MoveNext())return;
                if(!built.ContainsKey(site.id)){Advance(false);return;}
                if(!expansion && industry.TryGetValue(site.id,out var terminal) &&
                   !built.ContainsKey(site.id+"-"+terminal.berths) && terminal.berths>1){
                    ResetSurvey();
                    return;
                }
                Advance(true);return;
            }
            Advance(expansion||built.ContainsKey(site.id));
        }catch(Exception e){
            api.Logger.Error("[EarthTransport] Harbor {0} deferred: {1}",site.id,e);
            Advance(true);
        }
    }
    void ResetSurvey(){
        survey?.Dispose();survey=null;
        columns=wait=0;
    }
    void Advance(bool done){
        ResetSurvey();
        if(!done && ++candidate<requests.Peek().candidates.Length)return;
        candidate=0;
        var p=requests.Dequeue();
        if(!built.ContainsKey(p.id))Log($"Harbor {p.id} deferred");
        if(requests.Count==0)Log($"Harbor queue complete, {built.Count} built");
    }

    IEnumerable<bool> SurveyHarbor(Port p,Anchor a,int x0,int z0){
        var ba=api.World.BlockAccessor;
        int sea=api.World.SeaLevel;
        var pos=new BlockPos(0);
        bool Water(int x,int y,int z){
            var b=ba.GetBlock(pos.Set(x,y,z),BlockLayersAccess.Fluid);
            return b.IsLiquid() && b.Code.Path.Contains("water");
        }
        // SeaLevel is a reference plane. Use the actual surface of the
        // dominant water body, even when river and sea elevations differ.
        var levels=new int[7];
        for(int i=0;i<Span;i+=6)
        for(int j=0;j<Span;j+=6)
        for(int k=6;k>=0;k--)if(Water(x0+i,sea+k-3,z0+j)){levels[k]++;break;}
        if(levels.Max()>0)sea+=Array.IndexOf(levels,levels.Max())-3;
        if(slice.ElapsedMilliseconds>=5)yield return true;
        var h=new int[Span,Span];
        int wet=0,deep=0,bank=0,low=int.MaxValue,high=0;
        for(int cx=0;cx<Span;cx+=32)
        for(int cz=0;cz<Span;cz+=32){
            if(slice.ElapsedMilliseconds>=5)yield return true;
            var heights=api.WorldManager.GetMapChunk((x0+cx)>>5,(z0+cz)>>5).WorldGenTerrainHeightMap;
            for(int k=0;k<1024;k++){
                int i=cx+(k&31),j=cz+(k>>5),y=heights[k];
                low=Math.Min(y,low);high=Math.Max(y,high);
                int depth=sea-y;
                if(depth>0 && Water(x0+i,sea,z0+j) && !Water(x0+i,sea+1,z0+j)){
                    h[i,j]=depth;wet++;if(depth>=Berth.Depth)deep++;
                }else if(y>=sea && y<=sea+1){h[i,j]=0;bank++;}
                else h[i,j]=-1;
            }
        }
        int count=0;
        var rejected=new Dictionary<string,int>();
        // Only the detached depth array and integer coordinates cross threads.
        int y0=sea+1,tx=a.x,tz=a.z,minLength=p.kind=="commercial"?44:36;
        var planning=System.Threading.Tasks.Task.Run(()=>Berth.Find(h,x0,z0,y0,tx,tz,minLength).ToArray());
        while(!planning.IsCompleted)yield return true;
        var options=planning.GetAwaiter().GetResult();
        var profile=industry.GetValueOrDefault(p.id);
        var accepted=built.Values.Where(d=>d.id==p.id || d.id.StartsWith(p.id+"-")).OrderBy(d=>d.id.Length).ToList();
        string TryBuild(Dock option){
            var bankPoint=geometry.ToGeo(option.RoadEnd.x,option.RoadEnd.z);
            string id=accepted.Count==0?p.id:$"{p.id}-{accepted.Count+1}";
            var d=option with {id=id,source=a.@ref,bankLat=bankPoint.Lat,bankLon=bankPoint.Lon};
            var reason=PlaceHarbor(ref d,profile,accepted,x0,z0);
            if(reason!=null)return reason;
            built[id]=d;
            accepted.Add(d);
            api.WorldManager.SaveGame.StoreData(HarborKey,Encoding.UTF8.GetBytes(JsonConvert.SerializeObject(built.Values)));
            Log($"Harbor built {id}: end {d.x},{d.y},{d.z} direction {d.dx},{d.dz} length {d.length}, yard {d.Yard?.Width??0}x{d.Yard?.Depth??0}, considered {count}");
#if HARBORLAB
            if(lab)ReportHarbors();
#endif
            HarborPlaced?.Invoke(d);
            return null;
        }
        if(accepted.Count==0)foreach(var option in options){
            count++;
            if(slice.ElapsedMilliseconds>=5)yield return true;
            var reason=TryBuild(option);
            if(reason!=null){rejected[reason]=rejected.GetValueOrDefault(reason)+1;continue;}
            if(profile?.berths>1)yield return true;
            break;
        }
        if(accepted.Count>0){
            if(profile?.berths>accepted.Count){
                foreach(var sibling in MultiBerth.Find(accepted[0],options,accepted,profile.Side(accepted[0]))){
                    count++;
                    if(slice.ElapsedMilliseconds>=5)yield return true;
                    var why=TryBuild(sibling);
                    if(why!=null)rejected[why]=rejected.GetValueOrDefault(why)+1;
                    if(accepted.Count>=profile.berths)break;
                    if(why==null)yield return true;
                }
                Log($"Harbor {p.id}: {accepted.Count}/{profile.berths} berths from {options.Length} candidates, {string.Join(", ",rejected)}");
            }
            yield break;
        }
        Log($"Harbor {p.id} water Y={sea}, heights {low}..{high}, wet {wet}, deep {deep}, shore {bank}, plans {count}: {string.Join(", ",rejected)}");
        yield break;
    }
}
