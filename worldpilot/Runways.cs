// VS-Lab only. Inspect saved runway pavement before any trains are spawned.
using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using EarthTransport.Latvia;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using VpAirfields.Game;
using Newtonsoft.Json;

public class Runways:ModSystem {
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI api){
        api.Event.ServerRunPhase(EnumServerRunPhase.WorldReady,()=>{
            var folder=api.GetOrCreateDataPath("DriveTest");
            if(!File.Exists(Path.Combine(folder,"terrain.sha256")))return;
            var air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
            var p=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            var results=new List<object>();
            for(int idx=0;idx<p.Airports.Length;idx++){
                var field=p.Airports[idx];
                var record=air.Registry.Get(field.Key);
                if(record?.State!=SiteState.Placed)continue;
                int y=record.Y, length=record.RunwayU1-record.RunwayU0;
                int n=0,missing=0,obstacles=0;
                var codes=new Dictionary<string,int>();
                var points=from u in Enumerable.Range(record.RunwayU0,length)
                           from v in Enumerable.Range(-field.Width/2,field.Width)
                           select (x:field.Frame.WX(u,v),z:field.Frame.WZ(u,v));
                foreach(var col in points.GroupBy(pt=>(x:pt.x/32,z:pt.z/32))){
                    var chunks=api.WorldManager.BlockingLoadChunkColumn(col.Key.x,col.Key.z);
                    try{
                        foreach(var pt in col){
                            string At(int h,int layer){
                                var chunk=chunks?.ElementAtOrDefault(h/32);
                                if(chunk==null)return "absent";
                                int index=((h%32)*32+pt.z%32)*32+pt.x%32;
                                int id=chunk.UnpackAndReadBlock(index,layer);
                                return id==0?"air":api.World.GetBlock(id)?.Code?.Path??"unknown";
                            }
                            var code=At(y,BlockLayersAccess.Solid);
                            codes[code]=codes.GetValueOrDefault(code)+1;
                            if(!code.StartsWith("polishedrockold-") && code!="plaster-plain" && code!="rock-chalk")missing++;
                            if(At(y+1,BlockLayersAccess.Solid)!="air"||At(y+1,BlockLayersAccess.Fluid)!="air")obstacles++;
                            n++;
                        }
                    }finally{if(chunks!=null)foreach(var c in chunks)c?.Dispose();}
                }
                results.Add(new {airport=p.Data.airports[idx].code,y,length,width=field.Width,n,missing,obstacles,codes});
            }
            File.WriteAllText(Path.Combine(folder,"runways.json"),JsonConvert.SerializeObject(results));
        });
    }
}
