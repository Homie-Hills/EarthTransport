using HarmonyLib;
using System;
using rnrworldgen.Game;
using rnrworldgen.Logic;

namespace EarthTransport.Latvia;

internal static class Yards
{
#if CENTRAL
    // Keep Białystok's existing north approach and south service road. Both
    // new arms use the original standard station's outer straight nodes.
    internal static StationLayout ThroughDepot(StationSpec s,bool west,bool east)
    {
        s.Rot=1;s.JunctionN=s.JunctionS=false;s.LayoutCode=null;
        var l=(StationLayout)AccessTools.Method(typeof(StationLayout),"Build")
            .Invoke(null,new object[]{StationKind.Station,s.Side,1,0,false});
        int Arm(int side){
            int start=l.Nodes.FindIndex(n=>n.U==side*36&&n.V==0);
            if(start<0)throw new InvalidOperationException("Missing service road throat");
            foreach(var (u,v) in new[]{(46,3),(54,10),(57,20),(57,30),(57,40)}){
                int id=l.Nodes.Count;
                l.Nodes.Add(new LayoutNode{U=u*side,V=v*side});
                l.Links.Add((start,id));start=id;
            }
            return start;
        }
        if(east){l.North=true;l.PortalNorth=Arm(-1);l.DirNorth=(0,-1);}
        if(west){l.South=true;l.PortalSouth=Arm(1);l.DirSouth=(0,1);}
        l.MinU=Math.Min(l.MinU,-64);l.MaxU=Math.Max(l.MaxU,64);
        l.MinV=Math.Min(l.MinV,-47);l.MaxV=Math.Max(l.MaxV,47);
        return l;
    }
#endif
    // All lateral arms are expressed in the local frame of the platform.
    // Build returns a new native halt. StationLayout.For would mutate RnR's global cache.
    internal static StationLayout Create(Site t,StationSpec s,bool west,bool east,int count)
    {
        s.Kind=StationKind.Halt;
        s.Rank=count>=3?StationRank.Junction:StationRank.Halt;
        s.Rot=t.vertical?1:0;
        s.LayoutCode=null;
        s.JunctionN=s.JunctionS=false;
        var l=(StationLayout)AccessTools.Method(typeof(StationLayout),"Build")
            .Invoke(null,new object[]{StationKind.Halt,s.Side,1,0,false});
        int Add(int from,int u,int v)
        {
            int id=l.Nodes.Count;
            l.Nodes.Add(new LayoutNode{U=u,V=v});
            l.Links.Add((from,id));
            l.MinU=Math.Min(l.MinU,u-7);l.MaxU=Math.Max(l.MaxU,u+7);
            l.MinV=Math.Min(l.MinV,v-7);l.MaxV=Math.Max(l.MaxV,v+7);
            return id;
        }
        void Arm(int end,int side)
        {
            if(end==0)return;
            bool through=end<0?(t.vertical?s.HasNorth:west):(t.vertical?s.HasSouth:east);
#if CENTRAL
            // The existing Polish junction forks at +24. Continue the old
            // straight east from there instead of moving the north turnout.
            bool retain=t.sid==3000049 && end>0;
#else
            const bool retain=false;
#endif
            int u=through&&!retain?16:24;
            int start=l.Nodes.FindIndex(n=>n.U==end*u&&n.V==0);
            if(start<0)throw new InvalidOperationException("Missing halt connection "+t.name);
            int id=start;
            foreach(var (x,z) in new[]{(10,3),(18,10),(21,20),(21,30)})
                id=Add(id,end*(u+x),side*z);
            if(through)
            {
                int p=end<0?l.PortalWest:l.PortalEast;
                if(Math.Abs(l.Nodes[p].U)==24)
                {
                    int exit=Add(Add(p,32*end,0),40*end,0);
                    if(end<0)l.PortalWest=exit;else l.PortalEast=exit;
                }
            }
            if(side<0){l.North=true;l.PortalNorth=id;l.DirNorth=(0,-1);}
            else{l.South=true;l.PortalSouth=id;l.DirSouth=(0,1);}
        }
        Arm(t.northArm,-1);
        Arm(t.southArm,1);
        return l;
    }
    internal static void Install(Harmony h)
    {
        h.Patch(AccessTools.PropertyGetter(typeof(StationSpec),"Layout"),prefix:new HarmonyMethod(typeof(Yards),nameof(Layout)));
        h.Patch(AccessTools.Method(typeof(StationJob),"NameDeadEnds"),prefix:new HarmonyMethod(typeof(Yards),nameof(KeepDestination)));
        foreach(string name in new[]{"PortalOf","PortalDir","LeadDir"})
            h.Patch(AccessTools.Method(typeof(GaugePlan),name),prefix:new HarmonyMethod(typeof(Yards),name));
    }
    // A freight stub is an intentional destination. RnR normally removes the
    // routing name from a halt when its unused end gets a buffer stop.
    static bool KeepDestination(SiteRecord st,bool named)
    {
        var plan=LatviaPlan.Current;
        if(named || st==null || plan==null || !plan.YardPlans.ContainsKey(st.Key))return true;
        for(int i=0;i<plan.Stations.Length;i++)
            if(plan.Stations[i].Key==st.Key)
                return !plan.Data.stations[i].uid.Contains("/branch-");
        return true;
    }
    // Native terrain survey can clone a spec while trying nearby positions.
    static bool Custom(StationSpec s)=>s!=null && LatviaPlan.Current?.YardPlans.ContainsKey(s.Key)==true;
    static bool Layout(StationSpec __instance,ref StationLayout __result)
    {
        if(!Custom(__instance))return true;
        __result=LatviaPlan.Current.YardPlans[__instance.Key];
        return false;
    }
    static int Local(StationSpec s,int d)=>s.Rot==0?d:d switch {0=>3,1=>2,2=>0,_=>1};
    static bool PortalOf(StationSpec s,int dir,ref (bool,PortalKind) __result)
    {
        if(!Custom(s))return true;
        __result=(false,(PortalKind)Local(s,dir));
        return false;
    }
    static bool PortalDir(StationSpec s,int dir,ref ((int,int),StationSpec) __result)
    {
        if(!Custom(s))return true;
        __result=(Local(s,dir) switch {0=>(-1,0),1=>(1,0),2=>(0,-1),_=>(0,1)},s);
        return false;
    }
    static bool LeadDir(StationSpec s,int dir,bool into,ref (double,double) __result)
    {
        if(!Custom(s))return true;
        double sign=((dir&1)==1)!=into?1:-1;
        __result=dir<2?(sign,0):(0,sign);
        return false;
    }
}
