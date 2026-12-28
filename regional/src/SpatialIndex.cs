using System;
using System.Collections.Generic;
using System.Linq;

namespace EarthTransport.Latvia;

// Built once on the server thread. Negative coordinates use arithmetic right shift
// (floor division). Query results preserve the original generator enumeration order.
public sealed class SpatialIndex<T>
{
    const int Shift=9;
    readonly T[] items;
    readonly Dictionary<(int,int),int[]> bins;
    readonly int[] wide;
    static long Cells(int a,int b,int c,int d) =>
        ((long)(c>>Shift)-(a>>Shift)+1)*((long)(d>>Shift)-(b>>Shift)+1);
    public SpatialIndex(IEnumerable<T> input,Func<T,(int x,int z,int x2,int z2)> bounds)
    {
        items=input.ToArray();
        var buckets=new Dictionary<(int,int),List<int>>();
        var longItems=new List<int>();
        for(int i=0;i<items.Length;i++){
            var (a,b,c,d)=bounds(items[i]);
            if(c<a || d<b)throw new ArgumentException("Invalid site rectangle");
            if(Cells(a,b,c,d)>256){longItems.Add(i);continue;}
            for(int x=a>>Shift;x<=c>>Shift;x++)
            for(int z=b>>Shift;z<=d>>Shift;z++){
                if(!buckets.TryGetValue((x,z),out var bucket))buckets[(x,z)]=bucket=new List<int>();
                bucket.Add(i);
            }
        }
        bins=buckets.ToDictionary(k=>k.Key,k=>k.Value.ToArray());
        wide=longItems.ToArray();
    }
    public IEnumerable<T> Candidates(int a,int b,int c,int d)
    {
        if(c<a || d<b)yield break;
        if(Cells(a,b,c,d)>Math.Max(64,bins.Count)){
            foreach(var item in items)yield return item;
            yield break;
        }
        if(a>>Shift==c>>Shift && b>>Shift==d>>Shift && wide.Length==0){
            if(bins.TryGetValue((a>>Shift,b>>Shift),out var bin))
                foreach(int i in bin)yield return items[i];
            yield break;
        }
        var merged=new HashSet<int>(wide);
        for(int x=a>>Shift;x<=c>>Shift;x++)
        for(int z=b>>Shift;z<=d>>Shift;z++)
            if(bins.TryGetValue((x,z),out var bin))merged.UnionWith(bin);
        foreach(int i in merged.OrderBy(i=>i))yield return items[i];
    }
}
