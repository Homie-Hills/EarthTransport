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
    sealed class Port { public string country {get;set;}="LV"; public string id {get;set;} public string name {get;set;} public string kind {get;set;} public Anchor[] candidates {get;set;} [JsonIgnore] public string search; }
    sealed class Ports { public Port[] ports {get;set;} }
    const string HarborKey="earthtransport.harbors.lv.v1";
    const int Radius=4, Span=(2*Radius+1)*32;
    readonly Dictionary<string,Dock> built=new();
    readonly Queue<Port> requests=new();
    readonly HashSet<string> asked=new();
    Port[] ports;
    readonly PortIndex<Port> nearbyPorts=new();
    Dictionary<string,Port> portsById;
    long harborListener;
    int candidate,wait,scanPlayers,columns,refreshAt,refreshed;
    readonly Queue<(int x,int z)> nextWindows=new();
    (int x,int z) shift;
    bool expansion,stretch;
    IEnumerator<bool> survey;
    readonly System.Diagnostics.Stopwatch slice=new();
    double worstSlice;
    int slices;
    string phase;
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
        ports=ReadHarborData<Ports>("ports.json").ports
            .Concat(ReadHarborData<Ports>("baltic-ports.json").ports)
            .Concat(ReadHarborData<Ports>("world-ports.json").ports).ToArray();
        portsById=ports.ToDictionary(p=>p.id);
        foreach(var p in ports)p.search=Fold(p.name);
        ReadIndustry();
        // Prefer working quays to passenger landings. Stable ties preserve the original order.
        foreach(var p in ports)if(industry.TryGetValue(p.id,out var terminal)){
            p.candidates=p.candidates.OrderByDescending(a=>
                terminal.candidates.FirstOrDefault(c=>c.@ref==a.@ref)?.score??0).ToArray();
        }
        foreach(var p in ports)foreach(var a in p.candidates){
            geometry.FromGeo(a.lat,a.lon,out double x,out double z);
            a.x=(int)Math.Round(x);a.z=(int)Math.Round(z);
            nearbyPorts.Add(a.x,a.z,p);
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
        // A restarted lab can contain old berths in unloaded regions.
        // The ship probe should only visit this run's requested ports.
        var selected=Environment.GetEnvironmentVariable("ET_HARBOR_LAB").Split(',',StringSplitOptions.TrimEntries);
        var trial=built.Values.Where(d=>selected.Contains(d.id.Split('-')[0]));
        File.WriteAllText(path+".tmp",JsonConvert.SerializeObject(trial));
        File.Move(path+".tmp",path,true);
    }
