using System;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using EarthMap;
using HarmonyLib;
using rnrworldgen.Game;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using VpAirfields.Game;
using RailState=rnrworldgen.Game.SiteState;
using AirState=VpAirfields.Game.SiteState;

namespace EarthTransport.Latvia;

public sealed class LatviaSystem:ModSystem
{
    const string Id="earthtransport.latvia.v2";
    ICoreServerAPI api;
    EarthMapSystem earth;
    AirfieldsModSystem air;
    RailWorldgenSystem rail;
    Harmony harmony;
    public LatviaPlan Plan {get;private set;}
    public override double ExecuteOrder()=>1.5;
    void Log(string text)=>api.Logger.Notification("[EarthTransport] "+text);
    public override void StartServerSide(ICoreServerAPI server)
    {
        api=server;
        earth=api.ModLoader.GetModSystem<EarthMapSystem>();
        air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
        rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
        earth.ParamsReady+=Ready;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,Start);
        api.ChatCommands.Create("earthtransport").WithDescription("Latvia network status").RequiresPrivilege(Privilege.chat)
            .HandleWith(_=>TextCommandResult.Success(Status()));
        api.ChatCommands.Create("etfind").WithDescription("Look up a Latvian station, airfield or airport code").RequiresPrivilege(Privilege.chat)
            .WithArgs(api.ChatCommands.Parsers.All("name")).HandleWith(args=>TextCommandResult.Success(Find((string)args[0])));
    }
    void Ready(EarthParams p)
    {
        if(Plan!=null||!p.Enabled)return;
        var save=api.WorldManager.SaveGame;
        bool enrolled=save.GetData(Id) is {Length:>0};
        bool selected=api.World.Config.GetBool("earthTransportLatvia");
        Log($"Earth ready. new={earth.CreatedThisStart}, selected={selected}, enrolled={enrolled}");
        if(!enrolled&&(!selected||!earth.CreatedThisStart))return;
        var geo=p.BuildGeometry();
        if(geo.BlocksPerDegreeZ<10500||geo.BlocksPerDegreeZ>11500){Log("Latvia requires 1:10.");return;}
        var plan=new LatviaPlan(geo,api.World.Seed,air.Params?.SafeCellSize??2560,Log);
        harmony=new Harmony(Id);
        try { LatviaPlan.Install(harmony); }
        catch { harmony.UnpatchAll(Id);throw; }
        Plan=LatviaPlan.Current=plan;
        if(!enrolled)save.StoreData(Id,new byte[]{2});
        Log($"Latvia ready: {Plan.Stations.Length} sites, {Plan.Lines.Count} sections, {Plan.Airports.Length} airfields.");
    }
    string Status()
    {
        if(Plan==null)return "Inactive. Select Latvia in a fresh Earth 1:10 world.";
        var r=rail.Registry.All();var a=air.Registry.All();
        int real=Plan.Data.stations.Count(x=>x.kind!="loop"&&x.kind!="border");
        return $"Latvia · {real} stations and stops, {Plan.Stations.Length-real} intermediate and border sites, {Plan.Lines.Count} links, {Plan.Airports.Length} airfields. Built {r.Count(t=>t.IsStation&&t.State==RailState.Placed)} rail sites, {r.Count(t=>!t.IsStation&&t.State==RailState.Placed)} links, {a.Count(t=>t.State==AirState.Placed)} airfields. Search with /etfind NAME.";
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
            .Take(8).Select(t=>{
                int i=t.i-Plan.Stations.Length;
                string key=i<0?Plan.Stations[t.i].Key:Plan.Airports[i].Key;
                string state=i<0?rail.Registry.Get(key)?.State.ToString():air.Registry.Get(key)?.State.ToString();
                return FormattableString.Invariant($"{t.s.name} {t.s.code} ({t.s.kind}, {state??"unexplored"}) /earth tp {t.s.build[1]:F6} {t.s.build[0]:F6}");
            }).ToArray();
        return hits.Length==0?"No match.":string.Join("\n",hits);
    }

    // Prime only the Riga demonstration area. Native proximity and prebuild jobs own the rest.
    readonly Queue<(string key,int x,int z,int field)> queue=new();
    long listener;
    int ticks;
    bool submitted;
    public void RequestAir(string code)
    {
        int i=Array.FindIndex(Plan.Data.airports,t=>t.code==code);
        var f=Plan.Airports[i];
        if(air.Registry.Get(f.Key)?.State!=AirState.Placed)queue.Enqueue((f.Key,f.CenterX,f.CenterZ,i));
    }
    public void RequestLine(string from,string to)
    {
        var l=Plan.Lines.Single(x=>x.From.Name==from&&x.To.Name==to);
        foreach(var s in new[]{l.From,l.To})
            if(rail.Registry.Get(s.Key)?.State!=RailState.Placed)queue.Enqueue((s.Key,s.X,s.Z,-1));
        if(rail.Registry.Get(l.Key)?.State!=RailState.Placed)
            queue.Enqueue((l.Key,(l.From.X+l.To.X)/2,(l.From.Z+l.To.Z)/2,-1));
    }
    void Start()
    {
        if(Plan==null || !rail.Active || !air.Config.Enabled)return;
        RequestAir("EVRA");
        RequestLine("Rīga Centrālā","Vagonu parks");
        RequestLine("Zemitāni","Vagonu parks");
        RequestLine("Vagonu parks","Jāņavārti");
        Log("Start queue "+queue.Count+". "+Status());
        listener=api.Event.RegisterGameTickListener(Tick,1000);
    }
    void Tick(float dt)
    {
        if(queue.Count==0)return;
        var (key,x,z,i)=queue.Peek();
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
            if(rec!=null && rec.State!=RailState.Planned)result=rec.State.ToString();
            else if(rec!=null&&!submitted&&!rail.Busy(key))submitted=rail.StartJob(key,false);
        }
        if(result==null&&ticks<360)return;
        Log(key+" "+(result??"timed out"));
        ticks=0;submitted=false;queue.Dequeue();
        if(queue.Count==0)Log("Queue complete. "+Status());
    }
    public override void Dispose()
    {
        if(listener!=0)api.Event.UnregisterGameTickListener(listener);
        if(earth!=null)earth.ParamsReady-=Ready;
        if(Plan!=null)LatviaPlan.Current=null;
        harmony?.UnpatchAll(Id);base.Dispose();
    }
}

