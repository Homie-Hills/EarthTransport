using System;
using System.Collections.Generic;
using System.Linq;
using EarthMap.Core;
using HarmonyLib;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using VpAirfields.Logic;

namespace EarthTransport.Latvia;

internal static class AirportScale
{
    // AirfieldsModSystem.ReservationFor grows the level area by GradeMargin + 2,
    // then SharedReservations.RectFor reserves another 16 blocks on every side.
    const int CorridorMargin = 16;
    const int MaxMoveMeters = 18000;

    static IEnumerable<RectI> RailBounds(LatviaPlan p)
    {
        foreach (var station in p.Stations)
        {
            int radius=p.Scale>=25?20:station.Rank==StationRank.Junction?112:64;
#if PRECISION
            // During plan construction the native Layout getter is not yet
            // patched to return the custom turnout arms.
            if (p.YardPlans.TryGetValue(station.Key, out var layout))
            {
                var (x0, z0) = station.At(layout.MinU, layout.MinV);
                var (x1, z1) = station.At(layout.MaxU, layout.MaxV);
                yield return new RectI(Math.Min(x0, x1), Math.Min(z0, z1),
                    Math.Max(x0, x1) + 1, Math.Max(z0, z1) + 1).Grow(radius + 8);
                continue;
            }
#endif
            var r = station.Footprint.Grow(radius);
            yield return new RectI(r.X1, r.Z1, r.X2, r.Z2);
        }
        foreach (var line in p.Lines)
        {
            // Native shared reservations follow the nodes, not the bounding
            // box of a diagonal route. Reserve short pieces of each alignment.
            var trace = p.Tracks[line.Key];
            var a = (X:(double)line.From.X, Z:(double)line.From.Z);
            for (int i = 0; i <= trace.Length; ++i)
            {
                var b = i < trace.Length ? trace[i] : (X:(double)line.To.X, Z:(double)line.To.Z);
                var dx=b.X-a.X;
                var dz=b.Z-a.Z;
                int pieces=Math.Max(1,(int)Math.Ceiling(Math.Max(Math.Abs(dx),Math.Abs(dz))/24));
                for(int j=0;j<pieces;j++)
                {
                    double x=a.X+dx*j/pieces,z=a.Z+dz*j/pieces;
                    double u=x+dx/pieces,v=z+dz/pieces;
                    yield return new RectI((int)Math.Floor(Math.Min(x,u)),(int)Math.Floor(Math.Min(z,v)),
                        (int)Math.Ceiling(Math.Max(x,u))+1,(int)Math.Ceiling(Math.Max(z,v))+1).Grow(CorridorMargin);
                }
                a=b;
            }
        }
    }

    // In compressed worlds the station's speculative survey radius can
    // cover a whole adjacent airport. Keep the footprint + native 16 buffer
    // + 4 extra. The native survey checks every actual candidate against
    // foreign reservations, including the full buffer, before it may move.
    internal static void Install(Harmony h) =>
        h.Patch(AccessTools.Method(typeof(StationJob),nameof(StationJob.SearchRadiusOf)),
            postfix:new HarmonyMethod(typeof(AirportScale),nameof(SharedMargin)));
    static void SharedMargin(StationSpec s,ref int __result){
        var p=LatviaPlan.Current;
        if(p!=null && p.Scale>=25 && s!=null && p.Stops.ContainsKey((s.CellX,s.CellZ)))
            __result=Math.Min(__result,4);
    }
    // For a fixed Z shift, each obstacle excludes an open interval of X shifts.
    // Half-open native rectangles may touch. Merge just the interval containing
    // zero and return its nearest endpoint, or zero if the origin is free.
    static int NearestX(RectI runway, int dz, List<RectI> obstacles)
    {
        int left = 0, right = int.MinValue;
        foreach (var r in obstacles)
        {
            if (r.Z1 <= runway.Z0 + dz || r.Z0 >= runway.Z1 + dz) continue;
            int start = r.X0 - runway.X1;
            if (start >= right)
            {
                if (right > 0 || start >= 0) break;
                left = start;
            }
            right = Math.Max(right, r.X1 - runway.X0);
        }
        return right <= 0 ? 0 : -left <= right ? left : right;
    }

    static bool Place(SiteSpec field, int limit, SpatialIndex<RectI> rail, List<RectI> reserved,int padding)
    {
        int side = field.Side;
        int bestX = 0, bestZ = 0, bestSide = side;
        int best = limit * limit + 1;
        var obstacles = new List<RectI>();
        var rows = new HashSet<int>();
        for (int pass = 0; pass < 2 && best != 0; pass++)
        {
            field.Side = pass == 0 ? side : -side;
            var runway = field.LevelRect.Grow(padding);
            var bounds = runway.Grow(limit);
            obstacles.Clear();
            foreach (var r in rail.Candidates(bounds.X0, bounds.Z0, bounds.X1, bounds.Z1))
                if (bounds.Intersects(r)) obstacles.Add(r);
            foreach (var r in reserved)
                if (bounds.Intersects(r)) obstacles.Add(r);
            obstacles.Sort((a, b) => a.X0 != b.X0 ? a.X0.CompareTo(b.X0) : a.Z0.CompareTo(b.Z0));

            // The nearest feasible row is at zero or at a blocked interval's
            // upper/lower edge. This also finds gaps smaller than a search grid.
            rows.Clear();
            void Consider(int dz)
            {
                if (Math.Abs(dz) > limit || dz * dz >= best || !rows.Add(dz)) return;
                int dx = NearestX(runway, dz, obstacles);
                if (Math.Abs(dx) > limit) return;
                int d = dx * dx + dz * dz;
                if (d >= best) return;
                best = d;
                bestX = dx;
                bestZ = dz;
                bestSide = field.Side;
            }
            Consider(0);
            foreach (var r in obstacles)
            {
                if (best == 0) break;
                Consider(r.Z0 - runway.Z1);
                Consider(r.Z1 - runway.Z0);
            }
        }
        field.Side = bestSide;
        if (best > limit * limit) return false;
        field.CenterX += bestX;
        field.CenterZ += bestZ;
        reserved.Add(field.LevelRect.Grow(padding));
        return true;
    }

