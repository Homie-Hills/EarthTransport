// Lab-only surface scan. Runs on a private 1:10 server, with no chunk placement.
using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using EarthTransport.Latvia;
using EarthMap;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Newtonsoft.Json;

public sealed class CutSurvey : ModSystem {
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI api){
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var dir=api.GetOrCreateDataPath("DemandTest");
            if(!File.Exists(Path.Combine(dir,"requests.txt")))return;
            var plan=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            var earth=api.ModLoader.GetModSystem<EarthMapSystem>().Model;
            var dem=api.ModLoader.GetModSystem<EarthElevationSystem>();
            var ids=File.ReadAllLines(Path.Combine(dir,"requests.txt")).Select(int.Parse).ToArray();
            if(plan.Scale!=10 || ids.Length!=649 || ids.Distinct().Count()!=ids.Length)throw new InvalidDataException();
            var segments=ids.Select(id=>{
                var line=plan.Lines[id];
                var (x1,z1,x2,z2)=line.Ends();
                return new {id,line.Key,line.NS,x1,z1,x2,z2,A=line.From.Name,B=line.To.Name};
            }).ToArray();
            var sea=api.World.SeaLevel;
            Task.Run(()=>{
                int done=0;
                try{
                    using(var output=new StreamWriter(Path.Combine(dir,"heights.ndjson")){AutoFlush=true}){
                        foreach(var line in segments){
                            int x1=line.x1,z1=line.z1,x2=line.x2,z2=line.z2;
                            int margin=line.NS?128:0;
                            int x=Math.Min(x1,x2)-margin,z=Math.Min(z1,z2)-128+margin;
                            int w=Math.Abs(x1-x2)+1+2*margin,d=Math.Abs(z1-z2)+257-2*margin;
                            int step=Math.Max(6,(int)Math.Ceiling(Math.Sqrt((double)w*d/12000)));
                            int nx=(w-1+step-1)/step+1,nz=(d-1+step-1)/step+1;
                            bool ready=true;
                            foreach(int u in new[]{x,x+w-1})foreach(int v in new[]{z,z+d-1}){
                                if(!dem.ChunkReady(u>>5,v>>5))dem.PrepareChunk(u>>5,v>>5);
                                ready&=dem.ChunkReady(u>>5,v>>5);
                            }
                            var raw=new byte[nx*nz*4];int k=0;
                            for(int j=0;j<nz;j++)for(int i=0;i<nx;i++){
                                var c=earth.GetSurfaceColumn(x+Math.Min(i*step,w-1),z+Math.Min(j*step,d-1));
                                int bed=c.Top,wet=Math.Max(c.WaterTop,bed);
                                if(c.Gutter||bed<1||wet>=1024)throw new InvalidDataException($"Invalid {line.id} {bed} {wet}");
                                raw[k++]=(byte)bed;raw[k++]=(byte)(bed>>8);
                                raw[k++]=(byte)wet;raw[k++]=(byte)(wet>>8);
                            }
                            output.WriteLine(JsonConvert.SerializeObject(new{line,sea,ready,x,z,w,d,step,nx,nz,raw}));
                            done++;
                        }
                    }
                    File.WriteAllText(Path.Combine(dir,"result.json"),JsonConvert.SerializeObject(new{replies=new[]{$"Scanned {done} surfaces"}}));
                }catch(Exception e){
                    File.WriteAllText(Path.Combine(dir,"result.json"),JsonConvert.SerializeObject(new{replies=new[]{$"Failed after {done}: {e}"}}));
                }
            });
        });
    }
}
