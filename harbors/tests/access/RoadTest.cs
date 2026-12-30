// Simulates a third-party road planner on a disposable VS-Lab server.
// Exercises the preview assembly without any HARBORLAB instrumentation.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using EarthTransport.Latvia;
using Newtonsoft.Json;
using Vintagestory.API.Common;
using Vintagestory.API.Server;

public sealed class RoadTest:ModSystem
{
    public override double ExecuteOrder()=>2.1;
    public override void StartServerSide(ICoreServerAPI api){
        if(string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("VSLAB_HOME")))return;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var mod=api.ModLoader.GetModSystem<LatviaSystem>();
            if(mod?.Plan?.Scale!=10 || mod.Harbors.Count!=0 || api.World.AllOnlinePlayers.Length>0)return;
            string root=api.GetOrCreateDataPath("HarborProbe");
            string Run(string cmd){
                string response=null;
                var args=new TextCommandCallingArgs{Caller=new Caller{Type=EnumCallerType.Console,
                    CallerPrivileges=new[]{Privilege.controlserver,Privilege.chat}},LanguageCode="en"};
                api.ChatCommands.ExecuteUnparsed(cmd,args,r=>response=r.StatusMessage);
                api.Logger.Notification("[RoadTest] {0} | {1}",cmd,response);
                return response;
            }
            var rejected=new Dictionary<string,(int x,int z)>();
            var lookups=new Dictionary<string,(string result,string duplicate)>();
            int veto=0;
            mod.AcceptHarbor+=d=>{
                // Reserve one cell at the first proposal's shore end per berth.
                // Every subsequent candidate must respect every earlier road,
                // including those that would be hidden under a working apron.
                rejected.TryAdd(d.id,(d.X(1-d.length),d.Z(1-d.length)));
                foreach(var b in d.Footprints())
                foreach(var r in rejected.Values){
                    if(b.x0<=r.x&&r.x<b.x1&&b.z0<=r.z&&r.z<b.z1){
                        veto++;
                        return false;
                    }
                }
                return true;
            };
            mod.HarborPlaced+=d=>{
                // Retain the vessel test area only after ordinary construction.
                for(int cx=(d.x>>5)-2;cx<=(d.x>>5)+2;cx++)
                for(int cz=(d.z>>5)-2;cz<=(d.z>>5)+2;cz++)
                    api.WorldManager.LoadChunkColumn(cx,cz,true);
                string result=Run("/etharbor "+d.id);
                string duplicate=Run("/etbuild harbor "+d.id);
                lookups.Add(d.id,(result,duplicate));
                var file=Path.Combine(root,"ports.json");
                File.WriteAllText(file+".tmp",JsonConvert.SerializeObject(mod.Harbors));
                File.Move(file+".tmp",file,true);
                File.WriteAllText(Path.Combine(root,"roads.json"),JsonConvert.SerializeObject(
                    new{veto,ports=mod.Harbors.Count,rejected,result,duplicate,lookups}));
            };
            Run("/etharbor");
            foreach(string id in new[]{"Rīga","Liepāja","Ventspils"})Run("/etbuild harbor "+id);
        });
    }
}
