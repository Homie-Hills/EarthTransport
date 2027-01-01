using System;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using EarthMap;
using EarthMap.Core;
using HarmonyLib;
using rnrworldgen.Game;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using VpAirfields.Game;
using RailState=rnrworldgen.Game.SiteState;
using AirState=VpAirfields.Game.SiteState;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem:ModSystem
{
    const string Id="earthtransport.regional.v1";
    EarthGeometry geometry;
    ICoreServerAPI api;
    EarthMapSystem earth;
    AirfieldsModSystem air;
    RailWorldgenSystem rail;
    Harmony harmony;
    public LatviaPlan Plan {get;private set;}
    public Travel Router {get;private set;}
    public override double ExecuteOrder()=>1.5;
    void Log(string text)=>api.Logger.Notification("[EarthTransport] "+text);
    public override void StartServerSide(ICoreServerAPI server)
    {
        api=server;
#if HARBORS
        api.ChatCommands.Create("etharbor").WithDescription("Browse world harbors, or look up a port by name")
            .RequiresPrivilege(Privilege.chat).WithArgs(api.ChatCommands.Parsers.OptionalAll("port"))
            .HandleWith(args=>TextCommandResult.Success(HarborInfo((string)args[0])));
#endif
#if ORIGIN
        Vegetation.Listen(server);
#endif
        earth=api.ModLoader.GetModSystem<EarthMapSystem>();
        air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
        rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
        earth.ParamsReady+=Ready;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,Start);
#if WEST
        api.ChatCommands.Create("etbuild").WithDescription("Generate a station, airport code or route FROM > TO")
            .RequiresPrivilege(Privilege.controlserver).WithArgs(api.ChatCommands.Parsers.All("target"))
            .HandleWith(args=>TextCommandResult.Success(Demand((string)args[0])));
#endif
        api.ChatCommands.Create("earthtransport").WithDescription("Regional transport status").RequiresPrivilege(Privilege.chat)
            .HandleWith(_=>TextCommandResult.Success(Status()));
        api.ChatCommands.Create("etfind").WithDescription("Look up a station, airfield or airport code").RequiresPrivilege(Privilege.chat)
            .WithArgs(api.ChatCommands.Parsers.All("name")).HandleWith(args=>TextCommandResult.Success(Find((string)args[0])));
        api.ChatCommands.Create("etroute").WithDescription("Find a live route from a hub or use FROM > TO").RequiresPrivilege(Privilege.chat)
            .WithArgs(api.ChatCommands.Parsers.All("stations")).HandleWith(args=>TextCommandResult.Success(Router?.Find((string)args[0])??"Regional routing inactive."));
    }
    void Ready(EarthParams p)
    {
        if(Plan!=null||!p.Enabled)return;
        var save=api.WorldManager.SaveGame;
        bool enrolled=save.GetData(Id) is {Length:>0};
        bool selected=api.World.Config.GetBool("earthTransportLatvia");
        Log($"Earth ready. new={earth.CreatedThisStart}, selected={selected}, enrolled={enrolled}");
        if(!enrolled&&(!selected||!earth.CreatedThisStart)){
            if(save.GetData("earthtransport.latvia.v2") is {Length:>0})
                throw new InvalidOperationException("Load this legacy world with its original Earth Transport version.");
            return;
        }
        var geo=p.BuildGeometry();
        geometry=geo;
#if ADAPTIVE
        if(ScaleLayout.Denominator(geo)==0){Log("Unsupported world size. Select an Earth size between 1:5 and 1:100.");return;}
#else
        if(geo.BlocksPerDegreeZ<10500||geo.BlocksPerDegreeZ>11500){Log("This network requires 1:10.");return;}
#endif
        var plan=new LatviaPlan(geo,api.World.Seed,air.Params?.SafeCellSize??2560,Log
#if ADAPTIVE
            ,air.Params?.GradeMargin
#endif
        );
        if(string.IsNullOrEmpty(plan.Data.revision) || (enrolled &&
            Encoding.UTF8.GetString(save.GetData(Id))!=plan.Data.revision))
            throw new InvalidOperationException("This save uses another transport layout. Restore its matching mod.");
        harmony=new Harmony(Id);
        try { LatviaPlan.Install(harmony); }
        catch { harmony.UnpatchAll(Id);throw; }
        Plan=LatviaPlan.Current=plan;
        Router=new Travel(plan.Data,api.ModLoader.GetModSystem<rustandrailroads2.RailRoutingSystem>());
        if(!enrolled)save.StoreData(Id,Encoding.UTF8.GetBytes(plan.Data.revision));
        Log($"Regional plan {Plan.Data.revision.Substring(0,12)} ready: {Plan.Stations.Length} sites, {Plan.Lines.Count} sections, {Plan.Airports.Length} airfields.");
    }
    string Status()
    {
#if ADAPTIVE
        if(Plan==null)return "Inactive. Select Earth Transport in a fresh Earth world at 1:5 through 1:100.";
#else
        if(Plan==null)return "Inactive. Select Earth Transport in a fresh Earth 1:10 world.";
#endif
        var r=rail.Registry.All();var a=air.Registry.All();
        int builtLinks=r.Count(t=>!t.IsStation&&t.State==RailState.Placed
#if REJOIN
            &&!Broken(t.Key)
#endif
        );
        int real=Plan.Data.stations.Count(x=>x.kind!="loop"&&x.kind!="border");
        return
#if ADAPTIVE
            $"Earth 1:{Plan.Scale} · {Plan.DeferredAirports.Count} airfields deferred. "+
#endif
            $"{string.Join(" + ",Plan.Data.countries)} · {real} stations and stops, {Plan.Stations.Length-real} intermediate and border sites, {Plan.Lines.Count} links, {Plan.Airports.Length} airfields. Built {r.Count(t=>t.IsStation&&t.State==RailState.Placed)} rail sites, {builtLinks} links, {a.Count(t=>t.State==AirState.Placed)} airfields. Try /etfind NAME or /etroute FROM > TO.";
    }
    static string Fold(string text)=>new string(text.ToLowerInvariant().Normalize(NormalizationForm.FormD).Where(char.IsLetterOrDigit).ToArray());
    string Find(string query)
    {
        if(Plan==null)return Status();
        var q=Fold(query??"");
        if(q=="rix")q="evra";
        if(q=="")return "Try /etfind Vagonu parks or /etfind EVRA";
        var hits=Plan.Data.stations.Concat(Plan.Data.airports).Select((s,i)=>(s,i))
            .Where(t=>Fold(t.s.name+" "+t.s.code+" "+string.Join(" ",t.s.aliases??Array.Empty<string>())).Contains(q)).OrderByDescending(t=>Fold(t.s.name)==q||Fold(t.s.code??"")==q)
#if ADAPTIVE
            .ThenByDescending(t=>t.s.shared?.Any(name=>Fold(name)==q)==true)
#endif
            .Take(8).Select(t=>{
                int i=t.i-Plan.Stations.Length;
                string key=i<0?Plan.Stations[t.i].Key:Plan.Airports[i].Key;
                var yard=i<0?rail.Registry.Get(key):null;
                var strip=i>=0?air.Registry.Get(key):null;
                string state=yard?.State.ToString()??strip?.State.ToString();
#if ADAPTIVE
                if(i>=0&&Plan.DeferredAirports.Contains(key))state="deferred, no safe runway space";
#endif
                double lat=t.s.build[1],lon=t.s.build[0];
                if(yard?.State==RailState.Placed||strip?.State==AirState.Placed){
                    var ll=geometry.ToGeo(yard?.X??strip.X,yard?.Z??strip.Z);
                    lat=ll.Lat;lon=ll.Lon;
                }
                string label=t.s.name;
#if ADAPTIVE
                var shared=t.s.shared?.FirstOrDefault(name=>Fold(name)==q);
                if(shared!=null)label=shared+" shares "+label;
#endif
                return FormattableString.Invariant($"{label} {t.s.code} ({t.s.country}, {t.s.kind}, {state??"unexplored"}) /earth tp {lat:F6} {lon:F6}");
            }).ToArray();
        return hits.Length==0?"No match.":string.Join("\n",hits);
    }

    // The manifest identifies a small starting area. The generators own discovery.
    readonly Queue<(string key,int x,int z,int field)> queue=new();
    long listener;
    int ticks;
    bool submitted;
    public void RequestAir(string code)
    {
        int i=Array.FindIndex(Plan.Data.airports,t=>t.code==code);
        var f=Plan.Airports[i];
#if ADAPTIVE
        if(Plan.DeferredAirports.Contains(f.Key))return;
#endif
        if(air.Registry.Get(f.Key)?.State!=AirState.Placed)queue.Enqueue((f.Key,f.CenterX,f.CenterZ,i));
    }
    public void RequestLine(string from,string to)
    {
        var l=Plan.Lines.Single(x=>x.From.Name==from&&x.To.Name==to);
        foreach(var s in new[]{l.From,l.To})
            if(rail.Registry.Get(s.Key)?.State!=RailState.Placed)queue.Enqueue((s.Key,s.X,s.Z,-1));
        if(rail.Registry.Get(l.Key)?.State!=RailState.Placed
#if REJOIN
           ||Broken(l.Key)
#endif
           )
            queue.Enqueue((l.Key,(l.From.X+l.To.X)/2,(l.From.Z+l.To.Z)/2,-1));
    }
    void Start()
    {
        if(Plan==null || !rail.Active)return;
#if HARBORS
        StartHarbors();
#endif
#if REJOIN
        StartRejoin();
#endif
        if(!air.Config.Enabled)return;
#if WEST
        PrepareDemand();
#else
        var prime=Plan.Data.prime;
        if(prime?.Length>0){
            RequestAir(Plan.Data.airports.Single(s=>s.uid==prime[0]).code);
            var names=Plan.Data.stations.ToDictionary(s=>s.uid,s=>s.name);
            for(int k=1;k+1<prime.Length;k+=2)RequestLine(names[prime[k]],names[prime[k+1]]);
        }
#endif
        Log("Start queue "+queue.Count+". "+Status());
        listener=api.Event.RegisterGameTickListener(Tick,1000);
    }
    void Tick(float dt)
    {
        if(queue.Count==0)return;
        var (key,x,z,i)=queue.Peek();
#if WEST
        if(ticks==0 && !ReadyForWork(key,i))return;
#endif
        if(++ticks==1)
        {
            api.WorldManager.LoadChunkColumn(x/32,z/32,false);
            Log($"Checking {key} at {x},{z}");return;
        }
        string result=null;
        if(i>=0)
        {
            var rec=air.Registry.Get(key);
            if(rec!=null && rec.State!=AirState.Planned)result=rec.State.ToString();
            else if(rec!=null&&!submitted)submitted=air.StartJob(Plan.Airports[i]);
        }
        else
        {
            var rec=rail.Registry.Get(key);
#if REJOIN
            if(rec?.State==RailState.Placed&&Broken(key)){
                rechecks.TryAdd(key,0);
                if(ticks>=120)result="disconnected portal";
            }
            else if(rec?.State==RailState.Planned&&!submitted&&!PortalsReady(key)){
                if(ticks>=120)result="station portal unavailable";
            }
            else
#endif
            if(rec!=null && rec.State!=RailState.Planned)result=rec.State.ToString();
            else if(rec!=null&&!submitted&&!rail.Busy(key))submitted=rail.StartJob(key,false);
        }
        if(result==null&&ticks<360)return;
        Log(key+" "+(result??"timed out"));
#if WEST
        FinishWork(result??"timed out");
#endif
        ticks=0;submitted=false;queue.Dequeue();
        if(queue.Count==0)Log("Queue complete. "+Status());
    }
    public override void Dispose()
    {
#if HARBORS
        if(harborListener!=0)api.Event.UnregisterGameTickListener(harborListener);
#endif
#if REJOIN
        if(rejoinListener!=0)api.Event.UnregisterGameTickListener(rejoinListener);
#endif
        if(listener!=0)api.Event.UnregisterGameTickListener(listener);
        if(earth!=null)earth.ParamsReady-=Ready;
#if ORIGIN
        if(api!=null)Vegetation.Stop(api);
#endif
        if(Plan!=null)LatviaPlan.Current=null;
        harmony?.UnpatchAll(Id);base.Dispose();
    }
}

