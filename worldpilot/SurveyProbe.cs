// Isolated VS Lab probe. Never linked into the patch.
using System;
using System.IO;
using System.Linq;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Vintagestory.API.MathTools;
using EarthTransport.Latvia;
public class SurveyProbe:ModSystem{
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI api){
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var root=api.GetOrCreateDataPath("DemandTest");
            if(!File.Exists(Path.Combine(root,"requests.txt")))return;
            var p=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            // Always centre this measurement on the original 07C/25C midpoint.
            // A successful proposal may move the actual runway to 07R/25L.
            if(p.Scale!=10 || !p.Data.airports.Any(t=>t.code=="VHHH"))throw new InvalidOperationException("Use the Hong Kong 1:10 fixture");
            int x0=3168887/32-9,z0=753548/32-6;
            const int nx=19,nz=14;
            var b=api.World.BlockAccessor;
            var wm=api.WorldManager;
            var pos=new BlockPos(0);
            var map=new short[32*nx*32*nz];
            var loaded=new bool[nx*nz];
            int calls=0;
            long id=0;
            id=api.Event.RegisterGameTickListener(_=>{
                calls++;
                for(int i=0;i<nx*nz;i++){
                    if(loaded[i])continue;
                    int x=x0+i%nx,z=z0+i/nx;
                    if(calls==1){wm.LoadChunkColumn(x,z,true);continue;}
                    var chunk=wm.GetMapChunk(x,z);
                    if(chunk==null || chunk.WorldGenTerrainHeightMap==null || b.GetChunkAtBlockPos(pos.Set(32*x,110,32*z))==null)continue;
                    bool complete=true;
                    for(int j=0;j<1024;j++){
                        int y=chunk.WorldGenTerrainHeightMap[j];
                        pos.Set(32*x+j%32,y+1,32*z+j/32);
                        if(y<3||b.GetChunkAtBlockPos(pos)==null){complete=false;break;}
                        int offset=(pos.Z-32*z0)*nx*32+(pos.X-32*x0);
                        map[offset]=(short)(b.GetBlock(pos,BlockLayersAccess.Fluid).IsLiquid()?-y:y);
                    }
                    loaded[i]=complete;
                }
                int n=loaded.Count(t=>t);
                if(calls%10==0)api.Logger.Notification("[SurveyProbe] measured "+n+" columns");
                if(n<loaded.Length&&calls<220)return;
                api.Event.UnregisterGameTickListener(id);
                using(var w=new BinaryWriter(File.Create(Path.Combine(root,"VHHH.bin")))){
                    w.Write(x0*32);w.Write(z0*32);w.Write(nx*32);w.Write(nz*32);
                    foreach(var y in map)w.Write(y);
                }
                File.WriteAllText(Path.Combine(root,"result.json"),"{\"replies\":[\"Surveyed "+n+" columns\"]}");
            },1000);
        });
    }
}