#endif
    string HarborInfo(string term){
        if(ports==null)return "Harbors inactive.";
        var query=(term??"").Trim();
        int page=1, split=query.LastIndexOf(' ');
        if(split>0 && int.TryParse(query.Substring(split+1),out int number) && number>0){
            page=number;query=query.Substring(0,split).TrimEnd();
        }
        var key=Fold(query);
        if(key.Length==0)return $"{ports.Length} mapped ports. Use /etharbor NAME or a country code, e.g. /etharbor US 2. Use /etbuild harbor ID to request a site as admin.";
        key=built.Keys.FirstOrDefault(k=>Fold(k)==key)??key;
        bool country=key.Length==2&&ports.Any(t=>t.country.Equals(key,StringComparison.OrdinalIgnoreCase));
        var matches=portsById.TryGetValue(key.Split('-')[0],out var direct)?new[]{direct}:
            ports.Where(t=>country?t.country.Equals(key,StringComparison.OrdinalIgnoreCase):
                t.search.Contains(key)||t.id.Contains(key))
                .OrderByDescending(t=>t.search==key).ThenBy(t=>t.name,StringComparer.Ordinal).ToArray();
        if(matches.Length==0)return "No matching port.";
        int size=country?12:5, pages=(matches.Length+size-1)/size;
        if(page>pages)return $"Only {pages} page(s) of results.";
        var lines=new List<string>();
        foreach(var p in matches.Skip((page-1)*size).Take(size)){
            if(country){lines.Add($"{p.name} ({p.id})");continue;}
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
                if(d.clearance<Berth.Depth)state+=$" · shallow approach ({d.clearance} blocks)";
                if(id==p.id){
                    var others=built.Keys.Where(k=>k.StartsWith(p.id+"-")).ToArray();
                    if(others.Length>0)state+=$" · {others.Length+1} berths · see /etharbor {string.Join(", ",others)}";
                }else state=id+" · "+state;
            }
            lines.Add(FormattableString.Invariant($"{p.name} ({p.country}) · {p.id} · {p.kind} · {state} · /earth tp {lat:F6} {lon:F6}"));
        }
        if(pages>1)lines.Add($"Page {page}/{pages}"+(page<pages?$" · /etharbor {query} {page+1}":""));
        return lines.Count==0?"No matching berth.":string.Join("\n",lines);
    }
    string RequestHarbor(string name){
        if(ports==null)return "Harbors inactive.";
        var key=Fold(name);
        key=built.Keys.FirstOrDefault(k=>Fold(k)==key)??key;
        if(built.ContainsKey(key))return HarborInfo(key);
        if(!portsById.TryGetValue(key,out var p)){
            var exact=ports.Where(t=>t.search==key).ToArray();
            if(exact.Length>1)return "Several ports match. Use a port ID.\n"+HarborInfo(name);
            p=exact.FirstOrDefault();
        }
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
        phase="queue";
        slice.Restart();
        try{ StepHarbor(dt); }
        finally{
            slice.Stop();
            if(slice.ElapsedMilliseconds>=100)Log($"Harbor slow {phase} {slice.Elapsed.TotalMilliseconds:F2} ms");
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
            foreach(var p in nearbyPorts.Near(pos.X,pos.Z)){
                if(built.ContainsKey(p.id)||asked.Contains(p.id))continue;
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
        int cx0=expansion?main.X(-main.length/2):anchor.x+shift.x;
        int cz0=expansion?main.Z(-main.length/2):anchor.z+shift.z;
        try{
            var x0=((cx0>>5)-Radius)*32;
            var z0=((cz0>>5)-Radius)*32;
            // Deep water can begin beyond the edge of the window containing
            // the bank. Resurvey their union, so the whole pier is checked live.
            var extend=stretch && !expansion?shift:default;
            x0-=Math.Max(0,extend.x);
            z0-=Math.Max(0,extend.z);
            int width=Span+Math.Abs(extend.x),height=Span+Math.Abs(extend.z);
            int rows=height/32,total=rows*(width/32);
            if(x0<0 || z0<0 || x0+width>api.World.BlockAccessor.MapSizeX || z0+height>api.World.BlockAccessor.MapSizeZ){
                Advance(expansion);return;
            }
            phase="columns";
            if(columns<total){
                if(columns==0)Log($"Harbor {site.id} survey {candidate+1} at {cx0},{cz0} shift {shift.x},{shift.z}");
                int end=Math.Min(total,columns+(dt>0.25?1:4));
                while(columns<end){
                    int index=columns++;
                    api.WorldManager.LoadChunkColumn((x0>>5)+index/rows,(z0>>5)+index%rows,lab);
                    if(slice.ElapsedMilliseconds>=5)break;
                }
                return;
            }
            var ba=api.World.BlockAccessor;
            phase="ready";
            bool ready=true;
            for(int i=0;i<width && ready;i+=32)
            for(int j=0;j<height;j+=32){
                if(ba.GetChunkAtBlockPos(x0+i,api.World.SeaLevel,z0+j)==null||
                   api.WorldManager.GetMapChunk((x0+i)>>5,(z0+j)>>5)?.WorldGenTerrainHeightMap==null){ready=false;break;}
            }
            if(!ready && ++wait<1200){
                // Recheck each expired column just before the request. Keep retries
                // within the same per-tick budget as the initial survey.
                if(wait is 160 or 400 or 800){refreshAt=0;refreshed=0;}
                if(wait>=160 && refreshAt<total){
                    phase="refresh";
                    int sent=0;
                    while(refreshAt<total && sent<(dt>0.25?1:4) && slice.ElapsedMilliseconds<5){
                        int index=refreshAt++;
                        int x=(x0>>5)+index/rows,z=(z0>>5)+index%rows;
                        if(ba.GetChunkAtBlockPos(x*32,api.World.SeaLevel,z*32)!=null &&
                           api.WorldManager.GetMapChunk(x,z)?.WorldGenTerrainHeightMap!=null)continue;
                        api.WorldManager.LoadChunkColumnPriority(x,z,new ChunkLoadOptions{KeepLoaded=false});
                        refreshed++;
                        sent++;
                    }
                    if(refreshAt==total)Log($"Harbor {site.id} refreshed {refreshed} missing columns");
                }
                return;
            }
            if(!ready)Log($"Harbor {site.id} survey timed out");
            else{
                survey??=SurveyHarbor(site,anchor,x0,z0,width,height).GetEnumerator();
                phase="survey";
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
        columns=wait=refreshAt=refreshed=0;
    }
    void Advance(bool done){
        ResetSurvey();
        if(!done && nextWindows.TryDequeue(out shift))return;
        nextWindows.Clear();
        stretch=false;
        shift=default;
        if(!done && ++candidate<requests.Peek().candidates.Length)return;
        candidate=0;
        var p=requests.Dequeue();
        if(!built.ContainsKey(p.id))Log($"Harbor {p.id} deferred");
        if(requests.Count==0)Log($"Harbor queue complete, {built.Count} built");
    }

    IEnumerable<bool> SurveyHarbor(Port p,Anchor a,int x0,int z0,int width,int height){
        var ba=api.World.BlockAccessor;
        int sea=api.World.SeaLevel;
        var pos=new BlockPos(0);
        bool Water(int x,int y,int z){
            var b=ba.GetBlock(pos.Set(x,y,z),BlockLayersAccess.Fluid);
            return b.IsLiquid() && b.Code.Path.Contains("water");
        }
        bool Uncovered(int x,int y,int z)=>ba.GetBlock(pos.Set(x,y+1,z),BlockLayersAccess.Fluid).Id==0;
        // SeaLevel is a reference plane. Use the actual surface of the
        // dominant water body, even when river and sea elevations differ.
        var levels=new int[7];
        for(int i=0;i<width;i+=6){
            if(slice.ElapsedMilliseconds>=5)yield return true;
            phase="water level";
            for(int j=0;j<height;j+=6)
            for(int k=6;k>=0;k--)if(Water(x0+i,sea+k-3,z0+j)){levels[k]++;break;}
        }
        if(levels.Max()>0)sea+=Array.IndexOf(levels,levels.Max())-3;
        // Large inland lakes can sit far above the ocean. A water block at
        // the top of the narrow scan may still be submerged. Check actual
        // exposed water at the rain surface before selecting an inland level.
        bool inland=false;
        if(p.id.StartsWith("wpi",StringComparison.Ordinal) && (levels.Max()<36 || levels[6]==levels.Max())){
            var counts=new Dictionary<int,int>();
            for(int i=0;i<width;i+=6){
                if(slice.ElapsedMilliseconds>=5)yield return true;
                for(int j=0;j<height;j+=6){
                    int x=x0+i,z=z0+j;
                    var rain=api.WorldManager.GetMapChunk(x>>5,z>>5)?.RainHeightMap;
                    if(rain==null)continue;
                    int y=rain[(i&31)+32*(j&31)];
                    if(y<Berth.Depth || y+Berth.Headroom+1>=ba.MapSizeY)continue;
                    if(Water(x,y,z)&&Uncovered(x,y,z))counts[y]=counts.GetValueOrDefault(y)+1;
                }
            }
            var dominant=counts.OrderByDescending(c=>c.Value).ThenBy(c=>c.Key).FirstOrDefault();
            if(dominant.Value>=36 && Math.Abs(dominant.Key-api.World.SeaLevel)>3){
                sea=dominant.Key;
                inland=true;
            }
        }
        if(slice.ElapsedMilliseconds>=5)yield return true;
        var h=new int[width,height];
        int wet=0,deep=0,bank=0,low=int.MaxValue,high=0;
        for(int cx=0;cx<width;cx+=32)
        for(int cz=0;cz<height;cz+=32){
            if(slice.ElapsedMilliseconds>=5)yield return true;
            phase="depth grid";
            var heights=api.WorldManager.GetMapChunk((x0+cx)>>5,(z0+cz)>>5).WorldGenTerrainHeightMap;
            for(int k=0;k<1024;k++){
                if((k&127)==0 && slice.ElapsedMilliseconds>=5)yield return true;
                int i=cx+(k&31),j=cz+(k>>5),y=heights[k];
                low=Math.Min(y,low);high=Math.Max(y,high);
                int depth=sea-y;
                if(inland && depth<Berth.Depth && Water(x0+i,sea,z0+j)){
                    // Lake terrain maps can report the surface in place of
                    // the bed. A pile may reach at most 32 water blocks.
                    depth=1;
                    while(depth<=32 && sea>=depth && Water(x0+i,sea-depth,z0+j))depth++;
                }
                if(depth>0 && Water(x0+i,sea,z0+j) && Uncovered(x0+i,sea,z0+j)){
                    h[i,j]=depth;wet++;if(depth>=Berth.Depth)deep++;
                }else if(y>=sea && y<=sea+1){h[i,j]=0;bank++;}
                else h[i,j]=-1;
            }
        }
#if HARBORLAB
        if(lab){
            var grid=new byte[width*height];
            for(int j=0;j<height;j++)for(int i=0;i<width;i++)grid[j*width+i]=(byte)(h[i,j]+1);
            File.WriteAllBytes(Path.Combine(api.GetOrCreateDataPath("HarborProbe"),$"{p.id}_{x0}_{z0}_{sea}_{width}.depth"),grid);
        }
#endif
        int count=0;
        var rejected=new Dictionary<string,int>();
        // Only the detached depth array and integer coordinates cross threads.
        int y0=sea+1,tx=a.x,tz=a.z,minLength=p.kind=="commercial"?44:36;
        bool extended=width>Span || height>Span;
        var planning=System.Threading.Tasks.Task.Run(()=>Berth.Survey(h,x0,z0,y0,tx,tz,minLength,extended));
        while(!planning.IsCompleted)yield return true;
        var options=planning.GetAwaiter().GetResult();
        var profile=industry.GetValueOrDefault(p.id);
        var accepted=built.Values.Where(d=>d.id==p.id || d.id.StartsWith(p.id+"-")).OrderBy(d=>d.id.Length).ToList();
        string TryBuild(Dock option){
            var bankPoint=geometry.ToGeo(option.RoadEnd.x,option.RoadEnd.z);
            string id=accepted.Count==0?p.id:$"{p.id}-{accepted.Count+1}";
            var d=option with {id=id,source=a.@ref,bankLat=bankPoint.Lat,bankLon=bankPoint.Lon};
            phase="construction";
            var reason=PlaceHarbor(ref d,profile,accepted,x0,z0,width,height);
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
        if((p.candidates.Length==1 || p.candidates[1].@ref.Contains("/ne")) && p.id.StartsWith("wpi",StringComparison.Ordinal)
           && shift==default && bank>0 && wet>0){
            stretch=deep<2000;
            foreach(var delta in Waterfront.Next(h))nextWindows.Enqueue(delta);
        }
        Log($"Harbor {p.id} water Y={sea}, heights {low}..{high}, wet {wet}, deep {deep}, shore {bank}, plans {count}: {string.Join(", ",rejected)}");
        yield break;
    }
}
