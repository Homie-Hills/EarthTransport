using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Newtonsoft.Json;
using rustandrailroads2;
using rnrworldgen.Game;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Vintagestory.API.MathTools;
using EarthTransport.Latvia;
using Air=VpAirfields.Game;

// Laboratory only. Never load on a player server.
public class FullCheck : ModSystem
{
    public override double ExecuteOrder()=>2;
    ICoreServerAPI api;
    RailWorldgenSystem rail;
    Air.AirfieldsModSystem air;
    RailRoutingSystem routing;
    LatviaPlan p;
    string dir;
    class Work
    {
        public string id,key,dep1,dep2;
        public int x,z,field=-1;
#if CENTRAL
        public string[] localRail;
#endif
        public DateTime started;
        public bool submitted;
    }
    List<Work> work=new(),running=new();
    Dictionary<string,string> done=new();
    HashSet<string> retry=new();
    DateTime next,nextGraph;
    bool finished;
    readonly List<int[]> missing=new();
    bool inspected;
    int concurrency=3;
    DateTime demoDeadline;
    void Say(string s)=>api.Logger.Notification("[LVFull] "+s);
    void Write(string file,object obj)
    {
        var path=Path.Combine(dir,file+".json");
        using(var writer=File.CreateText(path+".tmp"))
            JsonSerializer.CreateDefault().Serialize(writer,obj);
        // Antivirus and Windows readers can briefly prevent an atomic replace.
        for(int attempt=0;;attempt++){
            try{File.Move(path+".tmp",path,true);break;}
            catch(Exception e) when ((e is UnauthorizedAccessException || e is IOException) && attempt<40){
                System.Threading.Thread.Sleep(25);
            }
        }
    }
#if CENTRAL
    public override void Dispose(){BatchTuning.Close();base.Dispose();}
#endif
    public override void StartServerSide(ICoreServerAPI server)
    {
        api=server;
        api.Event.ServerRunPhase(EnumServerRunPhase.WorldReady,()=>{
            dir=api.GetOrCreateDataPath("FullCheck");
#if CENTRAL
            BatchTuning.Install(api,dir);
#endif
            if(!File.Exists(Path.Combine(dir,"inspect")))return;
            try{InspectBlocks();}
            catch(Exception e){Say("Inspection failed "+e);Write("blocks",new{error=e.Message});}
        });
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            p=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            if(p==null)throw new Exception("Expected enrolled Latvia world");
            rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
            air=api.ModLoader.GetModSystem<Air.AirfieldsModSystem>();
            routing=api.ModLoader.GetModSystem<RailRoutingSystem>();
            dir=api.GetOrCreateDataPath("FullCheck");
            if(rail.Registry.Get("l177_177_77")?.State!=SiteState.Placed)
                demoDeadline=DateTime.UtcNow.AddMinutes(6);
#if CENTRAL
            var jobFile=Path.Combine(dir,"rail-jobs.txt");
            if(File.Exists(Path.Combine(dir,"unplayed-lab-copy")) && File.Exists(jobFile) &&
               int.TryParse(File.ReadAllText(jobFile),out int jobs) && jobs>=1 && jobs<=6)
                concurrency=jobs;
            Say($"Using {concurrency} concurrent jobs");
#endif
            rail.Config.ParallelJobs=concurrency;
            rail.Config.MsPerTick=38;
            var stops=p.Stations.Select((s,i)=>new Work{id="S"+i,key=s.Key,x=s.X,z=s.Z}).ToArray();
            var links=p.Lines.Select((l,i)=>new Work{id="L"+i,key=l.Key,dep1=l.From.Key,dep2=l.To.Key,
                x=(l.From.X+l.To.X)/2,z=(l.From.Z+l.To.Z)/2}).ToArray();
            var fields=p.Airports.Select((a,i)=>new Work{id="A"+i,key=a.Key,x=a.CenterX,z=a.CenterZ,field=i}).ToArray();
            work.AddRange(stops.Concat(links).OrderBy(w=>Math.Abs(w.x-2169400)+Math.Abs(w.z-368030)).ThenBy(w=>w.id));
            work.AddRange(fields);
            Write("index",work.Select(w=>new{w.id,w.key,w.x,w.z,w.dep1,w.dep2}));
            Write("traces",p.Tracks.ToDictionary(k=>k.Key,k=>k.Value.Select(v=>new[]{v.Item1,v.Item2})));
            if(File.Exists(Path.Combine(dir,"restore"))){

                foreach(var w in work)Check(w);
                Restore();
                return;
            }
            if(File.Exists(Path.Combine(dir,"verify"))){
                foreach(var w in work)Check(w);
                Verify();
                return;
            }
            var only=Path.Combine(dir,"only.txt");
            if(File.Exists(only)){
                var ids=File.ReadAllLines(only).ToHashSet();
                var deps=work.Where(w=>ids.Contains(w.id)).SelectMany(w=>new[]{w.dep1,w.dep2}).ToHashSet();
                work.RemoveAll(w=>!ids.Contains(w.id)&&!deps.Contains(w.key));
                if(work.Count==0)throw new InvalidDataException("No matching work");
#if CENTRAL
                // Recheck only terrain predating this catalogue in the private
                // continuation lab. Give it priority so a conflict is seen early.
                if(File.Exists(Path.Combine(dir,"origin.json")) && File.Exists(Path.Combine(dir,"add-border")) &&
                   File.Exists(Path.Combine(dir,"unplayed-lab-copy"))){
                    foreach(var w in work.Where(t=>t.field>=162)){
                        var a=air.Registry.Get(w.key);
                        if(a?.State==Air.SiteState.Skipped && a.Reservation==null && !(a.DiscoveredBy?.Count>0) &&
                           a.Reason?.Contains("Gelände schon vorhanden")==true)
                            retry.Add(w.id);
                    }
                }
                if(work.Count>1000 && File.Exists(Path.Combine(dir,"batch-tuning")) &&
                   File.Exists(Path.Combine(dir,"unplayed-lab-copy"))){
                    // Preserve explicit priorities below. Elsewhere, sweep nearby jobs
                    // together so that the second approach can reuse recently loaded terrain.
                    var railWork=work.Where(t=>t.field<0).ToArray();
                    foreach(var a in work.Where(t=>t.field>=0)){
                        a.localRail=railWork.Where(t=>Math.Abs(t.x-a.x)<1300 && Math.Abs(t.z-a.z)<1300)
                            .Select(t=>t.key).ToArray();
                    }
                    work=work.OrderBy(w=>BatchTuning.Cell(w.x,w.z))
                        .ThenBy(w=>w.field>=0?2:w.dep1==null?1:0).ToList();
                    Say("Spatial batch dispatch with local rail priority");
                }
                var first=Path.Combine(dir,"first.txt");
                if(File.Exists(first)){
                    var heads=File.ReadAllLines(first).ToHashSet();
                    var endpoints=work.Where(w=>heads.Contains(w.id)).SelectMany(w=>new[]{w.dep1,w.dep2}).ToHashSet();
                    work=work.OrderBy(w=>retry.Contains(w.id)?-1:heads.Contains(w.id)||endpoints.Contains(w.key)?0:1).ToList();
                }
                if(work.Any(w=>w.localRail!=null)){
                    Write("schedule",work.Select(w=>w.id));
                }
#endif
            }
            var retryFile=Path.Combine(dir,"retry.txt");
            if(File.Exists(retryFile)){
                retry=File.ReadAllLines(retryFile).ToHashSet();
                foreach(var w in work.Where(t=>retry.Contains(t.id))){
                    var r=rail.Registry.Get(w.key);
                    if(w.field>=0||r==null||r.PlayerEdited||!Retryable(r))
                        retry.Remove(w.id);
                }
            }
            foreach(var w in work)Check(w);
            Say($"Loaded {done.Count}/{work.Count} existing decisions");
            void Begin()=>api.Event.RegisterGameTickListener(_=>{if(finished)return;try{Tick();}catch(Exception e){
                Say(e.ToString());finished=true;Write("progress",new{final=true,error=e.ToString()});
            }},200);
#if CENTRAL
            Approach.Before(api,p,rail,dir,Begin);
#else
            Begin();
#endif
        });
    }
    // Inspect the previous export against saved terrain before normal chunk loading,
    // so generation and automatic repairs cannot hide missing rail blocks.
    class SavedNode {public int[] pos {get;set;}}
    void InspectBlocks()
    {
        var nodes=JsonConvert.DeserializeObject<SavedNode[]>(File.ReadAllText(Path.Combine(dir,"graph.json")));
        var columns=nodes.GroupBy(n=>(x:n.pos[0]/32,z:n.pos[2]/32));
        var absent=new List<object>();
        int read=0,checkedNodes=0;
        foreach(var group in columns){
            var chunks=api.WorldManager.BlockingLoadChunkColumn(group.Key.x,group.Key.z);
            try{
                foreach(var n in group){
                    int x=n.pos[0],y=n.pos[1],z=n.pos[2];
                    int index=((y%32)*32+z%32)*32+x%32;
                    var chunk=chunks?.ElementAtOrDefault(y/32);
                    var block=chunk==null?null:api.World.GetBlock(chunk.UnpackAndReadBlock(index,BlockLayersAccess.Solid));
                    if(block?.Code?.Domain!="rustandrailroads2"){
                        absent.Add(new{n.pos,found=block?.Code?.ToString()??"missing chunk"});
                        missing.Add(n.pos);
                    }
                    checkedNodes++;
                }
            }finally{
                if(chunks!=null)foreach(var c in chunks)c?.Dispose();
            }
            if(++read%1000==0)Say($"Checked {read} columns, {checkedNodes} nodes, {absent.Count} missing");
        }
        var points=nodes.Select(n=>string.Join(",",n.pos)).OrderBy(x=>x,StringComparer.Ordinal);
        var bytes=System.Text.Encoding.UTF8.GetBytes(string.Join("\n",points));
        var coordinates=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(bytes));
        Write("blocks",new{columns=read,checkedNodes,coordinates,absent});
        inspected=true;
        Say($"Checked all {read} columns, {checkedNodes} nodes, {absent.Count} missing");
    }
    bool debrisInspected;
    void Restore()
    {
        if(!inspected || missing.Count>1500)throw new InvalidDataException("Check disk survey before repair");
        var records=rail.Registry.All().Where(r=>r.State==SiteState.Placed).ToList();
#if BALTIC
        var fragment=Path.Combine(dir,"orphan.json");
        if(!debrisInspected && File.Exists(fragment) && File.Exists(Path.Combine(dir,"large-batch")) &&
           File.Exists(Path.Combine(dir,"unplayed-lab-copy"))){
            debrisInspected=true;
            var cells=JsonConvert.DeserializeObject<int[][]>(File.ReadAllText(fragment)).Select(Track.Pos).ToHashSet();
            var absent=missing.Select(Track.Pos).ToHashSet();
            if(cells.Count>20 || !cells.Overlaps(absent))throw new InvalidDataException("Unexpected orphan list");
            void Validate(){
                foreach(var r in records){
                    if(r.Nodes?.Any(x=>cells.Contains(Track.Pos(x)))==true ||
                       (r.IsStation&&cells.Any(p=>Math.Abs(r.X-p.X)<100&&Math.Abs(r.Z-p.Z)<100)))
                        throw new InvalidDataException("Overlaps "+r.Key);
                    foreach(var loop in r.Loops??new List<int[]>()){
                        var path=new List<BlockPos>();
                        LoopJob.Parse(loop,path,new List<BlockPos>());
                        if(cells.Overlaps(path))throw new InvalidDataException("Passing loop "+r.Key);
                    }
                }
                foreach(var node in routing.Graph.Nodes.Values)
                    if((cells.Contains(node.Pos)&&!string.IsNullOrEmpty(node.Name)) ||
                       node.Out.Any(e=>cells.Contains(node.Pos)!=cells.Contains(e.To)))
                        throw new InvalidDataException("Attached fragment "+node.Pos);
            }
            Validate();
            var cols=cells.Select(pt=>(x:pt.X/32,z:pt.Z/32)).Distinct().ToArray();
            foreach(var c in cols)api.WorldManager.LoadChunkColumn(c.x,c.z,true);
            long token=0;int ticks=0;
            token=api.Event.RegisterGameTickListener(_=>{
                if(++ticks<25)return;
                api.Event.UnregisterGameTickListener(token);
                try{
                    Validate();
                    var ba=api.World.BlockAccessor;
                    var net=api.ModLoader.GetModSystem<RailNetworkSystem>();
                    foreach(var pt in cells){
                        if(ba.GetChunkAtBlockPos(pt)==null||api.World.Claims.Get(pt)?.Length>0)
                            throw new InvalidDataException("Cannot check "+pt);
                        if(ba.GetBlockEntity(pt) is BEPlatform b &&
                           (b.ConnectedNodes.Any(x=>!cells.Contains(x))||b.Levers.Count>0))
                            throw new InvalidDataException("Extra connection at "+pt);
                    }
                    foreach(var pt in cells){
                        if(ba.GetBlockEntity(pt) is BEPlatform)Track.Remove(api,pt);
                        net.RemoveNode(pt);
                        ba.GetChunkAtBlockPos(pt)?.MarkModified();
                    }
                    missing.RemoveAll(pos=>cells.Contains(Track.Pos(pos)));
                    Say("Removed detached unregistered fragment "+cells.Count);
                    File.Move(fragment,fragment+".done",true);
                    Restore();
                }catch(Exception e){Write("progress",new{error=e.ToString()});}
            },200);
            return;
        }
        if(missing.Count>0 && File.Exists(Path.Combine(dir,"large-batch")) &&
            File.Exists(Path.Combine(dir,"unplayed-lab-copy"))){
            var absent=missing.Select(Track.Pos).ToHashSet();
            foreach(var r in records.Where(r=>!r.IsStation&&!r.PlayerEdited&&r.Loops?.Count>0)){
                var inner=new HashSet<BlockPos>();
                foreach(var loop in r.Loops){
                    var path=new List<BlockPos>();
                    LoopJob.Parse(loop,path,new List<BlockPos>());
                    foreach(var n in path.Skip(1).SkipLast(1))inner.Add(n);
                }
                if(!inner.Overlaps(absent))continue;
                // The generator stores passing sidings separately from the line.
                // Remove only its recorded sidings, never touch the through track.
                var spec=p.Lines.Single(t=>t.Key==r.Key);
                if(records.Any(other=>other.Nodes?.Any(x=>inner.Contains(Track.Pos(x)))==true))
                    throw new InvalidDataException("Loop overlaps line "+r.Key);
                var net=api.ModLoader.GetModSystem<RailNetworkSystem>();
                var cleanup=LoopJob.RemoveLoops(rail,r,r.Key);
                Say("Restoring passing loop "+r.Key);
                long id=0;
                id=api.Event.RegisterGameTickListener(_=>{
                    if(cleanup.MoveNext())return;
                    api.Event.UnregisterGameTickListener(id);
                    cleanup.Dispose();
                    foreach(var x in inner.Where(absent.Contains))net.RemoveNode(x);
                    missing.RemoveAll(x=>inner.Contains(Track.Pos(x)));
                    rail.AddJob(new LoopJob(rail,spec,r));
                    Restore();
                },200);
                return;
            }
        }
#endif
        var lines=records.Where(r=>!r.IsStation && r.Nodes!=null)
            .SelectMany(r=>r.Nodes.Select(pt=>(key:(pt[0],pt[1],pt[2]),r))).ToLookup(v=>v.key,v=>v.r);
        var yards=records.Where(r=>r.IsStation).ToList();
        var inUse=routing.Graph.Nodes.Values.SelectMany(n=>n.Out.Select(e=>e.To))
            .Concat(routing.Graph.Nodes.Values.Where(n=>n.Out.Any()||!string.IsNullOrEmpty(n.Name)).Select(n=>n.Pos)).ToHashSet();
        var damaged=new HashSet<SiteRecord>();
        // JoinLineEnd covers entrances only. An internal break needs the line
        // generator even when both saved blocks still exist.
        foreach(var r in records.Where(r=>!r.IsStation && r.Nodes!=null)){
            BlockPos last=null;
            foreach(var xyz in r.Nodes){
                var next=new BlockPos(xyz[0],xyz[1],xyz[2],0);
                if(last!=null && !last.Equals(next) &&
                    (routing.Graph.Get(last)?.EdgeTo(next)==null || routing.Graph.Get(next)?.EdgeTo(last)==null)){
                    damaged.Add(r);
                    break;
                }
                last=next;
            }
        }
        foreach(var pos in missing){
            var line=lines[(pos[0],pos[1],pos[2])].FirstOrDefault();
            if(line!=null){damaged.Add(line);continue;}
            // Rebuilt lines can leave an isolated, unnamed entry at a superseded position.
            if(!inUse.Contains(new BlockPos(pos[0],pos[1],pos[2],0)))continue;
            // Yard nodes have no line record. Only consider an unambiguous local yard.
            double Distance(SiteRecord r)=>Math.Sqrt(Math.Pow(r.X-pos[0],2)+Math.Pow(r.Z-pos[2],2));
            var near=yards.Where(r=>Distance(r)<=90).OrderBy(Distance).ToList();
            if(near.Count==1)damaged.Add(near[0]);
            else Say("Unassigned node "+string.Join(",",pos));
        }
        var todo=new Queue<SiteRecord>(damaged.Where(r=>!r.PlayerEdited).OrderByDescending(r=>r.IsStation).ThenBy(r=>r.Key));
        Say($"Restoring {todo.Count} sites and lines");
        long listener=0;
        int idle=0;
        listener=api.Event.RegisterGameTickListener(_=>{
            if(rail.QueuedJobs>0){idle=0;return;}
            if(++idle<8)return;
            if(todo.Count==0){
                api.Event.UnregisterGameTickListener(listener);
#if REGIONAL
                RegionalProbe.ConnectExits(api,p,rail,routing,Rejoin);
#else
                Rejoin();
#endif
                return;
            }
            var r=todo.Dequeue();
            idle=0;
            if(r.PlayerEdited || r.State!=SiteState.Placed)return;
            bool started=r.IsStation?rail.RebuildStation(r,"rail block missing from save"):rail.Rebuild(r);
            Say($"Restore {r.Key} started={started}");
        },200);
    }
    bool Retryable(SiteRecord r)
    {
        // These new approaches can close adjacent exits. Rebuild them only on
        // the unplayed national lab, by explicit request and before the final audit.
        if(!r.IsStation && r.State==SiteState.Placed && !r.PlayerEdited &&
           File.Exists(Path.Combine(dir,"large-batch"))&&File.Exists(Path.Combine(dir,"unplayed-lab-copy"))&&
           File.Exists(Path.Combine(dir,"refit")) &&
           (r.Key=="l1000149_1000149_1000075"||r.Key=="n2000155_2000155_2000156"||
            r.Key=="l2000437_2000437_2000154"||r.Key=="n2000438_2000438_2000154"))return true;
        if(!r.IsStation)return r.State==SiteState.Failed || (r.State==SiteState.Skipped &&
            (r.Reason??"").Contains("station not built"));
        // The shared reservation includes a halo. Retry a skipped yard only if its
        // actual plan clears the generator's levelled airfield rectangle with room to spare.
        if(r.State!=SiteState.Skipped || !(r.Reason??"").Contains("area reserved by vintageplanes"))return false;
        var box=rail.RawStation(r.Key).Footprint.Grow(16);
        return p.Airports.All(a=>{
            var runway=a.LevelRect;
            return runway.X0>=box.X2 || runway.Z0>=box.Z2 || runway.X1<=box.X1 || runway.Z1<=box.Z1;
        });
    }
    // Check both direct neighbours and cross-country journeys with the mod's own route search.
    // Spread calls over ticks so a failed long-distance search cannot block every other test.
    void Verify()
    {
        var tests=new Queue<(string kind,string from,string to)>();
        void Add(string kind,string a,string b){
            if(a==b)return;
            tests.Enqueue((kind,a,b));
            tests.Enqueue((kind,b,a));
        }
#if CENTRAL
        var selected=Path.Combine(dir,"only.txt");
        var subset=File.Exists(selected)?File.ReadAllLines(selected).ToHashSet():null;
        for(int i=0;i<p.Lines.Count;i++){
            var l=p.Lines[i];
            if(subset==null||subset.Contains("L"+i))Add("section",l.From.Name,l.To.Name);
        }
#else
        foreach(var l in p.Lines)Add("section",l.From.Name,l.To.Name);
#endif
#if REGIONAL
        var byId=p.Data.stations.ToDictionary(s=>s.uid,s=>s.name);
#if CENTRAL
        if(subset==null)
#endif
        foreach(var s in p.Data.stations.Where(s=>s.kind!="border"&&s.kind!="loop"))
            Add("journey",byId[s.hub],s.name);
#else
        var museum=new[]{"Muzejs","Priedes","Kalns","Pludmale"}.ToHashSet();
        foreach(var s in p.Data.stations.Where(s=>s.kind!="border"&&s.kind!="loop"))
            Add("journey",museum.Contains(s.name)?"Muzejs":"Rīga Centrālā",s.name);
#endif
        var legs=Path.Combine(dir,"audit","legs.json");
        if(File.Exists(legs))
            foreach(var pair in JsonConvert.DeserializeObject<string[][]>(File.ReadAllText(legs)))
                Add("leg",pair[0],pair[1]);
        var results=new List<object>();
#if REGIONAL
        var segments=new Dictionary<BlockPos,int>();
        for(int k=0;k<p.Lines.Count;k++){
            var rec=rail.Registry.Get(p.Lines[k].Key);
            if(rec?.Nodes==null)continue;
            foreach(var xyz in rec.Nodes)segments[Track.Pos(xyz)]=k;
        }
        var geometry=new List<int[]>();
        var checks=new List<object>();
        var live=api.ModLoader.GetModSystem<LatviaSystem>().Router;
        void TestLive(string text){
            var watch=System.Diagnostics.Stopwatch.StartNew();
            var answer=live.Find(text);
            checks.Add(new{text,answer,ms=watch.Elapsed.TotalMilliseconds});
        }
        var extra=new Queue<string>(new[]{"Lugazi > Valga","Valga","Riga > Muzejs","Valga > Valga","No such place","Jelgava > Valmiera"});
#if BALTIC
#if EUROPE
        foreach(string dest in new[]{"Trakiszki","Suwałki","Augustów","Białystok"}){
            extra.Enqueue("Vilnius > "+dest);
            extra.Enqueue(dest+" > Vilnius");
        }
#endif
        foreach(var pair in new[]{("Valga","Tartu"),("Valga","Antsla"),("Tallinn","Tondi"),("Vilnius","Oro uostas"),
                ("Rīga Centrālā","Tartu"),("Rīga Centrālā","Joniškis"),("Rīga Centrālā","Rokiškis"),
                ("Rīga Centrālā","Turmantas"),("Rīga Centrālā","Mažeikiai")}){
            extra.Enqueue(pair.Item1+" > "+pair.Item2);
            extra.Enqueue(pair.Item2+" > "+pair.Item1);
        }
#endif
#endif
#if CENTRAL
        if(subset!=null)extra.Clear();
#endif
        var delay=DateTime.UtcNow.AddSeconds(12);
        long id=0;
        id=api.Event.RegisterGameTickListener(_=>{
            if(DateTime.UtcNow<delay)return;
            var graph=routing.Graph;
            var timer=System.Diagnostics.Stopwatch.StartNew();
            while(tests.Count>0 && timer.ElapsedMilliseconds<25){
                var (kind,a,b)=tests.Dequeue();
                var start=graph.FindByName(a);
                var end=graph.FindByName(b);
                var error="missing platform";
                RailRoute path=null;
                if(start.Count!=0&&end.Count!=0){
                    var options=start.SelectMany(n=>n.Out.Select(e=>(n.Pos,e.To,(double)e.Length))).ToList();
                    path=routing.FindRoute(options,end.Select(n=>n.Pos).ToList(),start[0].Gauge,out error,out int count,null);
                }
                results.Add(new{kind,a,b,ok=path!=null,error,length=path?.Length,nodes=path?.Nodes.Count});
#if REGIONAL
                geometry.Add(path?.Nodes.Where(segments.ContainsKey).Select(n=>segments[n]).Distinct().ToArray()??Array.Empty<int>());
                if(kind=="journey")TestLive(a+" > "+b);
#endif
            }
            if(tests.Count>0)return;
#if REGIONAL
            if(extra.Count>0){TestLive(extra.Dequeue());return;}
            Write("live",checks);
#endif
            api.Event.UnregisterGameTickListener(id);
            Write("routes",results);
#if REGIONAL
            Write("route-lines",geometry);
#endif
            Report(true);
            Say("Verification complete "+results.Count);
        },100);
    }
