using EarthTransport.Latvia;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Text.Json;
using Item=(int x,int z,int u,int v);

class Scale {
    static bool Touch(Item box,Item b)=>box.x<=b.u&&box.z<=b.v&&b.x<=box.u&&b.z<=box.v;
    public static void Main(){
        var rng=new Random(715191);
        var items=new List<Item>();
        for(int i=0;i<150000;i++){
            int x=rng.Next(-250000,250000),z=rng.Next(-180000,180000);
            items.Add((x,z,x+rng.Next(1,1150),z+rng.Next(1,800)));
        }
        items.Add((-500000,-500000,500000,500000));
        items.Add((-512,-512,512,512));
        var t=Stopwatch.StartNew();
        var index=new SpatialIndex<Item>(items,s=>s);
        double buildMs=t.Elapsed.TotalMilliseconds;
        var queries=new List<Item>{(-512,-512,0,0),(511,511,513,513),(-250000,-180000,250000,180000)};
        for(int i=0;i<10000;i++){
            var a=items[rng.Next(150000)];
            queries.Add((a.x-256,a.z-256,a.x+256,a.z+256));
        }
        int checks=0;
        foreach(var q in queries.Take(303)){
            var hit=index.Candidates(q.x,q.z,q.u,q.v).Where(a=>Touch(a,q));
            if(!items.Where(a=>Touch(a,q)).SequenceEqual(hit))throw new Exception("Mismatch at "+q);
            checks++;
        }
        t.Restart();
        long tested=0,found=0;
        foreach(var q in queries.Skip(3)){
            foreach(var s in index.Candidates(q.x,q.z,q.u,q.v)){
                tested++;if(Touch(s,q))found++;
            }
        }
        var elapsedMs=t.Elapsed.TotalMilliseconds;
        Console.WriteLine(JsonSerializer.Serialize(new{objects=items.Count,checks,queries=10000,tested,found,buildMs,elapsedMs}));
    }
}
