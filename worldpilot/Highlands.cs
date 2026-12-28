#if AUTOMATIC
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using System.Runtime.CompilerServices;
using HarmonyLib;
using rnrworldgen.Game;
#if RETRYSURVEY
using rnrworldgen.Logic;
#endif
using Vintagestory.API.Server;

namespace EarthTransport.Latvia;

internal static class Highlands
{
    // RnR 0.42.0 stores the altitude threshold on each station coroutine.
    // Change only that instance, after it has computed its terrain scores'
    // soft threshold and before either of the two hard altitude comparisons.
    internal static void Install(Harmony h)
    {
        var run=AccessTools.Method(typeof(StationJob),"Run");
        var iterator=run.GetCustomAttribute<IteratorStateMachineAttribute>().StateMachineType;
        h.Patch(AccessTools.Method(iterator,"MoveNext"),
            transpiler:new HarmonyMethod(typeof(Highlands),nameof(AdjustLimit)));
    }

    internal static int Ceiling(int native,int sea,int height)
    {
        // Native non-positive values mean the altitude filter is disabled.
        // Reserve one vertical chunk for structures and station adjustments.
        if(native<=0)return native;
        return Math.Max(native,height-32-sea);
    }

    static int Limit(int native,StationJob job,ICoreServerAPI sapi)
    {
        var plan=LatviaPlan.Current;
        var spec=job.Spec;
        if(native<=0 || plan==null || job.Rebuild || spec==null || !Mountain.Pilot(spec.CellX) ||
           !plan.Stops.ContainsKey((spec.CellX,spec.CellZ)))return native;
        return Ceiling(native,sapi.World.SeaLevel,sapi.WorldManager.MapSizeY);
    }

#if RETRYSURVEY
    static bool CollectCandidates(bool keep,StationJob job)
    {
        if(keep)return true;
        var spec=job.Spec;
        if(job.Rebuild || spec==null)return false;
        bool eligible=spec.Kind==StationKind.Halt;
#if CRITICAL
        // Ordinary through stations can also have an obstructed first yard.
        // Use the existing surveyed positions and the native foreign checks.
        // Leave junctions and native Keep jobs to their existing rules.
        eligible|=spec.Kind==StationKind.Station && spec.Rank==StationRank.Through;
#endif
        return eligible && Mountain.Pilot(spec.CellX)
            && LatviaPlan.Current?.Stops.ContainsKey((spec.CellX,spec.CellZ))==true;
    }
#if REFINEMENT
    // Block codes alone cannot establish who placed a fern tree. Leave
    // Reservations.IsBuilt and every foreign-block count unchanged.
    const string Occupied="foreign buildings on the yard (";
#if CLEARPATH
    static readonly AccessTools.FieldRef<StationJob,RailWorldgenSystem> Rail=
        AccessTools.FieldRefAccess<StationJob,RailWorldgenSystem>("mod");
    static readonly Func<RailWorldgenSystem,StationSpec,bool> NativeKeep=
        AccessTools.Method(typeof(StationJob),"Keep").CreateDelegate<Func<RailWorldgenSystem,StationSpec,bool>>();
#endif
    static bool CheckYard(bool keep,StationJob job,int pass)=>
        keep || (pass==0 && LatviaPlan.Current?.Scale==10 && CollectCandidates(false,job)
#if CLEARPATH
                 && (Rail(job)==null || !NativeKeep(Rail(job),job.Spec))
#endif
        );

#if YARDS
    // The ordinary 32-block thinning skips neighbouring positions on the
    // 16-block second grid. Check every ranked position in that same box
    // after an occupied yard. The coroutine still yields per failed probe.
    static bool Dense(StationJob job,int pass)=>pass==1 && CheckYard(false,job,0);
    static int Budget(int native,StationJob job,int pass)=>Dense(job,pass)?143:native;
    static bool Nearby(bool native,StationJob job,int pass)=>native && !Dense(job,pass);
#endif
#if SPACING
    static readonly string[] Sides={"WestLink","EastLink","NorthLink","SouthLink"};
    static int Step(int step,StationJob job,int pass)=>CheckYard(false,job,pass)?8:step;
    internal static bool Viable(int run,int lateral,int advance,int drift){
        // Keep at least two short approach leads plus room to turn. Do not
        // demand a longer free run than this link originally provided.
        int left=run-advance;
        return left>=Math.Min(run,40) && left>=Math.Min(run,24+Math.Abs(lateral+drift)/2);
    }
    static bool Reject(string key,int dx,int dz,StationJob job,int pass,bool prior){
        if(prior || !Dense(job,pass))return prior;
        if(dx*dx+dz*dz>96*96)return true;
        foreach(string side in Sides){
            if(!LatviaPlan.Current.Exits.TryGetValue((key,side),out var link))continue;
            var (x,z,u,v)=link.Ends();
            int sign=link.From.Key==key?1:-1;
            if(!Viable(link.NS?v-z:u-x,link.NS?u-x:v-z,
                sign*(link.NS?dz:dx),-sign*(link.NS?dx:dz)))return true;
        }
        return false;
    }
    static readonly Func<string,int,int,bool> NativeReject=AccessTools.Method(typeof(StationJob),"ProbeReject")
        .CreateDelegate<Func<string,int,int,bool>>();
    static bool Screen(string key,int dx,int dz,StationJob job,int pass)=>
        Reject(key,dx,dz,job,pass,NativeReject(key,dx,dz));
#endif
#if FALLBACK
    // The first ranked search must prefer naturally clear sites, including
    // those already used by existing route plans. Only after the generator
    // has finished that search may the observed-tree fallback participate.
    static bool Preflight(bool keep,StationJob job,int pass){
        bool check=CheckYard(keep,job,pass);
        if(check && job.Spec!=null && Mountain.Pilot(job.Spec.CellX))
            Vegetation.AfterSurvey(job);
        return check;
    }
#endif
    static bool RetryYard(bool keep,StationJob job,int pass,string reject)=>
        keep || (reject?.StartsWith(Occupied,StringComparison.Ordinal)==true &&
                 CheckYard(false,job,pass));
#endif
#endif

