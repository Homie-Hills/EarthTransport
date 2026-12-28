#if ORIGIN
using System;
using System.Linq;
using System.Collections.Generic;
using System.Collections.Concurrent;
using HarmonyLib;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using Vintagestory.API.Server;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;

namespace EarthTransport.Latvia;

internal static class Vegetation
{
    // Only observations from the current generation pass can establish origin.
    // Old, edited or unloaded chunks have no authority to clear the veto.
    internal readonly record struct Sample(int X,int Y,int Z,int Id);
    static readonly ConcurrentDictionary<(int,int),Sample[]> columns=new();
#if FALLBACK
    // No cross-job state, even when coroutine steps interleave.
    static readonly System.Runtime.CompilerServices.ConditionalWeakTable<StationJob,object> surveyed=new();
    internal static void AfterSurvey(StationJob job)=>surveyed.GetOrCreateValue(job);
#endif
    static ICoreServerAPI owner;
    internal static void Listen(ICoreServerAPI api){
        owner=api;
        columns.Clear();
        api.Event.ChunkColumnGeneration(r=>{if(owner==api)Capture(api,r);},EnumWorldGenPass.PreDone,"standard");
        api.Event.ChunkColumnUnloaded+=Forget;
        api.Event.DidPlaceBlock+=Place;
        api.Event.DidBreakBlock+=Break;
    }
    internal static void Stop(ICoreServerAPI api){
        api.Event.ChunkColumnUnloaded-=Forget;
        api.Event.DidPlaceBlock-=Place;
        api.Event.DidBreakBlock-=Break;
        if(owner==api){owner=null;columns.Clear();}
    }
    static void Forget(Vec3i c)=>columns.TryRemove((c.X,c.Z),out _);
    static void Place(IServerPlayer p,int id,BlockSelection s,ItemStack stack)=>Break(p,id,s);
    static void Break(IServerPlayer p,int id,BlockSelection s){
        if(s?.Position is BlockPos pos)columns.TryRemove((pos.X>>5,pos.Z>>5),out _);
    }
    static void Capture(ICoreServerAPI api,IChunkColumnGenerateRequest r){
        var plan=LatviaPlan.Current;
        if(plan?.Scale!=10)return;
        int x=r.ChunkX*32,z=r.ChunkZ*32;
        if(!plan.NearStops(new Rect(x-96,z-96,x+128,z+128)).Any(s=>Mountain.Pilot(s.CellX)))return;
        var chunks=r.Chunks;
        var surface=chunks[0].MapChunk.WorldGenTerrainHeightMap;
        if(surface==null)return;
        var items=new List<Sample>();
        for(int c=0;c<1024;c++){
            int ground=surface[c];
            for(int y=Math.Max(ground-1,0);y<=ground+15 && y<chunks.Length*32;y++){
                int id=chunks[y>>5].Data.GetBlockIdUnsafe(((y&31)<<10)+c);
                if(id<=0)continue;
                var block=api.World.Blocks[id];
                if(block?.Code?.Domain!="game" || !block.Code.Path.StartsWith("ferntree-",StringComparison.Ordinal)
                    || !Reservations.IsBuilt(block))continue;
                items.Add(new Sample(x+(c&31),y,z+(c>>5),id));
            }
        }
        if(items.Count>0 && owner==api)columns[(r.ChunkX,r.ChunkZ)]=items.ToArray();
    }
    internal static void Install(Harmony h)=>h.Patch(AccessTools.Method(typeof(Reservations),"ForeignBlocks"),
        postfix:new HarmonyMethod(typeof(Vegetation),nameof(Verify)));
    static void Verify(IBlockAccessor ba,Rect area,int y1,int y2,int stepXZ,ref int __result){
        if(__result<StationJob.ForeignBlockLimit || stepXZ!=1 || columns.IsEmpty)return;
        var job=Mountain.Active;
        var plan=LatviaPlan.Current;
        var s=job?.Spec;
        if(s==null || job.Rebuild || plan?.Scale!=10 || !Mountain.Pilot(s.CellX)
            || !plan.Stops.ContainsKey((s.CellX,s.CellZ)) || s.Kind!=StationKind.Halt &&
               !(s.Kind==StationKind.Station && s.Rank==StationRank.Through))return;
#if FALLBACK
#if MAPPEDSTOPS
        // Real stations have a geographic anchor. Preserve the best ranked
        // footprint there. Intermediate splits can move, so exhaust the
        // ordinary clear-site search first to preserve their native grades.
        if(!plan.SurveyedStops.Contains(s.Key) && !surveyed.TryGetValue(job,out _))return;
#else
        if(!surveyed.TryGetValue(job,out _))return;
#endif
#endif
        int observed=0;
        var pos=new BlockPos(0,0,0,0);
        for(int x=area.X1>>5;x<=(area.X2-1)>>5;x++)
            for(int z=area.Z1>>5;z<=(area.Z2-1)>>5;z++){
                if(!columns.TryGetValue((x,z),out var items))continue;
                foreach(var t in items){
                    if(t.X<area.X1||t.X>=area.X2||t.Z<area.Z1||t.Z>=area.Z2||t.Y<y1||t.Y>y2)continue;
                    pos.Set(t.X,t.Y,t.Z);
                    if(ba.GetBlock(pos)?.Id==t.Id)observed++;
                }
            }
        // Even one unrelated foreign block keeps the full original count.
        if(observed!=__result)return;
        plan.Log($"Fresh vegetation {s.Key} verified {observed} generated fern tree blocks");
        __result=0;
    }
}
#endif