#if CENTRAL
    // Sample along the built node chords as each section enters the registry.
    // This is an early warning. The final audit repeats it after rejoining.
    void Observe(Work w)
    {
        var e=p.Lines[int.Parse(w.id.Substring(1))];
        var a=rail.Registry.Get(e.From.Key);var b=rail.Registry.Get(e.To.Key);
        var start=e.NS?a?.PortalS:a?.PortalE;
        var end=e.NS?b?.PortalN:b?.PortalW;
        var chain=rail.Registry.Get(w.key)?.Nodes;
        var trace=p.Tracks[w.key];
        var pts=new List<BlockPos>();
        void Point(int[] v){
            if(v==null)return;
            var pt=Track.Pos(v);
            if(pts.Count==0 || !pts.Last().Equals(pt))pts.Add(pt);
        }
        Point(start);
        if(chain!=null)foreach(var v in chain)Point(v);
        Point(end);
        var g=routing.Graph;
        int broken=0,samples=0;
        double maximum=0,total=0;
        for(int k=1;k<pts.Count;k++){
            var u=pts[k-1];var v=pts[k];
            if(g.Get(u)?.EdgeTo(v)==null || g.Get(v)?.EdgeTo(u)==null)broken++;
            int n=Math.Max(1,(int)Math.Ceiling(Math.Sqrt(Math.Pow(u.X-v.X,2)+Math.Pow(u.Z-v.Z,2))/4));
            for(int j=k==1?0:1;j<=n;j++){
                double x=u.X+(v.X-u.X)*j/(double)n,z=u.Z+(v.Z-u.Z)*j/(double)n;
                double best=double.MaxValue;
                for(int i=1;i<trace.Length;i++){
                    var o=trace[i-1];var q=trace[i];
                    double dx=q.X-o.X,dz=q.Z-o.Z;
                    var t=Math.Clamp(((x-o.X)*dx+(z-o.Z)*dz)/Math.Max(.0001,dx*dx+dz*dz),0,1);
                    double rx=x-o.X-t*dx,rz=z-o.Z-t*dz;
                    best=Math.Min(best,rx*rx+rz*rz);
                }
                best=Math.Sqrt(best);
                total+=best;maximum=Math.Max(maximum,best);samples++;
            }
        }
        bool connected=start!=null && end!=null && samples>0 && broken==0;
        var record=new{w.id,from=e.From.Name,to=e.To.Name,connected,broken,samples,
            mean=Math.Round(total/Math.Max(1,samples),2),maximum=Math.Round(maximum,2)};
        File.AppendAllText(Path.Combine(dir,"alignment.jsonl"),JsonConvert.SerializeObject(record)+"\n");
    }
