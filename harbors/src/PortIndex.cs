using System;
using System.Collections.Generic;

namespace EarthTransport.Latvia;

// Index individual survey anchors, including alternate sites. Final distance
// checks use the same strict 320-block square as the original Baltic scan.
internal sealed class PortIndex<T>
{
    const int Reach=320;
    readonly Dictionary<(int,int),List<(int x,int z,T port)>> cells=new();
    public void Add(int x,int z,T port){
        var key=(x>>9,z>>9);
        if(!cells.TryGetValue(key,out var list))cells.Add(key,list=new());
        list.Add((x,z,port));
    }
    public IEnumerable<T> Near(double x,double z){
        HashSet<T> seen=null;
        for(int i=(int)Math.Floor(x-Reach)>>9;i<=(int)Math.Floor(x+Reach)>>9;i++)
        for(int j=(int)Math.Floor(z-Reach)>>9;j<=(int)Math.Floor(z+Reach)>>9;j++){
            if(!cells.TryGetValue((i,j),out var list))continue;
            foreach(var a in list)
                if(Math.Abs(x-a.x)<Reach && Math.Abs(z-a.z)<Reach && (seen??=new()).Add(a.port))
                    yield return a.port;
        }
    }
}
