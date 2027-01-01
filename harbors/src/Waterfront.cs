using System;
using System.Collections.Generic;
using System.Linq;

namespace EarthTransport.Latvia;

// For a solitary WPI point with no mapped alternate, follow a broad strip
// of actual water into a neighbouring, overlapping survey. No extra sites
// on dry ground or in the middle of an ocean. Keep the original anchor.
internal static class Waterfront
{
    public static IEnumerable<(int x,int z)> Next(int[,] h){
        int n=h.GetLength(0);
        var choices=new List<(int score,int x,int z)>();
        foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)}){
            int wet=0,deep=0;
            for(int i=0;i<24;i+=2)
            for(int j=0;j<n;j+=2){
                int x=dx==0?j:dx<0?i:n-i-1;
                int z=dz==0?j:dz<0?i:n-i-1;
                if(h[x,z]>0)wet++;
                if(h[x,z]>=Berth.Depth)deep++;
            }
            if(wet>=120)choices.Add((wet+deep*4,dx*192,dz*192));
        }
        return choices.OrderByDescending(v=>v.score).Take(2).Select(v=>(v.x,v.z));
    }
}
