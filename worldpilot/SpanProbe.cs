#if FITPROBE
using System;
using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json;
using rustandrailroads2;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using Vintagestory.API.Server;

// Private drive probe. Read the physics spline after reciprocal links have
// loaded, before spawning a vehicle. No extra chunk requests or block writes.
internal sealed class SpanProbe
{
    readonly Dictionary<(string,string),object> records=new();
    const int MaxPoints=65536;
    int samples;

    static int[] Cell(BlockPos p)=>new[]{p.X,p.Y,p.Z};

    internal void Record(ICoreServerAPI api,string folder,BlockPos[] path,string from,string to){
        if(records.ContainsKey((from,to)))return;
        var points=new List<object[]>();
        var blocks=api.World.BlockAccessor;
        var cell=new BlockPos(0,0,0,0);
        int segments=path.Length-1;
        double length=0;
        for(int i=1;i<=segments;i++){
            var a=path[i-1];
            var b=path[i];
            double distance=TrackUtil.SegmentLength(api,a,b);
            if(!double.IsFinite(distance)||distance<=0||distance>MaxPoints-samples-points.Count-(i==1?1:0))
                throw new InvalidDataException($"Invalid or excessive spline length at {from} segment {i}");
            int count=(int)Math.Ceiling(distance);
            length+=distance;
            // Progress is normalized arc length on the native physics path.
            // Adjacent segments share a single sample at the connecting node.
            for(int j=i==1?0:1;j<=count;j++){
                if(!TrackUtil.Sample(api,a,b,(double)j/count,distance,out var p,out _,out _)||
                    p==null||!double.IsFinite(p.X)||!double.IsFinite(p.Y)||!double.IsFinite(p.Z))
                    throw new InvalidDataException($"Missing spline sample at {from} segment {i}");
                int x=(int)Math.Floor(p.X),y=(int)Math.Floor(p.Y),z=(int)Math.Floor(p.Z);
                cell.Set(x,y,z);
                if(y<18||y+10>=api.WorldManager.MapSizeY||blocks.GetChunk(x>>5,y>>5,z>>5)==null)
                    throw new InvalidDataException($"No loaded terrain for {from} segment {i} at {cell}");
                // Match the locomotive trial's block layers and vertical windows.
                int covered=0,openBelow=1,water=0;
                for(int h=5;h<=10;h++){
                    cell.Y=y+h;
                    if(blocks.GetBlock(cell,BlockLayersAccess.Solid).SideSolid[BlockFacing.DOWN.Index]){
                        covered=1;break;
                    }
                }
                for(int h=1;h<=18;h++){
                    cell.Y=y-h;
                    if((h==2||h==3)&&blocks.GetBlock(cell,BlockLayersAccess.Solid).Id!=0)openBelow=0;
                    if(blocks.GetBlock(cell,BlockLayersAccess.Fluid).LiquidCode=="water")water=1;
                    if(h>=3&&water==1)break;
                }
                points.Add(new object[]{p.X,p.Y,p.Z,covered,openBelow,water});
            }
        }
        samples+=points.Count;
        records.Add((from,to),new{from,to,segments,length,start=Cell(path[0]),end=Cell(path[^1]),points});
        string file=Path.Combine(folder,"spans.json");
        File.WriteAllText(file+".tmp",JsonConvert.SerializeObject(records.Values));
        File.Move(file+".tmp",file,true);
    }
}
#endif