#endif
    void Record(Work w,string state,string reason)
    {
        if(!done.TryAdd(w.key,state))return;
#if CENTRAL
        if(state=="Placed" && w.dep1!=null && File.Exists(Path.Combine(dir,"add-border")))Observe(w);
#endif
        File.AppendAllText(Path.Combine(dir,"events.jsonl"),JsonConvert.SerializeObject(new{at=DateTime.UtcNow,w.id,w.key,state,reason})+"\n");
        if(state!="Placed")Say($"{w.id} {w.key} {state} {reason}");
    }
    bool Check(Work w)
    {
        if(retry.Contains(w.id))return false;
        var a=w.field<0?null:air.Registry.Get(w.key);
        var r=w.field>=0?null:rail.Registry.Get(w.key);
#if CENTRAL
        if(!w.submitted && r?.State==SiteState.Skipped && !r.PlayerEdited &&
           File.Exists(Path.Combine(dir,"unplayed-lab-copy")) && File.Exists(Path.Combine(dir,"add-border")) &&
           r.Reason?.Contains("terrain existed")==true){
            retry.Add(w.id);
            return false;
        }
#endif
        var state=r?.State.ToString()??a?.State.ToString();
        if(state==null||state=="Planned")return false;
        Record(w,state,r?.Reason??a?.Reason);
        return true;
    }
    void Tick()
    {
        var now=DateTime.UtcNow;
        foreach(var w in running.ToList())
        {
#if BALTIC
            if(!w.submitted && w.field<0 && (now-w.started).TotalSeconds>8 &&
               File.Exists(Path.Combine(dir,"unplayed-lab-copy")) && File.Exists(Path.Combine(dir,"add-border"))){
                int size=api.WorldManager.RegionSize;
                if(rail.Registry.Get(w.key)==null)rail.DecideRegion(w.x/size,w.z/size);
                var existing=rail.Registry.Get(w.key);
                if(existing!=null && !existing.PlayerEdited && existing.State==SiteState.Skipped &&
                   existing.Reason?.Contains("terrain existed")==true)rail.Retry(existing);
            }
#endif
            if(Check(w)){running.Remove(w);continue;}
            if((now-w.started).TotalMinutes>8){Record(w,"Timeout","Pending or stalled");running.Remove(w);continue;}
            if(w.submitted)continue;
            if(retry.Remove(w.id)){
#if CENTRAL
                if(w.field>=0){
                    var field=p.Airports[w.field];
                    var site=air.Registry.Get(w.key);
                    if(site?.State!=Air.SiteState.Skipped || site.Reservation!=null || site.DiscoveredBy?.Count>0 ||
                       site.Reason?.Contains("Gelände schon vorhanden")!=true)continue;
                    var guard=field.LevelRect.Grow(air.Params.GradeMargin+48);
                    if(routing.Graph.Nodes.Keys.Any(n=>guard.Contains(n.X,n.Z)))continue;
                    var box=air.ReservationFor(field);
                    if(!air.Shared.TryClaim(VpAirfields.Logic.SharedReservations.Owner(w.key),box,out var owner))continue;
                    site.State=Air.SiteState.Planned;
                    site.X=field.CenterX;site.Z=field.CenterZ;site.Reservation=box;
                    site.Describe=field.Describe();site.Reason="unplayed extension survey";
                    air.Registry.Update(site);air.Registry.Remember(field,air.Params);
                    w.submitted=air.StartJob(field);
                    Say("Resurvey "+w.id+" submitted="+w.submitted);
                    continue;
                }
#endif
                w.submitted=rail.Retry(rail.Registry.Get(w.key));
                continue;
            }
            if(w.field>=0){
                if(air.Registry.Get(w.key)!=null)w.submitted=air.StartJob(p.Airports[w.field]);
            }else if(rail.Registry.Get(w.key)!=null && !rail.Busy(w.key)) w.submitted=rail.StartJob(w.key,false);
        }
        if(now>=next){
            next=now.AddSeconds(15);
            Report(false);
        }
        long reserve=File.Exists(Path.Combine(dir,"large-batch"))&&File.Exists(Path.Combine(dir,"unplayed-lab-copy"))?18:35;
#if CENTRAL
        if(File.Exists(Path.Combine(dir,"unplayed-lab-copy")))reserve=12;
#endif
        if(File.Exists(Path.Combine(dir,"pause"))||new DriveInfo(Path.GetPathRoot(dir)).AvailableFreeSpace<reserve*1024*1024*1024)return;
        if(running.Count>=concurrency||rail.QueuedJobs>=concurrency+1)return;
        foreach(var w in work)
        {
            if(done.ContainsKey(w.key)||running.Contains(w))continue;
            if(now<demoDeadline && Math.Abs(w.x-2169400)<1600 && Math.Abs(w.z-368030)<1600 &&
               rail.Registry.Get("l177_177_77")?.State!=SiteState.Placed)continue;
            if(w.dep1!=null){
                if(!done.ContainsKey(w.dep1)||!done.ContainsKey(w.dep2))continue;
                if(done[w.dep1]!="Placed"||done[w.dep2]!="Placed"){Record(w,"Blocked","Station unavailable");continue;}
            }
            if(Check(w))continue;
            if(w.field>=0 && running.Any(v=>v.field>=0))continue;
#if CENTRAL
            if(w.localRail!=null && !retry.Contains(w.id) && w.localRail.Any(k=>!done.ContainsKey(k)))continue;
#endif
            if(running.Any(v=>Math.Abs(v.x-w.x)<1300 && Math.Abs(v.z-w.z)<1300))continue;
            running.Add(w);
            w.started=now;
            api.WorldManager.LoadChunkColumn(w.x/32,w.z/32,false);
            return;
        }
        if(done.Count==work.Count && running.Count==0 && rail.QueuedJobs==0 && air.QueuedJobs==0){
            finished=true;
            if(File.Exists(Path.Combine(dir,"rejoin"))){
#if BALTIC
                RegionalProbe.ConnectExits(api,p,rail,routing,Rejoin);
#else
                Rejoin();
#endif
            }
            else {Report(true);Say("Generation finished");}
        }
    }
    void Rejoin()
    {
        // Rebuilding a damaged yard can leave the old line attached to a vanished portal.
        // Restrict the repair to the original adjacent pair recorded by the generator.
        var pending=new Queue<(string key,BlockPos portal,BlockPos node,bool first)>();
        BlockPos Point(int[] xyz)=>new BlockPos(xyz[0],xyz[1],xyz[2],0);
        bool Linked(BlockPos a,BlockPos b)=>routing.Graph.Get(a)?.EdgeTo(b)!=null&&routing.Graph.Get(b)?.EdgeTo(a)!=null;
        foreach(var line in p.Lines){
            var rec=rail.Registry.Get(line.Key);
            if(rec?.State!=SiteState.Placed || rec.PlayerEdited || !(rec.Nodes?.Count>0))continue;
            var a=rail.Registry.Get(line.From.Key);
            var b=rail.Registry.Get(line.To.Key);
            void Add(SiteRecord station,int[] portal,int[] node,bool first){
                if(station?.State!=SiteState.Placed || station.PlayerEdited || portal==null || node==null)return;
                var x=Point(portal); var y=Point(node);
                if(!Linked(x,y))pending.Enqueue((line.Key,x,y,first));
            }
            Add(a,line.NS?a?.PortalS:a?.PortalE,rec.Nodes[0],true);
            Add(b,line.NS?b?.PortalN:b?.PortalW,rec.Nodes[^1],false);
        }
        Say($"Inspecting {pending.Count} disconnected approaches");
        var network=api.ModLoader.GetModSystem<RailNetworkSystem>();
        void Sync(BlockPos x,BlockPos y)
        {
            if(api.World.BlockAccessor.GetBlockEntity(x) is not BEPlatform be ||
               api.World.BlockAccessor.GetBlockEntity(y) is not BEPlatform peer)return;
            // Keep the block entities authoritative. A partial rebuild may have left one
            // side unaware of the existing connection or the graph older than the block.
            if(!be.ConnectedNodes.Contains(y) && peer.ConnectedNodes.Contains(x))
                be.AddLink(y,true,false);
            if(!be.ConnectedNodes.Contains(y))return;
            network.RegisterConnection(x,be.ConnectedNodes.ToList());
            network.UpdateNodeInfo(be);
            network.MarkLengthsDirty(x);
            be.MarkDirty();
        }
        long listener=0;
        int ticks=0,idle=0;
        listener=api.Event.RegisterGameTickListener(_=>{
            if(DateTime.UtcNow>=next){Report(false);next=DateTime.UtcNow.AddSeconds(25);}
            if(pending.Count==0){
                if(rail.QueuedJobs!=0||air.QueuedJobs!=0){idle=0;return;}
                if(++idle<50)return;
                api.Event.UnregisterGameTickListener(listener);
                Report(true);
                Say("Generation finished");
                return;
            }
            var (key,portal,node,first)=pending.Peek();
            if(++ticks==1){
                foreach(var pos in new[]{portal,node})api.WorldManager.LoadChunkColumn(pos.X/32,pos.Z/32,true);
                return;
            }
            if(ticks<50){
                if(ticks<6 || api.World.BlockAccessor.GetBlockEntity(portal)==null ||
                    api.World.BlockAccessor.GetBlockEntity(node)==null)return;
                if(!Linked(portal,node) && ticks%10==6){
                    rail.JoinLineEnd(rail.Registry.Get(key),portal,first);
#if BALTIC
                    // On the disposable copy only, the native repair sometimes refuses
                    // an exact pair of intact, single-ended generator nodes.
                    if(ticks==26 && !Linked(portal,node) && File.Exists(Path.Combine(dir,"unplayed-lab-copy")) &&
                       api.World.BlockAccessor.GetBlockEntity(portal) is BEPlatform a &&
                       api.World.BlockAccessor.GetBlockEntity(node) is BEPlatform b &&
                       a.ConnectedNodes.Count==1 && b.ConnectedNodes.Count==1 && a.Gauge==b.Gauge &&
                       portal.DistanceTo(node)<=16 && !rail.Registry.Get(key).PlayerEdited){
                        // Tondi's short approach enters the side of a curved branch.
                        // Orient the open rail along the bisector of its actual bearings.
                        // Keep the old connection on the same side and retain all native link checks.
                        var rotated=new List<(BERailBlock track,float yaw)>();
                        void Align(BEPlatform be,BlockPos here,BlockPos other){
                            if(be is not BERailBlock track || track.OkayToLink(other,be.Gauge))return;
                            var prior=be.ConnectedNodes.Single();
                            if(prior==null)return;
                            var centre=prior.ToVec3d().Add(.5,.5,.5);
                            int side=track.SideTowards(centre);
                            if(side==0)return;
                            double a=Math.Atan2(prior.X-here.X,prior.Z-here.Z);
                            double b=Math.Atan2(here.X-other.X,here.Z-other.Z);
                            if(Math.Cos(a-b)<.49)return;
                            float yaw=(float)Math.Atan2(side*(Math.Sin(a)+Math.Sin(b)),side*(Math.Cos(a)+Math.Cos(b)));
                            if(BERailBlock.SideTowards(here,yaw,centre)!=side ||
                               BERailBlock.SideTowards(here,yaw,other.ToVec3d().Add(.5,.5,.5))!=-side)return;
                            rotated.Add((track,track.AxisYaw));
                            track.SetAxisYaw(yaw);
                        }
                        if(key=="n1000072_1000072_1000073"){
                            Align(a,portal,node);
                            Align(b,node,portal);
                        }
                        bool linked=Track.Link(api,portal,node);
                        foreach(var pair in rotated){
                            if(!linked)pair.track.SetAxisYaw(pair.yaw);
                            pair.track.MarkDirty();
                        }
                        Say($"Native end pair {key} {portal} to {node} accepted={linked}");
                    }
#endif
                    Sync(portal,node); Sync(node,portal);
                }
                if(!Linked(portal,node))return;
            }
            string Describe(BlockPos x){
                var ba=api.World.BlockAccessor;
                if(ba.GetChunkAtBlockPos(x)==null)return "unloaded";
                var be=ba.GetBlockEntity(x) as BEPlatform;
                return be==null?ba.GetBlock(x).Code.ToString():string.Join("/",be.ConnectedNodes);
            }
            Say($"Rejoin {key} first={first} connected={Linked(portal,node)} ends {Describe(portal)} and {Describe(node)}");
            foreach(var pos in new[]{portal,node}.Select(b=>(x:b.X/32,z:b.Z/32)).Distinct())
                api.WorldManager.UnloadChunkColumn(pos.x,pos.z);
            pending.Dequeue();ticks=0;
        },200);
    }
    void Report(bool final)
    {
        var graph=routing.Graph;
        var report=new{at=DateTime.UtcNow,final,total=work.Count,decided=done.Count,placed=done.Values.Count(s=>s=="Placed"),
            active=running.Select(w=>new{w.id,w.key,w.started,w.submitted}),rail.QueuedJobs,nodes=graph.Nodes.Count,
            railSites=rail.Registry.All().Select(r=>new{r.Key,state=r.State.ToString(),r.Name,r.X,r.Y,r.Z,r.Reason,r.Stats,r.Nodes,r.Lines,r.PortalN,r.PortalS,r.PortalW,r.PortalE}),
            airports=air.Registry.All().Select(a=>new{a.Key,state=a.State.ToString(),a.X,a.Y,a.Z,a.Reason,a.Length})};
#if CENTRAL
        if(!final && work.Count>1000)
            Write("progress",new{report.at,report.final,report.total,report.decided,report.placed,report.active,report.QueuedJobs,report.nodes});
        else
#endif
        Write("progress",report);
        Say($"Decided {done.Count}/{work.Count} placed {report.placed} nodes {report.nodes} running {string.Join(" ",running.Select(w=>w.id))}");
        if(final || nextGraph<=DateTime.UtcNow || File.Exists(Path.Combine(dir,"snapshot"))){
            nextGraph=DateTime.UtcNow.AddMinutes(3);
#if CENTRAL
            if(work.Count>1000)nextGraph=DateTime.UtcNow.AddMinutes(20);
#endif
            int[] Pos(BlockPos b)=>new[]{b.X,b.Y,b.Z};
            var limit=RnrServerConfig.Current.RouteMaxSwitchAngle;
            Write("graph",graph.Nodes.Values.Select(n=>new{pos=Pos(n.Pos),n.Name,n.Gauge,
                edges=n.Out.Select(e=>Pos(e.To)),
                turns=n.Out.Select(e=>graph.WaysOut(n,e.To)
                  .Where(b=>graph.Get(b)?.GaugeMatches(n.Gauge)==true &&
                    graph.TurnAllowed(e.To,n,b,limit) && !n.OneWayForbids(e.To,b))
                  .Select(b=>Pos(b)))}));
            if(!final)File.Delete(Path.Combine(dir,"snapshot"));
        }
    }
}



