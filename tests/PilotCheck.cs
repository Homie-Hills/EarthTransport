using System;
using System.Linq;
using System.Collections.Generic;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Vintagestory.API.MathTools;
using rustandrailroads2;
using VpAirfields.Game;
using rnrworldgen.Game;

public sealed class PilotCheck:ModSystem
{
    public override void StartServerSide(ICoreServerAPI api)
    {
        var air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
        var rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
        var routing=api.ModLoader.GetModSystem<RailRoutingSystem>();
        long listener=0;
        int stage=0;
        var samples=new List<BlockPos>();
        void Report(string msg)=>api.Logger.Notification("[PilotCheck] "+msg);
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            listener=api.Event.RegisterGameTickListener(_=>{
                var sites=rail.Registry.All();
                var fields=air.Registry.All();
                if(sites.Count!=3 || fields.Count!=1 || sites.Any(r=>r.State!=rnrworldgen.Game.SiteState.Placed)
                    || fields[0].State!=VpAirfields.Game.SiteState.Placed) return;
                var field=fields[0];
                var g=routing.Graph;
                if(stage++==0)
                {
                    var named=g.Nodes.Values.Where(n=>n.HasName).ToList();
                    Report($"graph={g.Nodes.Count} vertices, {g.EdgeCount} edges; named: "+string.Join(", ",named.Select(n=>$"{n.Name} @ {n.Pos}")));
                    foreach(int offset in new[]{-150,0,150})
                        samples.Add(new BlockPos(field.X,field.Y,field.Z+offset,0));
                    samples.AddRange(g.Nodes.Keys);
                    foreach(var col in samples.Select(p=>(p.X/32,p.Z/32)).Distinct())
                        api.WorldManager.LoadChunkColumn(col.Item1,col.Item2,false);
                    return;
                }
                var ba=api.World.BlockAccessor;
                if(samples.Any(p=>ba.GetChunkAtBlockPos(p)==null) && stage<20) return;
                api.Event.UnregisterGameTickListener(listener);
                string Block(BlockPos p)=>ba.GetBlock(p).Code?.ToString() ?? "";
                var strip=samples.Take(3).Select(Block).ToArray();
                int verified=samples.Skip(3).Count(p=>Block(p).StartsWith("rustandrailroads2:"));
                Report($"runway={string.Join(",",strip)} rail blocks={verified}/{samples.Count-3}");
                bool valid=strip.All(x=>x.StartsWith("game:polishedrock") || x=="game:plaster-plain") && verified==samples.Count-3;
                var stations=sites.Where(s=>s.IsStation).OrderBy(s=>s.X).ToArray();
                foreach(var from in stations)
                {
                    var to=stations.Single(s=>s.Key!=from.Key);
                    var starts=g.FindByName(from.Name);
                    var goals=g.FindByName(to.Name);
                    if(starts.Count==0||goals.Count==0) {Report($"Missing named stops {from.Name}={starts.Count}, {to.Name}={goals.Count}");valid=false;continue;}
                    var options=starts.SelectMany(n=>n.Out.Select(e=>(n.Pos,e.To,(double)e.Length))).ToList();
                    var route=routing.FindRoute(options,goals.Select(n=>n.Pos).ToList(),starts[0].Gauge,out string error,out int count,null);
                    Report($"{from.Name} -> {to.Name}: {route?.Nodes.Count} nodes, length={route?.Length:F1}, error={error}");
                    valid &= route!=null && route.Nodes.Count>20;
                }
                Report(valid?"PASS":"FAIL");
            },1000);
        });
    }
}
