// Laboratory-only extensions of two existing exits in an unplayed copy.
// Fresh worlds get the equivalent arms through the station layout hook.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using EarthTransport.Latvia;
using Vintagestory.API.Server;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using rustandrailroads2;
using Newtonsoft.Json;

internal static class Approach
{
    public static void Before(ICoreServerAPI api, LatviaPlan plan, RailWorldgenSystem rail, string dir, Action start)
    {
        if (!File.Exists(Path.Combine(dir,"origin.json")) ||
            !File.Exists(Path.Combine(dir,"unplayed-lab-copy")) ||
            !File.Exists(Path.Combine(dir,"add-border"))) { start(); return; }
        var queue=new Queue<(StationSpec spec,SiteRecord rec,int side)>();
        foreach(int sid in new[]{3000027,3000049}){
            var spec=plan.Stations.Single(t=>t.CellX==sid);
            var rec=rail.Registry.Get(spec.Key);
            if(rec==null || rec.State!=SiteState.Placed || rec.PlayerEdited)
                throw new InvalidOperationException("Incorrect copy at "+spec.Key);
            if(sid==3000027 && rec.PortalS==null && rec.PortalE!=null &&
                rec.PortalE.SequenceEqual(new[]{rec.X,rec.Y,rec.Z+36}))
                rec.PortalS=rec.PortalE.ToArray();
            foreach(int side in new[]{1,-1}){
                if(!plan.Exits.ContainsKey((spec.Key,side==1?"EastLink":"WestLink")))continue;
                if(sid==3000049 && side<0)continue;
                int endpoint=rec.X+40*side;
                var pos=side==1?rec.PortalE:rec.PortalW;
                if(pos!=null && pos[0]==endpoint)continue;
                queue.Enqueue((spec,rec,side));
            }
        }
        if(queue.Count==0){start();return;}
        long timer=0;
        int age=0;
        timer=api.Event.RegisterGameTickListener(dt=>{
            try {
                if(queue.Count==0){api.Event.UnregisterGameTickListener(timer);start();return;}
                var (s,rec,side)=queue.Peek();
                var path=new List<BlockPos>();
                if(s.CellX==3000049){
                    foreach(var x in new[]{24,32,40})path.Add(new BlockPos(rec.X+x,rec.Y,rec.Z,0));
                }else{
                    foreach(var (x,z) in new[]{(0,36),(3,46),(10,54),(20,57),(30,57),(40,57)})
                        path.Add(new BlockPos(rec.X+x*side,rec.Y,rec.Z-z*side,0));
                }
                if(++age==1){
                    foreach(var col in Road(path).Concat(path).Select(p=>(x:p.X/32,z:p.Z/32)).Distinct())
                        api.WorldManager.LoadChunkColumn(col.x,col.z,false);
                    return;
                }
                if(age<16)return;
                var ba=api.World.BlockAccessor;
                if(Road(path).Concat(path).Any(p=>ba.GetChunkAtBlockPos(p)==null)||ba.GetBlockEntity(path[0]) is not BEPlatform){
                    if(age>400)throw new InvalidDataException("Cannot load the original branch at "+path[0]);
                    return;
                }
                Install(api,rail,path,s);
                var end=path.Last();
                var point=new[]{end.X,end.Y,end.Z};
                if(side==1)rec.PortalE=point;else rec.PortalW=point;
                api.Logger.Notification("[LVFull] Linked new arm at "+s.Name+" to "+end);
                queue.Dequeue();age=0;
            }catch(Exception e){
                api.Event.UnregisterGameTickListener(timer);
                api.Logger.Error("[LVFull] Approach failed "+e);
                File.WriteAllText(Path.Combine(dir,"progress.json"),JsonConvert.SerializeObject(new{final=true,error=e.ToString()}));
            }
        },200);
    }

