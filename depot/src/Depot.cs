using System;
using System.Collections.Generic;
using System.Linq;
using Vintagestory.API.Server;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using rustandrailroads2;
using rnrworldgen.Logic;
using rnrworldgen.Game;

namespace EarthTransport.Latvia;

// Local coordinates run away from the unused end of a surveyed terminal.
// All distances are game blocks. No existing link, station centre or public name changes.
public sealed class Depot
{
    public readonly string Name;
    public readonly bool Table;
    public readonly SiteRecord Station;
    public readonly StationSpec Spec;
    public readonly int Rot,Side;
    public readonly List<BlockPos> Nodes=new();
    public readonly List<NodeType> Kinds=new();
    public readonly List<(int,int)> Links=new();
    readonly Dictionary<BlockPos,int> apron=new();
    public readonly HashSet<(int x,int z)> Columns=new();
    readonly int dx,dz;
#if CENTRAL
    readonly bool throughDepot;
#endif
    public BlockPos P(int u,int v=0)=>new(Station.X+u*dx-v*dz*Side,Station.Y,Station.Z+u*dz+v*dx*Side,0);
    public BlockPos Water=>P(52);
    public BlockPos Coal=>P(68);
    public BlockPos Centre=>P(100);
    public BlockPos Crank=>P(83,5);
    public BlockPos Entry=>P(85);
    public BlockPos Junction=>P(116,32);
    public BlockPos Anchor=>P(36);
    public string Signals;
    public int Ticks;
    public readonly List<BlockPos> Buffers=new();
    public Depot(LatviaPlan plan,RailWorldgenSystem rail,string name,bool table,int side)
    {
        Name=name;Table=table;Side=side;
        int i=Array.FindIndex(plan.Stations,t=>t.Name==name);
        Spec=plan.Stations[i];
        Station=rail.Registry.Get(Spec.Key);
        var incident=plan.Data.links.Where(k=>k.a==i||k.b==i).ToArray();
#if CENTRAL
        throughDepot=plan.Data.stations[i].uid=="PL/n3298971170";
        var e=throughDepot?incident.Single(k=>k.ns==1):
#else
        var e=
#endif
            incident.Length==1?incident[0]:incident.Single(k=>k.ns==0);
        int sign=e.a==i?-1:1;
        dx=e.ns==0?sign:0;dz=e.ns==1?sign:0;
        Rot=dx>0?0:dz>0?1:dx<0?2:3;
        Disc(P(35),3);
        int path=Add(Anchor);
        foreach(int u in new[]{44,52,60,68,76})
            path=Add(P(u),path,u==52?NodeType.WaterTower:u==68?NodeType.CoalStage:NodeType.Free);
        if(Table){
            Add(Entry,path);
            Disc(Centre,16);
            Disc(Crank,2);
            // Four distinct axes mean four ordinary crank operations equal 180 degrees.
            foreach(var (x,z) in new[]{(11,11),(0,15),(-11,11)}){
                int a=Add(P(100+x,z));
                int b=Add(P(100+x+(x==0?0:Math.Sign(x)*7),z+(x==0?9:7)),a);
                Add(P(100+x+(x==0?0:Math.Sign(x)*14),z+(x==0?18:14)),b,NodeType.BufferStop);
            }
        }else{
            int west=Add(P(84),path);path=west;
            for(int u=92;u<=148;u+=8)path=Add(P(u),path);
            int east=path;
            path=Add(P(156),east);
            path=Add(P(164),path);
            Add(P(172),path,NodeType.BufferStop);
            int arm=Add(P(95,3),west);
            arm=Add(P(104,9),arm);
            arm=Add(P(112,19),arm);
            int tip=Add(Junction,arm);
            arm=Add(P(137,3),east);
            arm=Add(P(128,9),arm);
            arm=Add(P(120,19),arm);
            Join(arm,tip);
            path=Add(P(116,40),tip);
            path=Add(P(116,48),path);
            Add(P(116,56),path,NodeType.BufferStop);
            foreach(var at in new[]{P(84),P(148),Junction})Disc(at,6);
        }
        foreach(var p in apron.Keys)Columns.Add((p.X/32,p.Z/32));
        foreach(var (x,z) in Columns.ToArray())
            for(int a=-1;a<=1;a++)for(int b=-1;b<=1;b++)Columns.Add((x+a,z+b));
    }
    int Add(BlockPos pos,int from=-1,NodeType kind=NodeType.Free)
    {
        int id=Nodes.Count;Nodes.Add(pos);Kinds.Add(kind);
        if(kind==NodeType.BufferStop)Buffers.Add(pos);
        Disc(pos,kind==NodeType.CoalStage||kind==NodeType.WaterTower?6:3);
        if(from>=0)Join(from,id);
        return id;
    }
    void Join(int a,int b)
    {
        Links.Add((a,b));var p=Nodes[a];var q=Nodes[b];
        for(int i=1;i<=16;i++)Disc(new BlockPos(p.X+(q.X-p.X)*i/16,p.Y,p.Z+(q.Z-p.Z)*i/16,0),3);
    }
    void Disc(BlockPos p,int radius)
    {
        for(int x=-radius;x<=radius;x++)for(int z=-radius;z<=radius;z++)
            if(x*x+z*z<=radius*radius){
                var q=p.AddCopy(x,0,z);
                if(!apron.TryGetValue(q,out var n)||n<radius)apron[q]=radius;
            }
    }
    public void Load(ICoreServerAPI api,bool keep=false)
    {
        foreach(var c in Columns)api.WorldManager.LoadChunkColumn(c.x,c.z,keep);
    }
    public void MarkSaved(ICoreServerAPI api)
    {
        // Forced unload can discard pending edits. Leave unloading to the server.
        foreach(var c in Columns)
            for(int y=(Station.Y-6)/32;y<=(Station.Y+11)/32;y++)
                api.World.BlockAccessor.GetChunkAtBlockPos(new BlockPos(c.x*32,y*32,c.z*32,0))?.MarkModified();
    }
    public bool Ready(ICoreServerAPI api)=>Columns.All(c=>api.World.BlockAccessor.GetChunkAtBlockPos(
        new BlockPos(c.x*32,Station.Y,c.z*32,0))!=null);
    public static bool Natural(Block b)
    {
        if(b==null)return false;
        if(b.Id==0)return true;
        if(b.Code==null||b.Code.Domain!="game")return false;
        var code=b.Code.Path;
        return b.BlockMaterial==EnumBlockMaterial.Plant || b.BlockMaterial==EnumBlockMaterial.Leaves ||
            code.StartsWith("soil-")||code.StartsWith("rock-")||code.StartsWith("sand-")||
            code.StartsWith("gravel-")||code.StartsWith("snow")||code.StartsWith("log-grown-")||
            code.StartsWith("looseflints")||code.StartsWith("loosestones")||code.StartsWith("forestfloor")||
            code.StartsWith("rawclay-")||code.StartsWith("looseores-")||code.StartsWith("log-resin-")||
            code.StartsWith("ore-")||code.StartsWith("fern-")||code.StartsWith("loosestick")||
            code.StartsWith("fruitingbush-wild-")||code.StartsWith("sapling-")||code.StartsWith("wildcraft")||
            code.StartsWith("looseflint")||code.StartsWith("loosegem")||code.StartsWith("loose-rock")||
            code.StartsWith("bush-")||code.StartsWith("leaves")||code.StartsWith("smallplant-")||
            code.StartsWith("tallgrass")||code.StartsWith("flower-")||code.StartsWith("mushroom");
    }
    public string Survey(ICoreServerAPI api,LatviaPlan plan)
    {
        if(Station.PlayerEdited||Station.State!=SiteState.Placed)return "inactive or edited station";
        var ba=api.World.BlockAccessor;
        var p=Anchor;
        bool trimmed=Station.Trimmed?.Any(t=>t[0]==p.X&&t[1]==p.Y&&t[2]==p.Z)==true;
#if CENTRAL
        if(throughDepot){
            // The western arm branches off the retained service throat. Never
            // grade or clear that turnout, its stand or the adjacent curve.
            if(ba.GetBlockEntity(p) is not BEPlatform throat || throat.Gauge!="standard" ||
               !throat.ConnectedNodes.Contains(P(28)) || !throat.ConnectedNodes.Contains(P(46,3)) ||
               throat.ConnectedNodes.Count!=2)return "unexpected south turnout";
            foreach(var q in apron.Keys.Where(q=>q.Z-Station.Z<=40 ||
                (q.Z-Station.Z<=50 && q.X<Station.X-1)).ToArray())apron.Remove(q);
            trimmed=true;
        }
#endif
        if(!trimmed||ba.GetBlockEntity(P(28)) is not BEPlatform)return "no spare trimmed exit";
        var blocked=new HashSet<string>();
        foreach(var (q,radius) in apron){
            if(api.World.Claims.Get(q)?.Length>0)return "land claim at "+q;
            if(plan.Airports.Any(a=>Math.Abs(a.CenterX-q.X)<(a.AxisX?a.PlannedLength/2+48:48)
                &&Math.Abs(a.CenterZ-q.Z)<(!a.AxisX?a.PlannedLength/2+48:48)))return "runway clearance";
            int rise=ba.GetTerrainMapheightAt(q)+1-q.Y;
            if(rise>4||rise< -5)return "terrain difference "+rise+" at "+q;
            for(int h=Math.Min(Table&&radius==16?-2:-1,rise);h<=(radius>=6?10:6);h++){
                var pos=q.AddCopy(0,h,0);
                if(ba.GetBlock(pos,BlockLayersAccess.Fluid)?.Id>0)return "water at "+pos;
                var block=ba.GetBlock(pos);
                if(!Natural(block))blocked.Add(block?.Code?.Path??"unknown");
            }
        }
        return blocked.Count==0?null:"occupied by "+string.Join(", ",blocked.Take(16));
    }
    public void Place(ICoreServerAPI api,RailWorldgenSystem rail)
    {
        var ba=api.World.BlockAccessor;
        int gravel=api.World.GetBlock(new AssetLocation("game:gravel-granite")).Id;
        int rock=api.World.GetBlock(new AssetLocation("game:rock-granite")).Id;
        var table=api.World.GetBlock(new AssetLocation("rustandrailroads2:turntable-standard")) as BlockTurntable;
        var crank=api.World.GetBlock(new AssetLocation("rustandrailroads2:turntablecrank"));
        if(Table&&(table==null||crank==null))throw new InvalidOperationException("Missing turntable assets");
        var backup=new Dictionary<BlockPos,int>();
        var laid=new List<BlockPos>();
        void Set(BlockPos p,int id){
            int before=ba.GetBlock(p).Id;
            if(before==id)return;
            backup.TryAdd(p,before);ba.SetBlock(id,p);
        }
        try{
            foreach(var (q,radius) in apron){
                int rise=ba.GetTerrainMapheightAt(q)+1-q.Y;
                for(int k=radius>=6?10:6;k>=0;k--)Set(q.AddCopy(0,k,0),0);
                for(int k=rise;k< -1;k++)Set(q.AddCopy(0,k,0),rock);
                Set(q.DownCopy(),gravel);
            }
            for(int i=1;i<Nodes.Count;i++){
                var adj=Track.LinksOf(i,Links,Nodes);
                var node=Track.Place(api,rail.Blocks,Nodes[i],Kinds[i],1,"standard",Rot,null,adj);
                if(node==null)throw new InvalidOperationException("Cannot place node "+i);
                laid.Add(Nodes[i]);
                if(node is BERailBufferStop stop){
                    var b=Nodes[i];var a=adj.Single();
                    double yaw=Math.Atan2(b.X-a.X,b.Z-a.Z);
                    stop.PlaceByCode((float)(yaw<0?yaw+Math.PI:yaw),yaw<0?-1:1);
                }
            }
            foreach(var (i,j) in Links.Where(e=>e.Item1!=0))
                if(!Track.Link(api,Nodes[i],Nodes[j]))throw new InvalidOperationException("Cannot link "+i+" to "+j);
            if(Table){
                if(!table.DoPlaceBlock(api.World,null,new BlockSelection{Position=Centre,Face=BlockFacing.UP,HitPosition=new Vec3d(.5,.5,.5)},new ItemStack(table)))
                    throw new InvalidOperationException("Table placement failed");
                ba.SetBlock(crank.Id,Crank);
                var bridge=ba.GetBlockEntity(Centre) as BETurntable;
                if(bridge==null||bridge.OccupiedHalfSlots().Count!=4)throw new InvalidOperationException("Incomplete table");
                if(dz!=0){
                    // New native bridges default to east/west. Match the approach
                    // before the first train arrives, preserving the terrain backup.
                    var tree=new Vintagestory.API.Datastructures.TreeAttribute();
                    bridge.ToTreeAttributes(tree);
                    tree.SetDouble("angle",90);
                    bridge.FromTreeAttributes(tree,api.World);
                    bridge.MarkDirty(true);
                }
                bridge.ApplyLinks();
                if(!TrackUtil.GetNode(api,Entry).ConnectedNodes.Any(c=>c.Equals(Centre)||c.Equals(bridge.EndPos)))
                    throw new InvalidOperationException("Table approach unavailable");
            }else Signals=StationSignals.Place(api,Nodes.Skip(1).ToList(),Array.Empty<int[]>(),"standard",DecayState.Intact,Spec.Hash,8);
            StationFill.Apply(api,new[]{Water,Coal},Spec.Hash,DecayState.Intact,.25);
            // Open the terminal only once every independent part has linked.
            if(
#if CENTRAL
                !throughDepot &&
#endif
                !StationJob.Untrim(rail,Station,Anchor)||!Track.Link(api,Anchor,Nodes[1]))
                throw new InvalidOperationException("Terminal refused connection");
        }catch{
            foreach(var p in laid.AsEnumerable().Reverse())Track.Remove(api,p,true);
            if(Table){
                foreach(var p in new[]{Crank,Centre,Centre.AddCopy(1,0,0)})ba.SetBlock(0,p);
            }
            foreach(var (p,id) in backup)ba.SetBlock(id,p);
            throw;
        }
    }
}