    static IEnumerable<CodeInstruction> AdjustLimit(IEnumerable<CodeInstruction> instructions,MethodBase original)
    {
        var fields=AccessTools.GetDeclaredFields(original.DeclaringType);
        var owner=fields.Single(f=>f.FieldType==typeof(StationJob));
        FieldInfo Local(string name)=>fields.Single(f=>f.FieldType==typeof(int)
            && f.Name.StartsWith("<"+name+">",StringComparison.Ordinal));
        var max=Local("maxAlt");
        var soft=Local("softTop");
        var code=instructions.ToList();
        int index=code.FindIndex(i=>i.StoresField(soft));
        if(index<0 || code.Count(i=>i.StoresField(soft))!=1 || code.Count(i=>i.StoresField(max))!=1 ||
           code.FindIndex(i=>i.StoresField(max))>=index)
            throw new InvalidOperationException("Recheck native StationJob altitude selection");
        // this.maxAlt = Limit(this.maxAlt, this.job, this.job.sapi)
        code.InsertRange(index+1,new CodeInstruction[]{
            new(OpCodes.Ldarg_0),new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,max),
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,owner),new(OpCodes.Dup),
            new(OpCodes.Ldfld,AccessTools.Field(typeof(StationJob),"sapi")),
            new(OpCodes.Call,AccessTools.Method(typeof(Highlands),nameof(Limit))),
            new(OpCodes.Stfld,max)
        });
