using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using EarthTransport.Latvia;

static class WorldIndexTests
{
    public static void Run(){
        var index=new PortIndex<string>();
        var points=new List<(int x,int z,string id)>();
        var folder=Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,"../../../../data"));
        foreach(string dir in new[]{"","baltic","world"}){
            using var file=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(folder,dir,"ports.json")));
            foreach(var p in file.RootElement.GetProperty("ports").EnumerateArray()){
                string id=p.GetProperty("id").GetString();
                foreach(var a in p.GetProperty("candidates").EnumerateArray()){
                    // Representative projected positions. The game supplies its own geometry.
                    int x=(int)Math.Round((180+a.GetProperty("lon").GetDouble())*11133.2);
                    int z=(int)Math.Round((90-a.GetProperty("lat").GetDouble())*11132.6);
                    index.Add(x,z,id);
                    points.Add((x,z,id));
                }
            }
        }
        foreach(var p in points)
            if(!index.Near(p.x,p.z).Contains(p.id))throw new Exception("Lost anchor "+p.id);
        var rng=new Random(715191);
        for(int i=0;i<500;i++){
            var p=points[rng.Next(points.Count)];
            double x=p.x+rng.Next(-320,321),z=p.z+rng.Next(-320,321)+.125;
            var slow=new HashSet<string>();
            foreach(var a in points)
                if(Math.Abs(x-a.x)<320 && Math.Abs(z-a.z)<320)slow.Add(a.id);
            var fast=index.Near(x,z).ToList();
            if(slow.Count!=fast.Count || !slow.SetEquals(fast))throw new Exception("Changed proximity scan");
        }
        index.Add(-512,512,"edge");index.Add(-512,512,"edge");
        if(index.Near(-192,512).Any()||index.Near(-192.01,512).Single()!="edge")
            throw new Exception("Edge or duplicate trigger");
        Console.WriteLine($"{points.Count} survey anchors and 500 comparisons against full scans passed.");
    }
}
