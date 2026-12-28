#if REJOIN
using System;
using System.Collections.Generic;
using System.Linq;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using rustandrailroads2;
using Vintagestory.API.MathTools;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem
{
    readonly Dictionary<string,LinkSpec> pilotLines=new();
    readonly Dictionary<string,int> rechecks=new();
    RailRoutingSystem routing;
    long rejoinListener;
    int rejoinTicks;

    void StartRejoin(){
#if SURVEY
        FieldCapture.Folder=api.GetOrCreateDataPath("FitFields");
#endif
        routing=api.ModLoader.GetModSystem<RailRoutingSystem>();
        foreach(var line in Plan.Lines)
            if(line.From.CellX is >=8000000 and <9000000 && line.To.CellX is >=8000000 and <9000000)
                pilotLines.Add(line.Key,line);
        // Recover persisted gaps before demand commands arrive. Subsequent
        // checks include lines finished by automatic terrain discovery.
        ScanLines();
        rejoinListener=api.Event.RegisterGameTickListener(_=>{
            if(++rejoinTicks<=16 || rejoinTicks%16==0)ScanLines();
            else if(rechecks.Count>0)RepairLines();
        },250);
    }

    bool Reciprocal(BlockPos a,BlockPos b){
        var graph=routing?.Graph;
        return a!=null && b!=null && graph!=null &&
            graph.Nodes.TryGetValue(a,out var first) && first.Out.Any(e=>b.Equals(e.To)) &&
            graph.Nodes.TryGetValue(b,out var last) && last.Out.Any(e=>a.Equals(e.To));
    }

    bool Broken(string key){
        if(!pilotLines.TryGetValue(key,out var line))return false;
        var r=rail.Registry.Get(key);
        if(r?.State!=SiteState.Placed)return false;
        var a=rail.Registry.Get(line.From.Key);
        var b=rail.Registry.Get(line.To.Key);
        if(a?.State!=SiteState.Placed||b?.State!=SiteState.Placed||r.Nodes==null)return true;
        var pa=Track.Pos(line.FromPortal(a));
        var pb=Track.Pos(line.ToPortal(b));
        if(r.Nodes.Count==0)return !Reciprocal(pa,pb);
        return !Reciprocal(pa,Track.Pos(r.Nodes[0]))||!Reciprocal(Track.Pos(r.Nodes[^1]),pb);
    }

    static bool Protected(SiteRecord r)=>r.PlayerEdited||r.PlayerCells?.Count>0;

    bool Loaded(BlockPos p,bool request){
        if(p==null)return false;
        // IsFullyLoadedChunk also requires neighboring columns (NotAtEdge).
        // The generator loads isolated columns. Match its damage verifier.
        if(api.World.BlockAccessor.GetChunk(p.X>>5,p.Y>>5,p.Z>>5)!=null &&
           (api.World is not Vintagestory.Server.ServerMain server ||
            server.IsChunkColumnFullyLoaded(p.X>>5,p.Z>>5)))return true;
        if(request)api.WorldManager.LoadChunkColumn(p.X>>5,p.Z>>5,false);
        return false;
    }

    // A registry entry can survive a lost station column. Have the native
    // station verifier restore it before constructing a line out of thin air.
    bool PortalsReady(string key){
        if(!pilotLines.TryGetValue(key,out var line))return true;
        bool ready=true;
        foreach(bool from in new[]{true,false}){
            var yard=rail.Registry.Get(from?line.From.Key:line.To.Key);
            if(yard?.State!=SiteState.Placed||rail.Busy(yard.Key)){ready=false;continue;}
            var portal=Track.Pos(from?line.FromPortal(yard):line.ToPortal(yard));
            if(!Loaded(portal,ticks<=3||ticks%5==0)){
                if(ticks==10)Log($"Waiting for station column {key} at {portal}");
                ready=false;continue;
            }
            if(!Track.Gone(api,portal))continue;
            if(ticks==10)Log($"Waiting for station exit {key} at {portal}");
            ready=false;
            if(Protected(yard)||yard.Trimmed!=null)continue;
            var damage=rail.StationDamage(yard,out int count);
            if(count>0&&damage!=null)rail.RebuildStation(yard,damage);
        }
        return ready;
    }

    void ScanLines(){
        foreach(var pair in pilotLines){
            if(Broken(pair.Key))rechecks.TryAdd(pair.Key,0);
            else rechecks.Remove(pair.Key);
        }
        RepairLines();
    }

    void RepairLines(){
        foreach(string key in rechecks.Keys.ToArray()){
            if(!Broken(key)){
                rechecks.Remove(key);
                continue;
            }
            var line=pilotLines[key];
            var a=rail.Registry.Get(line.From.Key);
            var b=rail.Registry.Get(line.To.Key);
            var r=rail.Registry.Get(key);
            if(a?.State!=SiteState.Placed||b?.State!=SiteState.Placed||r?.Nodes==null||r.Nodes.Count==0||
               Protected(r)||Protected(a)||Protected(b)||rail.Busy(key)||rail.Busy(a.Key)||rail.Busy(b.Key))continue;
            int attempt=rechecks[key]++;
            if(attempt>=480)continue;
            bool request=attempt%16==0;
            bool loaded=Loaded(Track.Pos(line.FromPortal(a)),request);
            loaded&=Loaded(Track.Pos(line.ToPortal(b)),request);
            loaded&=Loaded(Track.Pos(r.Nodes[0]),request);
            loaded&=Loaded(Track.Pos(r.Nodes[^1]),request);
            if(!loaded)continue;
            // Native LineDamage handles trimmed stubs, station recovery and
            // guarded JoinLineEnd. Never force a graph edge or overwrite nodes.
            var damage=rail.LineDamage(r,out int count,true,false);
            if(count>0&&!Broken(key)){
                Log($"Verified reciprocal pilot portals {key}");
                rechecks.Remove(key);
            }else if(attempt==0||attempt==479)Log($"Pilot portal pending {key} {damage}");
        }
    }
}
#endif