#if RETRYSURVEY
        // The first Keep branch chooses between null and a ranked candidate
        // list. RnR checks up to 12 positions per survey.
        var keep=AccessTools.Method(typeof(StationJob),"Keep");
        int gate=code.FindIndex(c=>c.Calls(keep));
        if(gate<0 || gate+4>=code.Count || code[gate+1].opcode!=OpCodes.Brtrue_S ||
           code[gate+2].opcode!=OpCodes.Ldnull || code[gate+3].opcode!=OpCodes.Br_S ||
           code[gate+4].opcode!=OpCodes.Newobj ||
           code[gate+4].operand is not ConstructorInfo ctor ||
           ctor.DeclaringType!=typeof(List<(double,int,int,int,int,int)>))
            throw new InvalidOperationException("Recheck native StationJob candidate selection");
        code.InsertRange(gate+1,new CodeInstruction[]{
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,owner),
            new(OpCodes.Call,AccessTools.Method(typeof(Highlands),nameof(CollectCandidates)))
        });
#if REFINEMENT
        // In 0.42.0 the second Keep guards a native preflight on the winning
        // footprint. The third starts another ranked survey after rejection.
        // Add just one pass (48x40 radii to 96x80) after a confirmed occupied
        // yard. ProbeReject, claim checks, terrain checks and the separate
        // final foreign-block veto all still run. No shared retry state.
        var pass=Local("pass");
        var reject=fields.Single(f=>f.FieldType==typeof(string) &&
            f.Name.StartsWith("<reject>",StringComparison.Ordinal));
        int check=code.FindIndex(gate+1,c=>c.Calls(keep));
        int retry=code.FindLastIndex(c=>c.Calls(keep));
        if(check<0 || retry<=check || code.Count(c=>c.Calls(keep))!=3 ||
           code[check+1].opcode!=OpCodes.Brfalse || code[retry+1].opcode!=OpCodes.Brfalse ||
           !code.Skip(check).Take(retry-check).Any(c=>c.opcode==OpCodes.Ldstr && Equals(c.operand,Occupied)))
            throw new InvalidOperationException("Recheck native StationJob foreign-yard retry");
        code.InsertRange(retry+1,new CodeInstruction[]{
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,owner),
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,pass),
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,reject),
            new(OpCodes.Call,AccessTools.Method(typeof(Highlands),nameof(RetryYard)))
        });
        code.InsertRange(check+1,new CodeInstruction[]{
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,owner),
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,pass),
#if FALLBACK
            new(OpCodes.Call,AccessTools.Method(typeof(Highlands),nameof(Preflight)))
#else
            new(OpCodes.Call,AccessTools.Method(typeof(Highlands),nameof(CheckYard)))
#endif
        });
#if YARDS
        var count=AccessTools.PropertyGetter(typeof(List<(int,int)>),"Count");
        int budget=code.FindIndex(gate,c=>c.Calls(count));
        int nearby=code.FindIndex(gate,c=>c.operand is MethodInfo mi &&
            mi.DeclaringType==typeof(Enumerable) && mi.Name=="Any" && mi.IsGenericMethod &&
            mi.GetGenericArguments().First()==typeof((int,int)));
        if(budget<=gate || !code[budget+1].LoadsConstant(12) || nearby<=budget || nearby>=check)
            throw new InvalidOperationException("Recheck native StationJob spacing");
        void Hook(int at,string name)=>code.InsertRange(at,new CodeInstruction[]{
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,owner),
            new(OpCodes.Ldarg_0),new(OpCodes.Ldfld,pass),
            new(OpCodes.Call,AccessTools.Method(typeof(Highlands),name))
        });
        Hook(nearby+1,nameof(Nearby));
        Hook(budget+2,nameof(Budget));
#if SPACING
        var step=Local("step");
        int advance=code.FindLastIndex(c=>c.StoresField(step));
        int probe=code.FindIndex(c=>c.Calls(AccessTools.Method(typeof(StationJob),"ProbeReject")));
        if(probe<gate || probe>=budget || advance<=retry)
            throw new InvalidOperationException("Recheck native StationJob steps and clearance");
        Hook(advance,nameof(Step));
        code.RemoveAt(probe);
        Hook(probe,nameof(Screen));
#endif
#endif
#endif
#endif
        return code;
    }
}
#endif