    internal static void Apply(LatviaPlan p, EarthGeometry geo, double scale,int gradeMargin)
    {
#if CLEARANCE
        // The 1:10 international catalogue lacks the European hand-surveyed
        // runway displacements. Search the same protected clearances as the
        // other scales, without changing runway dimensions or registry IDs.
        if(scale==10){
            var index=new SpatialIndex<RectI>(RailBounds(p),r=>(r.X0,r.Z0,r.X1,r.Z1));
            var taken=new List<RectI>();
            for(int i=0;i<p.Airports.Length;i++){
                var site=p.Data.airports[i];
                if(site.sid<9000000)continue;
                var field=p.Airports[i];
                int x=field.CenterX,z=field.CenterZ,side=field.Side;
                // Bound displacement to half a runway, never over 180 blocks.
                // When no candidate fits, leave the native planner in charge.
                if(!Place(field,Math.Min(180,field.PlannedLength/2),index,taken,gradeMargin+18))continue;
                if(x==field.CenterX && z==field.CenterZ && side==field.Side)continue;
                var pos=geo.ToGeo(field.CenterX,field.CenterZ);
                site.build=new[]{pos.Lon,pos.Lat};
                p.Log($"Pilot airfield {site.code} clearance dx={field.CenterX-x} dz={field.CenterZ-z} side={field.Side}");
            }
            return;
        }
#endif
        if (scale == 10) return;
        if (!double.IsFinite(scale) || scale < 5 || scale > 100)
            throw new ArgumentOutOfRangeException(nameof(scale));
        int limit = (int)Math.Floor(MaxMoveMeters / scale);
        var rail = new SpatialIndex<RectI>(RailBounds(p), r => (r.X0, r.Z0, r.X1, r.Z1));
        var reserved = new List<RectI>(p.Airports.Length);
        var shifts = new List<double>(p.Airports.Length);
        int fallback = 0, minimum = 0, moved = 0;
        for (int i = 0; i < p.Airports.Length; i++)
        {
            var t = p.Data.airports[i];
            double meters = t.meters.GetValueOrDefault();
            if (!(meters > 0)) { meters = t.length * 10.0; fallback++; }
            // Native Survey accepts a preplanned strip down to 60 blocks.
            // WorldOptions caps the runway setting at 1,000 blocks.
            int length = (int)Math.Clamp(Math.Round(meters / scale), 60, 1000);
            if (length == 60) minimum++;
            p.Airports[i].PlannedLength = t.length = length;
        }
        // Reserve larger sites first. Keep array order and permanent cell keys
        // untouched because the native registry and discovery use them directly.
        foreach (int i in Enumerable.Range(0, p.Airports.Length)
                     .OrderByDescending(i => p.Data.airports[i].kind == "large_airport").ThenByDescending(i => p.Airports[i].PlannedLength)
                     .ThenByDescending(i => p.Airports[i].Width)
                     .ThenBy(i => p.Data.airports[i].sid))
        {
            var t = p.Data.airports[i];
            var field = p.Airports[i];
            geo.FromGeo(t.coord[1], t.coord[0], out double x, out double z);
            int x0 = field.CenterX = (int)Math.Round(x);
            int z0 = field.CenterZ = (int)Math.Round(z);
            if (!Place(field, limit, rail, reserved,gradeMargin+2+16))
            {
                p.DeferredAirports.Add(field.Key);
                t.build = (double[])t.coord.Clone();
                continue;
            }
            var pos = geo.ToGeo(field.CenterX, field.CenterZ);
            t.build = new[] { pos.Lon, pos.Lat };
            int dx = field.CenterX - x0, dz = field.CenterZ - z0;
            if (dx != 0 || dz != 0) moved++;
            shifts.Add(Math.Sqrt(dx * dx + dz * dz));
        }
        shifts.Sort();
        double Percentile(double q) => shifts.Count == 0 ? 0 : shifts[(int)((shifts.Count - 1) * q)];
        p.Log($"Airfields 1:{scale}: {reserved.Count}/{p.Airports.Length} clear, " +
              $"{p.DeferredAirports.Count} deferred (no fit within {limit} blocks), {moved} shifted " +
              $"(median {Percentile(.5):F1}, p95 {Percentile(.95):F1}, max {Percentile(1):F1} blocks), " +
              $"{minimum} at native minimum, {fallback} without measured length.");
    }
}


