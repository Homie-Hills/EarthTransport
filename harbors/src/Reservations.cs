using System;
using rnrworldgen.Logic;
using rnrworldgen.Game;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem
{
    // The railway and airfield mods share two parallel lists in the server's
    // ObjectCache. Use their accessors, rectangle conversion and locking
    // convention. SetOwn belongs to the rail generator and would replace its
    // reservations, so we only ever append our own entries.
    bool HarborReservation(Dock d,bool restore=false)
    {
        var (areas,owners)=Reservations.Lists(api);
        string key="earthtransport:harbor/"+d.id;
        var proposed=d.Footprints();
        lock(areas){
            if(areas.Count!=owners.Count)return false;
            if(owners.Contains(key))return restore;
            if(!restore){
                foreach(var raw in areas){
                    var area=Reservations.FromArr(raw);
                    foreach(var b in proposed)
                        if(area.Intersects(new Rect(b.x0,b.z0,b.x1,b.z1)))return false;
                }
            }
            foreach(var b in proposed){
                areas.Add(Reservations.ToArr(new Rect(b.x0,b.z0,b.x1,b.z1)));
                owners.Add(key);
            }
            return true;
        }
    }
}
