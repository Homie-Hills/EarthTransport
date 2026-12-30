using System;
using System.Collections.Generic;
using System.Linq;

namespace EarthTransport.Latvia;

// Select additional independent docks from the same surveyed Berth.Find
// results. Never translate a pier to an unsurveyed point on the waterfront.
internal static class MultiBerth
{
    // At 1:10 keep the terminal clustered within about 1.3 km of its
    // mapped landing. A pair of parallel 33-block turning envelopes
    // normally has another seven blocks between them.
    const int Reach=128, Pitch=40;

    static bool Separate(Dock a,Dock b)
    {
        // Same bounds as PlaceHarbor, including the road landing, deck,
        // boarding side and full turning sweep at both ends of the pair.
        var p=a.Bounds(-a.length-2,Berth.Ahead,-9,23);
        var q=b.Bounds(-b.length-2,Berth.Ahead,-9,23);
        return p.x1<=q.x0 || p.z1<=q.z0 || p.x0>=q.x1 || p.z0>=q.z1;
    }

    // Iterate directly. The caller runs all normal placement checks and
    // adds each committed dock to accepted before asking for the next one.
    // A veto therefore never consumes a slot or blocks a nearby alternative.
    public static IEnumerable<Dock> Find(Dock primary,IEnumerable<Dock> options,
        IReadOnlyCollection<Dock> accepted,int preferredSide=0)
    {
        var origin=primary.RoadEnd;
        var ranked=new List<(int cost,Dock dock)>();
        foreach(var d in options){
            if(d.y!=primary.y || !Separate(primary,d))continue;
            int parallel=d.dx*primary.dx+d.dz*primary.dz;
            if(parallel<0)continue; // Opposite riverbank or a different basin.
            var bank=d.RoadEnd;
            int x=bank.x-origin.x,z=bank.z-origin.z;
            if(Math.Abs(x)>Reach || Math.Abs(z)>Reach || x*x+z*z>Reach*Reach)continue;
            int along=x*primary.dx+z*primary.dz;
            int side=z*primary.dx-x*primary.dz;
            // Parallel wharves should serve the same strip of coast. Less
            // regular shorelines may instead support a perpendicular quay.
            if(parallel==1 && Math.Abs(along)>Math.Abs(side))continue;
            int offset=Math.Abs(side);
            int cost=4*Math.Abs(offset-Pitch)+Math.Abs(along)+Math.Abs(d.length-primary.length);
            if(preferredSide!=0 && Math.Sign(side)!=Math.Sign(preferredSide))cost+=48;
            if(parallel==0)cost+=600;
            ranked.Add((cost,d));
        }
        // Preserve the original planner's distance tie-breaker. OrderBy
        // is stable, so a repeated survey gives the same proposals.
        foreach(var entry in ranked.OrderBy(e=>e.cost))
            if(accepted.All(other=>Separate(other,entry.dock)))
                yield return entry.dock;
    }
}
