using System;
using System.Linq;
using System.Text;
using HarmonyLib;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Vintagestory.API.Common;
using Vintagestory.API.Server;

namespace EarthTransport.Latvia;

// The vanilla "loreContent" switch also edits hostile mobs. Only switch off worldgen here.
public sealed class LatviaStructures:ModSystem
{
    const string Owner="earthtransport.lv.structures";
    Harmony hooks;
    IAsset structures,villages;
    byte[] originalStructures,originalVillages;
    static ICoreServerAPI owner;
    public override double ExecuteOrder()=>0.01;

    public override void StartServerSide(ICoreServerAPI api)
    {
        var cfg=api.World.Config;
#if ADAPTIVE
        if(!cfg.GetBool("earthTransportLatvia") ||
            cfg.GetAsString("earthWorldSize","") is not ("5" or "10" or "25" or "50" or "100"))return;
#else
        if(!cfg.GetBool("earthTransportLatvia")||cfg.GetAsString("earthWorldSize","")!="10")return;
#endif
        structures=api.Assets.Get(new AssetLocation("game:worldgen/structures.json"));
        villages=api.Assets.Get(new AssetLocation("game:worldgen/villages.json"));
        originalStructures=structures.Data;
        originalVillages=villages.Data;
        var gen=structures.ToObject<JObject>();
        var v=villages.ToObject<JObject>();
        var entries=(JArray)gen["structures"];
        int count=entries.Count;
        foreach(var item in entries.ToArray())
        {
            string id=(string)item["code"]??"";
            if(id.Contains("ruin",StringComparison.OrdinalIgnoreCase)||
                id=="arcticsupplies"||id=="gates"||id=="buriedtreasurechest"||id=="trader-repurposed")
                item.Remove();
        }
        v["chanceMultiplier"]=0;
        structures.Data=Encoding.UTF8.GetBytes(gen.ToString(Formatting.None));
        villages.Data=Encoding.UTF8.GetBytes(v.ToString(Formatting.None));
        owner=api;
        hooks=new Harmony(Owner);
        hooks.Patch(AccessTools.Method("Vintagestory.ServerMods.GenDungeons:StartServerSide"),
            prefix:new HarmonyMethod(typeof(LatviaStructures),nameof(SkipDungeons)));
        hooks.Patch(AccessTools.Method("Vintagestory.GameContent.GenStoryStructures:InitWorldGen"),
            prefix:new HarmonyMethod(typeof(LatviaStructures),nameof(SkipStory)));
        api.Logger.Notification($"[EarthTransport] Removed {count-entries.Count} structure groups. Ruined villages off.");
    }
    static bool SkipDungeons(ICoreServerAPI __0)
    {
        if(!ReferenceEquals(owner,__0))return true;
        owner.Logger.Notification("[EarthTransport] Lore dungeons off.");
        return false;
    }
    static bool SkipStory()
    {
        owner.Logger.Notification("[EarthTransport] Story locations off.");
        return false;
    }
    public override void Dispose()
    {
        if(hooks!=null){hooks.UnpatchAll(Owner);owner=null;}
        if(originalStructures!=null)structures.Data=originalStructures;
        if(originalVillages!=null)villages.Data=originalVillages;
        base.Dispose();
    }
}
