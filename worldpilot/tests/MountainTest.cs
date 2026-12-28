using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using EarthTransport.Latvia;
using rnrworldgen.Logic;
using Pair = EarthTransport.Latvia.Mountain.Approach;

namespace EarthTransport.Latvia
{
    // Minimum catalogue surface for a server-free test of the real source.
    internal sealed class LatviaPlan
    {
        public static LatviaPlan Current=new();
        public int Scale=10;
        public HashSet<string> SurveyedStops=new();
        public IEnumerable<StationSpec> NearStops(Rect area)=>Stops.Values;
        public Dictionary<(int,int),StationSpec> Stops=new();
        public Dictionary<(string,string),LinkSpec> Exits=new();
        public Dictionary<string,Crossing[]> Structures=new();
        public Dictionary<string,(double X,double Z)[]> Tracks=new();
        public void Log(string message)=>Console.WriteLine(message);
    }
}

static class MountainTest
{
    static void Main(string[] paths)
    {
        AppDomain.CurrentDomain.AssemblyResolve+=(_,args)=>{
            foreach(var path in paths){
                string file=Path.Combine(path,new AssemblyName(args.Name).Name+".dll");
                if(File.Exists(file))return Assembly.LoadFrom(file);
            }
            return null;
        };
        Check();
#if AUTOMATIC
        HighlandsTest.Run();
#if ORIGIN
        VegetationTest.Run();
#endif
#endif
    }
    static void Require(bool ok,string what)
    {
        if(!ok)throw new InvalidOperationException(what);
    }
    static void Check()
    {
        int y(int level,params Pair[] approaches)=>Mountain.Balance(level,110,1024,0,new(approaches));
        var rp=new RouteParams();
        int rise=Mountain.Rise(130,rp);
        Require(rise==2 && Mountain.Rise(40,rp)==0,"native grade and flat leads");
        Require(!Mountain.Pilot(3000049) && Mountain.Pilot(8000001) &&
            Mountain.Pilot(8999999) && !Mountain.Pilot(9000000),"pilot scope");
        var site=new StationSpec{X=400,Z=400,Side=1,Kind=StationKind.Station,Rank=StationRank.Through};
        var rect=site.Footprint;
        var field=new HeightField(rect);
        for(int x=rect.X1;x<rect.X2;x++)for(int z=rect.Z1;z<rect.Z2;z++){
            int bed=x==site.X?180:135;
            field.Set(x,z,bed,bed);
        }
        int predicted=Mountain.Estimate(site,field,null,null,110);
        Require(predicted==136 && Mountain.Estimate(site,null,null,null,110)==0,"footprint median and missing data");
        int low=y(121,new Pair(predicted,rise,false),new Pair(120,4,false));
        int high=y(136,new Pair(low,rise,true),new Pair(128,3,false));
        Require(low==128 && high==130,"ascending approach");
        Require(y(136,new Pair(121,rise,false))==high && y(121,new Pair(high,rise,true))==low,"reverse order");
        Require(y(121,new Pair(123,rise,false))==121,"level or mild approach");
        Require(y(124,new Pair(120,4,true),new Pair(138,2,false))==124,"protected existing approach");
        Require(Mountain.Balance(111,110,384,3,new(){new(114,5,false)})==114,"viaduct deck");
        Require(Mountain.Balance(111,110,384,3,new(){new(110,2,true)})==112,"constrained deck");
        Require(Mountain.Balance(115,114,384,0,new(){new(110,1,true)})==114,"water floor");
        Require(Mountain.Balance(372,110,384,8,new())==375,"headroom");
        int count=0;
        for(int difference=0;difference<=32;difference++)for(int run=64;run<=640;run+=8){
            int cap=Mountain.Rise(run,rp);
            int a=y(130,new Pair(130+difference,cap,false));
            int b=y(130+difference,new Pair(a,cap,true));
            Require(a>=130 && a<=138 && b<=130+difference && b>=122+difference,"cut/fill limit");
            if(difference<=cap+16)Require(Math.Abs(a-b)<=cap,"feasible pair");
            if(difference<=cap)Require(a==130 && b==130+difference,"no unnecessary grade changes");
            count++;
        }
        Console.WriteLine($"Mountain checks passed: {count} slope cases, footprint median, deck and branch constraints.");
    }
}
