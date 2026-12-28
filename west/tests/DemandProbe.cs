// Installed only in a private fresh VS-Lab world. Exercise the actual command parser.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using EarthTransport.Latvia;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Newtonsoft.Json;
using rnrworldgen.Game;
using rustandrailroads2;

public class DemandProbe:ModSystem
{
    public override double ExecuteOrder()=>2;
    public override void StartServerSide(ICoreServerAPI api){
        int checkedNodes=0,missing=0;
        api.Event.ServerRunPhase(EnumServerRunPhase.WorldReady,()=>{
            string file=Path.Combine(api.GetOrCreateDataPath("DemandTest"),"positions.json");
            if(!File.Exists(file))return;
            var positions=JsonConvert.DeserializeObject<int[][]>(File.ReadAllText(file));
            foreach(var col in positions.GroupBy(p=>(x:p[0]/32,z:p[2]/32))){
                var chunks=api.WorldManager.BlockingLoadChunkColumn(col.Key.x,col.Key.z);
                try{
                    foreach(var p in col){
                        var chunk=chunks?.ElementAtOrDefault(p[1]/32);
                        int index=((p[1]%32)*32+p[2]%32)*32+p[0]%32;
                        if(chunk==null || api.World.GetBlock(chunk.UnpackAndReadBlock(index,BlockLayersAccess.Solid))?.Code?.Domain!="rustandrailroads2")missing++;
                        checkedNodes++;
                    }
                }finally{if(chunks!=null)foreach(var c in chunks)c?.Dispose();}
            }
            api.Logger.Notification($"[DemandProbe] Checked {checkedNodes} saved nodes, missing {missing}");
        });
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var root=api.GetOrCreateDataPath("DemandTest");
            if(!File.Exists(Path.Combine(root,"requests.txt")))return;
            var mod=api.ModLoader.GetModSystem<LatviaSystem>();
            var rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
            var graph=api.ModLoader.GetModSystem<RailRoutingSystem>().Graph;
            var requests=File.ReadAllLines(Path.Combine(root,"requests.txt"));
            var replies=new List<string>();
            string Cmd(string text){
                string response=null;
                var args=new TextCommandCallingArgs{Caller=new Caller{Type=EnumCallerType.Console,
                    CallerPrivileges=new[]{Privilege.controlserver,Privilege.chat}},LanguageCode="en"};
                api.ChatCommands.ExecuteUnparsed(text,args,r=>response=r.StatusMessage);
                return response??"no reply";
            }
            void Run(string text){
                var message=text+" | "+Cmd(text);
                replies.Add(message);
                api.Logger.Notification("[DemandProbe] "+message);
            }
            int seconds=0,settled=0;
            long id=0;
            id=api.Event.RegisterGameTickListener(_=>{
                if(++seconds<5)return;
                if(seconds==5){
                    Run("/earthtransport");
                    Run("/etbuild status");
                    Run("/etbuild Invalid missing station xyz");
                    foreach(var target in requests)Run("/etbuild "+target);
                    Run("/etbuild "+requests[0]);
                    Run("/etbuild status");
                }
                if(Cmd("/etbuild status").StartsWith("0 pending")||seconds>540)settled++;
                else settled=0;
                if(settled<12)return;
                api.Event.UnregisterGameTickListener(id);
                Run("/earthtransport");Run("/etbuild status");
                foreach(var target in requests){
                    var parts=target.Split('>');
                    Run("/etfind "+parts[0].Trim());
                    if(parts.Length<2)continue;
                    Run("/etroute "+target);
                    Run("/etroute "+parts[1].Trim()+" > "+parts[0].Trim());
                }
                var plan=mod.Plan;
                var lines=plan.Lines.Where(l=>rail.Registry.Get(l.Key)?.State==SiteState.Placed)
                    .Select(l=>new{from=l.From.Name,to=l.To.Name,trace=plan.Tracks[l.Key].Select(p=>new[]{p.Item1,p.Item2}),
                        nodes=rail.Registry.Get(l.Key).Nodes}).ToList();
                var result=new{mod.Plan.Data.revision,seconds,replies,lines,nodeCount=graph.Nodes.Count,checkedNodes,missing};
                if(checkedNodes==0)File.WriteAllText(Path.Combine(root,"positions.json"),
                    JsonConvert.SerializeObject(graph.Nodes.Keys.Select(p=>new[]{p.X,p.Y,p.Z})));
                var path=Path.Combine(root,"result.json");
                File.WriteAllText(path+".tmp",JsonConvert.SerializeObject(result));
                File.Move(path+".tmp",path,true);
            },1000);
        });
    }
}
