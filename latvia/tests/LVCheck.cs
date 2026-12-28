using System;
using System.Linq;
using Newtonsoft.Json.Linq;
using Vintagestory.API.MathTools;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using rustandrailroads2;
using VpAirfields.Game;
using rnrworldgen.Game;
using EarthTransport.Latvia;
public class LVCheck:ModSystem
{
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI api)
    {
        var mod=api.ModLoader.GetModSystem<LatviaSystem>();
        var rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
        var air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
        var routing=api.ModLoader.GetModSystem<RailRoutingSystem>();
        void Log(string s)=>api.Logger.Notification("[LVCheck] "+s);
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var p=mod.Plan;
            if(p==null){Log("inactive");return;}
            var structures=api.Assets.Get(new AssetLocation("game:worldgen/structures.json")).ToObject<JObject>();
            var villages=api.Assets.Get(new AssetLocation("game:worldgen/villages.json")).ToObject<JObject>();
            var bad=structures["structures"].Count(t=>((string)t["code"]).Contains("ruin") || (string)t["code"]=="gates" || (string)t["code"]=="trader-repurposed");
            int weathered=p.Stations.Count(t=>t.Decay!=rnrworldgen.Logic.DecayState.Intact)+p.Airports.Count(t=>t.Condition!=0);
            Log($"ruins={bad} villages={villages["chanceMultiplier"]} weathered={weathered} loreContent={api.World.Config.GetAsString("loreContent","true")}");
            int lost=0;
            foreach(var s in p.Stations)if(rail.RawStation(s.Key)?.Key!=s.Key)lost++;
            foreach(var l in p.Lines)if(rail.LinkOf(l.Key)?.Key!=l.Key)lost++;
            foreach(var a in p.Airports)if(VpAirfields.Logic.SiteGrid.SiteAt(0,a.CellX,a.CellZ,air.Params,0,0)?.Key!=a.Key)lost++;
            Log($"Missing key lookups {lost}/{p.Stations.Length+p.Airports.Length+p.Lines.Count}");
            mod.RequestAir("EVLA");
            mod.RequestLine("Tukums II","Tukums I");
            mod.RequestLine("LV · 390","Daugavpils");
            var samples=air.Registry.All().Where(r=>r.State==VpAirfields.Game.SiteState.Placed)
                .SelectMany(r=>new[]{-100,0,100}.Select(offset=>new BlockPos(r.X+(p.Airports.Single(a=>a.Key==r.Key).AxisX?offset:0),r.Y,r.Z+(p.Airports.Single(a=>a.Key==r.Key).AxisX?0:offset),0)))
                .ToList();
            if(samples.Count==6)
            {
                int strips=samples.Count;
                samples.AddRange(routing.Graph.Nodes.Keys);
                foreach(var (x,z) in samples.Select(b=>(b.X/32,b.Z/32)).Distinct())
                    api.WorldManager.LoadChunkColumn(x,z,false);
                long tick=0;
                tick=api.Event.RegisterGameTickListener(_=>{
                    var ba=api.World.BlockAccessor;
                    if(samples.Any(pos=>ba.GetChunkAtBlockPos(pos)==null))return;
                    api.Event.UnregisterGameTickListener(tick);
                    var railCount=samples.Skip(strips).Count(pos=>ba.GetBlock(pos).Code?.Domain=="rustandrailroads2");
                    Log($"rail blocks {railCount}/{samples.Count-strips}, runway samples "+string.Join(",",samples.Take(strips).Select(pos=>ba.GetBlock(pos).Code?.Path)));
                },500);
            }
            int n=0;
            api.Event.RegisterGameTickListener(_=>{
                var g=routing.Graph;
                if(g.Nodes.Count==n && !rail.Registry.All().Any(r=>!r.IsStation && r.State==rnrworldgen.Game.SiteState.Placed))return;
                if(rail.Registry.All().Count(r=>!r.IsStation && r.State==rnrworldgen.Game.SiteState.Placed)==5 && n==-1)return;
                int found=0;
                n=g.Nodes.Count;
                foreach(var l in p.Lines.Where(l=>rail.Registry.Get(l.Key)?.State==rnrworldgen.Game.SiteState.Placed))
                foreach(bool flip in new[]{false,true})
                {
                    string a=flip?l.To.Name:l.From.Name,b=flip?l.From.Name:l.To.Name;
                    var starts=g.FindByName(a);
                    var goals=g.FindByName(b);
                    if(starts.Count==0||goals.Count==0){ Log($"missing stop {a} {b}");continue; }
                    var opts=starts.SelectMany(x=>x.Out.Select(e=>(x.Pos,e.To,(double)e.Length))).ToList();
                    var path=routing.FindRoute(opts,goals.Select(x=>x.Pos).ToList(),starts[0].Gauge,out string error,out int count,null);
                    if(path!=null)found++;
                    Log($"{a} -> {b} nodes={path?.Nodes.Count} length={path?.Length:F1} {error}");
                }
                if(found==10)
                {
                    foreach(var r in rail.Registry.All().Where(r=>r.IsStation && r.State==rnrworldgen.Game.SiteState.Placed))
                        Log($"Station {r.Name} placed {r.X},{r.Z}");
                    Log("PASS all ten directions");n=-1;
                }
            },5500);
        });
    }
}