    static IEnumerable<BlockPos> Road(List<BlockPos> path){
        for(int i=1;i<path.Count;i++){
            var a=path[i-1];var b=path[i];
            for(int j=i==1?8:0;j<=10;j++){
                int x=a.X+(int)Math.Round((b.X-a.X)*j/10.0);
                int z=a.Z+(int)Math.Round((b.Z-a.Z)*j/10.0);
                for(int dx=-1;dx<=1;dx++)for(int dz=-1;dz<=1;dz++)yield return new BlockPos(x+dx,a.Y,z+dz,0);
            }
        }
    }
    static void Install(ICoreServerAPI api,RailWorldgenSystem rail,List<BlockPos> path, StationSpec s){
        var ba=api.World.BlockAccessor;
        var preexisting=new HashSet<BlockPos>();
        foreach(var p in path){
            if(api.World.Claims.Get(p)?.Length>0)throw new InvalidDataException("Claim at "+p);
            if(ba.GetBlockEntity(p) is BEPlatform node){
                if(node.Gauge!="standard" || (p!=path[0] && node.ConnectedNodes.Any(q=>!path.Contains(q))))
                    throw new InvalidDataException("Unrelated track at "+p);
                preexisting.Add(p);continue;
            }
            var block=ba.GetBlock(p);
            if(!Depot.Natural(block) ||
                ba.GetBlock(p,BlockLayersAccess.Fluid).Id!=0 || ba.GetBlockEntity(p)!=null)
                throw new InvalidDataException("Obstructed at "+p+" by "+block.Code);
        }
        var added=new List<BlockPos>();
        var backup=new Dictionary<BlockPos,int>();
        var bed=new Dictionary<BlockPos,int>();
        int gravel=api.World.GetBlock(new AssetLocation("game:gravel-granite")).Id;
        int rock=api.World.GetBlock(new AssetLocation("game:rock-granite")).Id;
        foreach(var q in Road(path).Distinct()){
            if(preexisting.Contains(q))continue;
            int rise=ba.GetTerrainMapheightAt(q)+1-q.Y;
            if(rise>5||rise< -6||api.World.Claims.Get(q)?.Length>0)throw new InvalidDataException("Unsafe grade at "+q);
            for(int k=Math.Min(-1,rise);k<=5;k++){
                var pos=q.AddCopy(0,k,0);
                var b=ba.GetBlock(pos);
                // Leave existing RnR sculpted ballast underneath the throat intact.
                if(k<0 && b.Code?.ToString()=="game:chiseledblock")continue;
                if(!Depot.Natural(b)||ba.GetBlockEntity(pos)!=null||ba.GetBlock(pos,BlockLayersAccess.Fluid).Id>0)
                    throw new InvalidDataException("Roadbed obstruction at "+pos+" by "+b.Code);
                int fill=k< -1?rock:k<0?gravel:0;
                if(b.Id!=fill){backup[pos]=b.Id;bed[pos]=fill;}
            }
        }
        try{
            foreach(var pair in bed)ba.SetBlock(pair.Value,pair.Key);
            for(int i=1;i<path.Count;i++){
                if(preexisting.Contains(path[i]))continue;
                var nodes=Track.ChainLinks(path,i);
                if(Track.Place(api,rail.Blocks,path[i],NodeType.Free,1,"standard",0,null,nodes)==null)
                    throw new InvalidDataException("Cannot extend "+s.Key+" at "+path[i]);
                added.Add(path[i]);
            }
            for(int i=path.Count-1;i>=1;i--){
                var a=path[i];var b=path[i-1];
                if(!((BEPlatform)ba.GetBlockEntity(a)).ConnectedNodes.Contains(b) && !Track.Link(api,a,b))
                    throw new InvalidDataException("Native link refused at "+a+" to "+b);
            }
            StationSignals.Place(api,path,Array.Empty<int[]>(),"standard",DecayState.Intact,s.Hash,8);
            foreach(var x in path){
                ba.GetBlockEntity(x).MarkDirty(true);
                ba.GetChunkAtBlockPos(x).MarkModified();
            }
        }catch{
            foreach(var pos in Enumerable.Reverse(added))Track.Remove(api,pos,true);
            foreach(var pair in backup)ba.SetBlock(pair.Value,pair.Key);
            throw;
        }
    }
}
