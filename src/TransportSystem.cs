using System;
using EarthMap;
using HarmonyLib;
using rnrworldgen.Game;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using VpAirfields.Game;
using RailState=rnrworldgen.Game.SiteState;
using AirState=VpAirfields.Game.SiteState;

namespace EarthTransport;

public sealed class TransportSystem : ModSystem
{
    const string Id="earthtransport.riga.v1";
    ICoreServerAPI api;
    EarthMapSystem earth;
    AirfieldsModSystem air;
    RailWorldgenSystem rail;
    Harmony harmony;
    RigaPlan plan;
    long listener;
    public override double ExecuteOrder()=>1.5;

    public override void StartServerSide(ICoreServerAPI server)
    {
        api=server;
        earth=api.ModLoader.GetModSystem<EarthMapSystem>();
        air=api.ModLoader.GetModSystem<AirfieldsModSystem>();
        rail=api.ModLoader.GetModSystem<RailWorldgenSystem>();
        earth.ParamsReady+=Ready;
        api.Event.ServerRunPhase(EnumServerRunPhase.RunGame,Start);
        api.ChatCommands.Create("earthtransport").WithDescription("Show Riga pilot sites and build status")
            .RequiresPrivilege(Privilege.chat).HandleWith(_=>TextCommandResult.Success(Status()));
    }
    void Log(string text)=>api.Logger.Notification("[EarthTransport] "+text);
    void Ready(EarthParams p)
    {
        if (plan!=null || !p.Enabled) return;
        var save=api.WorldManager.SaveGame;
        bool enrolled=save.GetData(Id) is {Length:>0};
        var geo=p.BuildGeometry();
        bool requested=api.World.Config.GetBool("earthTransportRiga");
        Log($"Earth ready. new={earth.CreatedThisStart}, selected={requested}, enrolled={enrolled}, blocks/degree={geo.BlocksPerDegreeZ:F2}");
        if (!enrolled && (!requested || !earth.CreatedThisStart)) return;
        if(geo.BlocksPerDegreeZ<10500 || geo.BlocksPerDegreeZ>11500) { Log("Pilot requires Earth 1:10."); return; }
        var pilot=new RigaPlan(geo,api.World.Seed,air.Params?.SafeCellSize ?? 2560);
        harmony=new Harmony(Id);
        try { RigaPlan.Install(harmony); }
        catch { harmony.UnpatchAll(Id); throw; }
        RigaPlan.Current=plan=pilot;
        if(!enrolled) save.StoreData(Id,new byte[]{1});
        Log($"Plan RIX {plan.Airport.Key} at {plan.Airport.CenterX},{plan.Airport.CenterZ}; Central {plan.West.Key} at {plan.West.X},{plan.West.Z}; Vagonu {plan.East.Key} at {plan.East.X},{plan.East.Z}; link {plan.Line.Key}");
    }
    string Status()
    {
        if(plan==null) return "Riga pilot inactive. Requires a new, opted-in Earth 1:10 world.";
        string Station(string key)
        {
            var r=rail.Registry.Get(key);
            return r==null ? "pending" : $"{r.State} [{r.X},{r.Y},{r.Z}]";
        }
        var a=air.Registry.Get(plan.Airport.Key);
        string runway=a==null ? "pending" : $"{a.State} [{a.X},{a.Y},{a.Z}] {a.Length} blocks";
        return $"RIX {runway} | Rīga Centrālā {Station(plan.West.Key)} | Vagonu parks {Station(plan.East.Key)} | Line {Station(plan.Line.Key)}";
    }

    bool Placed(string key)=>rail.Registry.Get(key)?.State==RailState.Placed;
    bool Complete()=>air.Registry.Get(plan.Airport.Key)?.State==AirState.Placed
        && Placed(plan.West.Key) && Placed(plan.East.Key) && Placed(plan.Line.Key);

    void Start()
    {
        if(plan==null) return;
        if(Complete()) { Log("Restored. "+Status()); return; }
        if(!rail.Active || !air.Config.Enabled) { Log("Both generators must be enabled."); return; }
        listener=api.Event.RegisterGameTickListener(Tick,1000);
    }

    // Request each native map-region decision. Submit at most one build at a time.
    // Do not bypass a rejection, retry a failed job, or replace player edits.
    int step,ticks;
    string previous;
    bool airStarted;
    string lastKey;
    void Tick(float dt)
    {
        string status=Status();
        if(previous!=status || ticks%30==0) { Log(status); previous=status; }
        if(++ticks>480) { Log("Timed out waiting for the generators. "+status); Stop(); return; }
        if(ticks==1)
        {
            void Load(int x,int z)=>api.WorldManager.LoadChunkColumn(x/32,z/32,false);
            Load(plan.Airport.CenterX,plan.Airport.CenterZ);
            Load(plan.West.X,plan.West.Z);
            Load(plan.East.X,plan.East.Z);
            return;
        }
        if(step==0)
        {
            var rec=air.Registry.Get(plan.Airport.Key);
            if(rec==null) return;
            if(rec.State==AirState.Planned)
            {
                if(!airStarted && (ticks==2 || ticks%5==0))
                    airStarted=air.StartJob(plan.Airport);
                return;
            }
            if(rec.State!=AirState.Placed) Log($"Airport {rec.State}: {rec.Reason}");
            step++;
        }
        if(step<=3)
        {
            string key=step==1 ? plan.West.Key : step==2 ? plan.East.Key : plan.Line.Key;
            if(step==3 && (!Placed(plan.West.Key) || !Placed(plan.East.Key)))
            {
                Log("Line skipped because a station is unavailable.");
                Stop();
                return;
            }
            var rec=rail.Registry.Get(key);
            if(rec==null) return;
            if(rec.State==RailState.Planned)
            {
                if(!rail.Busy(key) && lastKey!=key && rail.StartJob(key,false))
                {
                    Log($"Queued {key}");
                    lastKey=key;
                }
                return;
            }
            if(rec.State!=RailState.Placed) Log($"{key} {rec.State}: {rec.Reason}");
            step++;
            return;
        }
        Log((Complete() ? "Pilot complete. " : "Pilot incomplete. ")+Status());
        Stop();
    }

    void Stop() { if(listener!=0) api.Event.UnregisterGameTickListener(listener); listener=0; }
    public override void Dispose()
    {
        Stop();
        if(earth!=null) earth.ParamsReady-=Ready;
        if(plan!=null) RigaPlan.Current=null;
        harmony?.UnpatchAll(Id);
        base.Dispose();
    }
}
