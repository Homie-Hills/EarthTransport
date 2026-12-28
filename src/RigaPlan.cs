using System;
using System.Collections.Generic;
using EarthMap.Core;
using rnrworldgen.Logic;
using VpAirfields.Logic;
using HarmonyLib;

namespace EarthTransport;

// The pilot owns the two planning grids in an explicitly selected new world.
// No terrain, reservation, job, storage or vehicle methods are patched.
internal sealed class RigaPlan
{
    public readonly StationSpec West, East;
    public readonly LinkSpec Line;
    public readonly SiteSpec Airport;

    public RigaPlan(EarthGeometry geo, long seed, int cell)
    {
        (int x, int z) Project(double lat,double lon)
        {
            geo.FromGeo(lat,lon,out double x,out double z);
            var check=geo.ToGeo(Math.Round(x),Math.Round(z));
            if (check.InGutter || Math.Abs(check.Lat-lat)>0.00006 || Math.Abs(check.Lon-lon)>0.00006)
                throw new InvalidOperationException("Riga lies outside the expected 1:10 projection");
            return (checked((int)Math.Round(x)),checked((int)Math.Round(z)));
        }
        var rix=Project(56.920752,23.970711);
        var central=Project(56.94640,24.12291);
        var parks=Project(56.9440222,24.1569528);
        // Adjacent logical IDs keep the generator's directional link keys stable.
        int cx=central.x/640, cz=central.z/640;
        West=new StationSpec { CellX=cx, CellZ=cz, X=central.x,Z=central.z,
            Name="Rīga Centrālā", Kind=StationKind.Station, Rank=StationRank.Through,
            Decay=DecayState.Intact, Side=-1, Hash=(ulong)seed ^ 0x52494741u };
        // A terminal halt loses its sole named platform during dead-end trimming.
        East=new StationSpec { CellX=cx+1, CellZ=cz, X=parks.x,Z=parks.z,
            Name="Vagonu parks", Kind=StationKind.Station, Rank=StationRank.Through,
            Decay=DecayState.Intact, Side=1, Hash=(ulong)seed ^ 0x5641474fu };
        Line=new LinkSpec { From=West,To=East,Rank=LineRank.Trunk,Hash=(ulong)seed ^ 0x5241494cu };
        Airport=new SiteSpec { CellX=SiteGrid.CellOf(rix.x,cell),CellZ=SiteGrid.CellOf(rix.z,cell),
            CenterX=rix.x,CenterZ=rix.z,AxisX=false,Side=1,Seed=seed ^ 0x45565241,
            PlannedLength=320, Width=28, Size=SiteSize.Medium, Epoch=Epoch.Modern,
            Surface=Surface.Concrete };
    }

    internal static volatile RigaPlan Current;
    public static void Install(Harmony harmony)
    {
        void Hook(Type type,string target,string handler)
        {
            harmony.Patch(AccessTools.Method(type,target),prefix:new HarmonyMethod(typeof(RigaPlan),handler));
        }
        Hook(typeof(SiteGrid),"SiteAt",nameof(AirAt));
        Hook(typeof(SiteGrid),"SitesTouching",nameof(AirArea));
        Hook(typeof(NetworkGrid),"StationAt",nameof(StationAt));
        Hook(typeof(NetworkGrid),"StationsTouching",nameof(StationArea));
        Hook(typeof(NetworkGrid),"LinksTouching",nameof(LineArea));
        foreach(string d in new[]{"East","West","North","South"})
            Hook(typeof(NetworkGrid),d+"Link",nameof(Direction));
    }
    static bool AirAt(int cx,int cz,ref SiteSpec __result)
    {
        var a=Current?.Airport;
        if(a==null) return true;
        __result=cx==a.CellX && cz==a.CellZ ? a : null;
        return false;
    }
    static bool AirArea(RectI area,int pad,ref IEnumerable<SiteSpec> __result)
    {
        var a=Current?.Airport;
        if(a==null) return true;
        __result=a.LevelRect.Grow(pad).Intersects(area) ? new[]{a} : Array.Empty<SiteSpec>();
        return false;
    }
    static bool StationAt(int cx,int cz,ref StationSpec __result)
    {
        var p=Current;
        if(p==null) return true;
        __result=cz!=p.West.CellZ ? null : cx==p.West.CellX ? p.West : cx==p.East.CellX ? p.East : null;
        return false;
    }
    static bool StationArea(Rect area,int margin,ref IEnumerable<StationSpec> __result)
    {
        var p=Current;
        if(p==null) return true;
        var stations=new List<StationSpec>(2);
        var box=area.Grow(margin);
        if(box.Intersects(p.West.Footprint)) stations.Add(p.West);
        if(box.Intersects(p.East.Footprint)) stations.Add(p.East);
        __result=stations;
        return false;
    }
    static bool LineArea(Rect area,GridParams p,ref IEnumerable<LinkSpec> __result)
    {
        var l=Current?.Line;
        if(l==null) return true;
        __result=area.Intersects(l.Corridor(p.CorridorMargin)) ? new[]{l} : Array.Empty<LinkSpec>();
        return false;
    }
    static bool Direction(System.Reflection.MethodBase __originalMethod, StationSpec s,ref LinkSpec __result)
    {
        var p=Current;
        if(p==null) return true;
        __result=(__originalMethod.Name=="EastLink" && s?.Key==p.West.Key) ||
            (__originalMethod.Name=="WestLink" && s?.Key==p.East.Key) ? p.Line : null;
        return false;
    }
}


