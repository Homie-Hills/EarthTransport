using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using Newtonsoft.Json;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using EarthMap;
using rnrworldgen.Game;

namespace EarthTransport.Latvia;

public sealed class DepotSystem:ModSystem
{
#if MAPPED
    const string Id="earthtransport.depots.v2";
    record Candidate(string name,string uid,bool table,int side,string basis);
    static Candidate[] Read(){
        using var reader=new System.IO.StreamReader(typeof(DepotSystem).Assembly.GetManifestResourceStream("facilities.json"));
        return JsonConvert.DeserializeObject<Candidate[]>(reader.ReadToEnd());
    }
    static readonly Candidate[] candidates=Read();
    public static readonly (string name,bool table,int side)[] Sites=candidates.Select(d=>(d.name,d.table,d.side)).ToArray();
    static string Basis(string name)=>candidates.Single(d=>d.name==name).basis+" ";
#else
    const string Id="earthtransport.depots.v1";
    static string Basis(string name)=>"";
    public static readonly (string name,bool table,int side)[] Sites={
        ("Saurieši",true,1),("Skulte",false,1),("Liepāja",true,1),("Alūksne",false,-1)
    };
#endif
    readonly Dictionary<string,string> status=new();
    ICoreServerAPI api;
    RailWorldgenSystem rail;
    LatviaPlan plan;
    long listener;
    Depot active;
    bool enabled;
    public IReadOnlyDictionary<string,string> Status=>status;
    public override double ExecuteOrder()=>1.85;
    public override void StartServerSide(ICoreServerAPI server)
    {
        api=server;
        api.ChatCommands.Create("etdepots").RequiresPrivilege(Privilege.chat).WithDescription("List turning and service tracks")
            .HandleWith(_=>TextCommandResult.Success(enabled?string.Join("\n",Sites.Select(s=>
            s.name+" · "+Basis(s.name)+(s.table?"turntable":"triangle")+" · "+status.GetValueOrDefault(s.name,"waiting for terminal"))):"Depot generation inactive."));
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            plan=api.ModLoader.GetModSystem<LatviaSystem>().Plan;
            if(plan==null)return;
#if MAPPED
            foreach(var c in candidates)
                if(!plan.Data.stations.Any(s=>s.uid==c.uid&&s.name==c.name))
                    throw new InvalidOperationException("Unknown depot candidate "+c.name);
#endif
            rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
            var bytes=api.WorldManager.SaveGame.GetData(Id);
            if(bytes!=null){
                foreach(var pair in JsonConvert.DeserializeObject<Dictionary<string,string>>(Encoding.UTF8.GetString(bytes)))
                    if(Sites.Any(site=>site.name==pair.Key))status.Add(pair.Key,pair.Value);
                Enable();
            }else if(api.ModLoader.GetModSystem<EarthMapSystem>().CreatedThisStart)Enable();
#if ADAPTIVE
            // Compressed junctions have no reserved service exit.
            if(plan.Scale>10)
                foreach(var s in plan.Stations)
                    if(Sites.Any(c=>c.name==s.Name) && plan.Lines.Count(e=>e.From==s||e.To==s)!=1)
                        status[s.Name]="shared junction, no dedicated depot exit";
#endif
        });
    }
    void Save()=>api.WorldManager.SaveGame.StoreData(Id,Encoding.UTF8.GetBytes(JsonConvert.SerializeObject(status)));
    public void Enable(){
        if(enabled||plan==null)return;
        enabled=true;Save();
        listener=api.Event.RegisterGameTickListener(Tick,500);
    }
    public void PersistStatus()=>Save();
    void Record(string name,string value){
        status[name]=value;Save();
        api.Logger.Notification("[ETDepot] "+name+" "+value);
    }
    void Tick(float dt){
        if(active==null){
            if(rail.QueuedJobs>0)return;
            foreach(var (name,table,side) in Sites){
                if(status.ContainsKey(name))continue;
                var spec=plan.Stations.Single(t=>t.Name==name);
                var s=rail.Registry.Get(spec.Key);
                if(s?.State!=SiteState.Placed||rail.Busy(spec.Key))continue;
                active=new Depot(plan,rail,name,table,side);
                active.Load(api);return;
            }
            return;
        }
        var a=active;
        if(++a.Ticks<6)return;
        if(a.Ticks<250&&(!a.Ready(api)||rail.QueuedJobs>0))return;
        try{
            string why=a.Ticks>=250?"busy or unloaded":a.Survey(api,plan);
            if(why!=null){Record(a.Name,"skipped: "+why);return;}
            a.Place(api,rail);
            Record(a.Name,"ready");
            if(a.Signals!=null)api.Logger.Notification("[ETDepot] "+a.Signals);
        }catch(Exception e){Record(a.Name,"failed: "+e.Message);api.Logger.Warning("[ETDepot] "+e);}
        finally{a.MarkSaved(api);active=null;}
    }
    public override void Dispose(){
        if(listener!=0)api.Event.UnregisterGameTickListener(listener);
        base.Dispose();
    }
}
