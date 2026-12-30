// Read physical blocks from the saved world before any post-restart construction.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using EarthTransport.Latvia;
using Newtonsoft.Json;
using Vintagestory.API.Common;
using Vintagestory.API.Server;

public sealed class SavedDeck : ModSystem
{
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI api)
    {
        if(string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("VSLAB_HOME")))return;
        api.Event.ServerRunPhase(EnumServerRunPhase.WorldReady,()=>{
            var saved=api.WorldManager.SaveGame.GetData("earthtransport.harbors.lv.v1");
            if(saved==null || saved.Length==0)return;
            var list=JsonConvert.DeserializeObject<Dock[]>(System.Text.Encoding.UTF8.GetString(saved));
            var results=new List<object>();
            foreach(var d in list){
                var checks=new List<(int x,int y,int z,string expected)>();
                string axis=d.dx==0?"ns":"we";
                for(int u=1-d.length;u<=0;u++)
                for(int v=-2;v<=2;v++){
                    bool rim=Math.Abs(v)==2;
                    bool pile=rim && u%6==0;
                    bool marker=(u==-12 && v==-1) || ((u==-14 || u==-15) && v==2);
                    string code=pile?"log-placed-oak-ud":"planks-"+(marker?"birch-":rim?"pine-":"oak-")+axis;
                    checks.Add((d.X(u,v),d.y,d.Z(u,v),code));
                    if(pile && v<0)checks.Add((d.X(u,v),d.y+1,d.Z(u,v),code));
                    if(v>=-1)for(int h=1;h<=2;h++)checks.Add((d.X(u,v),d.y+h,d.Z(u,v),"air"));
                }
                int deckChecks=checks.Count;
                if(d.Yard is Quay yard){
                    foreach(var (u,v,model) in yard.Buildings(d))
                    foreach(var cell in model.Blocks){
                        // The engine joins each retaining post to the log pile, and
                        // the top of the hoist cable to the brace one cell inland.
                        string inland=d.dx==1?"w":d.dx==-1?"e":d.dz==1?"n":"s";
                        string expected=cell.path switch {
                            "woodenfence-oak-empty-free" => $"woodenfence-oak-{inland}-free",
                            "ironfence-base-empty" when cell.h==8 => $"ironfence-base-{inland}",
                            _ => cell.path
                        };
                        checks.Add((yard.X(d,u+cell.u,v+cell.v),d.y+cell.h,yard.Z(d,u+cell.u,v+cell.v),expected));
                    }
                }
                int mismatched=0;
                foreach(var group in checks.GroupBy(p=>(x:p.x>>5,z:p.z>>5))){
                    var chunks=api.WorldManager.BlockingLoadChunkColumn(group.Key.x,group.Key.z);
                    try{
                        foreach(var p in group){
                            int index=(((p.y&31)*32)+(p.z&31))*32+(p.x&31);
                            var c=chunks?.ElementAtOrDefault(p.y>>5);
                            if(c==null || api.World.GetBlock(c.UnpackAndReadBlock(index,BlockLayersAccess.Solid))?.Code?.Path!=p.expected){
                                if(mismatched++<8)api.Logger.Warning($"[SavedDeck] {d.id} mismatch at {p.x},{p.y},{p.z} expected {p.expected}");
                            }
                        }
                    }finally{if(chunks!=null)foreach(var c in chunks)c?.Dispose();}
                }
                results.Add(new{d.id,d.x,d.y,d.z,d.length,facilityChecks=checks.Count-deckChecks,deckBlocks=d.length*5,checks=checks.Count,mismatched});
                api.Logger.Notification($"[SavedDeck] {d.id}: {checks.Count} checks, {mismatched} mismatches");
            }
            File.WriteAllText(Path.Combine(api.GetOrCreateDataPath("HarborProbe"),"saved.json"),JsonConvert.SerializeObject(results));
        });
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var directory=api.GetOrCreateDataPath("HarborProbe");
            if(!File.Exists(Path.Combine(directory,"saved.json")))return;
            api.Event.RegisterCallback(_=>{
                var docks=api.ModLoader.GetModSystem<LatviaSystem>().Harbors;
                var replies=new Dictionary<string,string>();
                foreach(var d in docks){
                    var args=new TextCommandCallingArgs{
                        Caller=new Caller{Type=EnumCallerType.Console,CallerPrivileges=new[]{Privilege.controlserver,Privilege.chat}},
                        LanguageCode="en"};
                    api.ChatCommands.ExecuteUnparsed("/etharbor "+d.id,args,r=>replies[d.id]=r.StatusMessage);
                }
                File.WriteAllText(Path.Combine(directory,"restored.json"),JsonConvert.SerializeObject(new{docks,replies}));
            },3000);
        });
    }
}
