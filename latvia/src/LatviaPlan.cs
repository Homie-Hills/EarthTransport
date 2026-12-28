using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Collections.Concurrent;
using rnrworldgen.Game;
using Vintagestory.API.MathTools;
using EarthMap.Core;
using rnrworldgen.Logic;
using VpAirfields.Logic;
using HarmonyLib;
using Newtonsoft.Json;
using P=(double X,double Z);

namespace EarthTransport.Latvia;

public sealed class Site
{
    public string name,kind,code,surface;
    public double[] build,coord;
    public string[] aliases;
    public bool axis,compact;
    public int length;
}
public sealed class Edge
{
    public int a,b,ns;
    public double[][] trace;
}
public sealed class Catalog
{
    public Site[] stations,airports;
    public Edge[] links;
    public static Catalog Read()
    {
        using var stream=typeof(Catalog).Assembly.GetManifestResourceStream("latvia.json");
        using var reader=new StreamReader(stream);
        return JsonConvert.DeserializeObject<Catalog>(reader.ReadToEnd());
    }
}
public sealed class LatviaPlan
{
    internal static volatile LatviaPlan Current;
    public readonly Catalog Data=Catalog.Read();
    public readonly Dictionary<(int,int),SiteSpec> Fields=new();
    public readonly Dictionary<(int,int),StationSpec> Stops=new();
    public readonly Dictionary<(string,string),LinkSpec> Exits=new();
    public readonly Dictionary<string,P[]> Tracks=new();
    internal readonly ConcurrentDictionary<(int,int,int,int),string> Jobs=new();
    public readonly List<LinkSpec> Lines=new();
    public readonly StationSpec[] Stations;
    public readonly SiteSpec[] Airports;
    internal readonly Action<string> Log;
    public LatviaPlan(EarthGeometry geo,long seed,int cell,Action<string> log)
    {
        Log=log;
        P Project(double[] pt)
        {
            geo.FromGeo(pt[1],pt[0],out double x,out double z);
            var back=geo.ToGeo(x,z);
            if(back.InGutter||Math.Abs(back.Lat-pt[1])>1e-6||Math.Abs(back.Lon-pt[0])>1e-6)
                throw new InvalidDataException("Invalid Earth projection");
            return (x,z);
        }
        Stations=new StationSpec[Data.stations.Length];
        Airports=new SiteSpec[Data.airports.Length];
        for(int i=0;i<Stations.Length;i++)
        {
            var t=Data.stations[i];
            var (x,z)=Project(t.build);
            // Both virtual cell coordinates are unique. RnR serializes links by source cell and target axis.
            var s=new StationSpec { CellX=i+1,CellZ=i+1,X=(int)Math.Round(x),Z=(int)Math.Round(z),
                Name=t.name,Hash=unchecked((ulong)seed+0x9e3779b97f4a7c15UL*(ulong)(i+1)),
                Side=i%2==0 ? 1:-1,Kind=StationKind.Station,Rank=StationRank.Through,
                Decay=DecayState.Intact };
            Stations[i]=s;
            Stops.Add((s.CellX,s.CellZ),s);
        }
        foreach(var e in Data.links)
        {
            var a=Stations[e.a];var b=Stations[e.b];
            bool ns=e.ns==1;
            var line=new LinkSpec { From=a,To=b,NS=ns,Rank=LineRank.Trunk,Hash=a.Hash^(b.Hash>>1) };
            if(ns){a.HasSouth=true;b.HasNorth=true;}
            Exits.Add((a.Key,ns?"SouthLink":"EastLink"),line);
            Exits.Add((b.Key,ns?"NorthLink":"WestLink"),line);
            Lines.Add(line);
            Tracks.Add(line.Key,e.trace.Select(Project).ToArray());
        }
        for(int i=0;i<Stations.Length;i++)
        {
            var s=Stations[i];
            bool west=Exits.ContainsKey((s.Key,"WestLink")),east=Exits.ContainsKey((s.Key,"EastLink"));
            int n=(west?1:0)+(east?1:0)+(s.HasNorth?1:0)+(s.HasSouth?1:0);
            if(!west&&!east&&(s.HasNorth||s.HasSouth))
            {
                s.Rot=1;
                s.JunctionN=s.JunctionS=false;
            }
            if(n>=3)
            {
                s.Rank=StationRank.Junction;
                if(s.HasNorth && s.HasSouth)
                {
                    s.LayoutCode="kreuzung";
                    s.LayoutArgs=StationLayout.CrossingArgs(false);
                    if(Data.stations[i].compact){
                        var values=StationLayout.ParseArgs(s.LayoutArgs);
                        values["length"]=0;
                        s.LayoutArgs=StationLayout.FormatArgs(values);
                    }
                }
            }
            else if(n==2 && (s.Rot==1 || (west&&east)) && Data.stations[i].kind=="loop")
            {
                s.Kind=StationKind.Halt;s.Rank=StationRank.Halt;
            }
        }
        for(int i=0;i<Airports.Length;i++)
        {
            var t=Data.airports[i];
            var (x,z)=Project(t.build);
            bool big=t.kind=="large_airport"||t.kind=="medium_airport";
            int cx=SiteGrid.CellOf((int)x,cell),cz=SiteGrid.CellOf((int)z,cell);
            // Nearby fields may share a native grid square. Enumeration uses actual rectangles.
            while(Fields.ContainsKey((cx,cz))) cx+=10000;
            var s=new SiteSpec { CellX=cx,CellZ=cz,CenterX=(int)Math.Round(x),CenterZ=(int)Math.Round(z),
                Seed=seed^(0x45565241L+i*1000003L),AxisX=t.axis,Side=1,PlannedLength=t.length,
                Width=big?28:20,Size=big?SiteSize.Medium:SiteSize.Field,Epoch=Epoch.Modern,
                Surface=big||IsPaved(t.surface)?Surface.Concrete:Surface.Grass,Condition=0 };
            Airports[i]=s;
            Fields.Add((cx,cz),s);
        }
    }
    static bool IsPaved(string surface)
    {
        var s=surface?.ToLowerInvariant()??"";
        return s.Contains("asp")||s.Contains("con")||s.Contains("pav");
    }
    public static void Install(Harmony h)
    {
        void Hook(Type t,string target,string method)=>h.Patch(AccessTools.Method(t,target),prefix:new HarmonyMethod(typeof(LatviaPlan),method));
        Hook(typeof(SiteGrid),"SiteAt",nameof(AirAt));
        Hook(typeof(SiteGrid),"SitesTouching",nameof(AirArea));
        Hook(typeof(NetworkGrid),"StationAt",nameof(StationAt));
        Hook(typeof(NetworkGrid),"StationsTouching",nameof(StationArea));
        Hook(typeof(NetworkGrid),"LinksTouching",nameof(LineArea));
        foreach(string d in new[]{"East","West","North","South"}) Hook(typeof(NetworkGrid),d+"Link",nameof(Direction));
        h.Patch(typeof(LineBuild).GetConstructors().Single(),postfix:new HarmonyMethod(typeof(LatviaPlan),nameof(Capture)));
        var route=typeof(RoutePlanner).GetMethods().Single(m=>m.Name=="Plan"&&m.GetParameters().Length==7);
        h.Patch(route,prefix:new HarmonyMethod(typeof(Guide),nameof(Guide.Follow)));
    }
    // Capture the actual two portal cells. The native terrain survey can shift either station.
    static void Capture(string key,BlockPos pa,BlockPos pb,LineBuild.Options o)
    {
        var p=Current;
        if(p!=null && key!=null && p.Tracks.ContainsKey(key))
        {
            p.Jobs[(pa.X,pa.Z,pb.X,pb.Z)]=key;
            if ((o.Mode==RouteMode.East ? pb.X-pa.X : pb.Z-pa.Z)<140){
                o.MarginAlong=Math.Max(80,o.MarginAlong);
                o.PlainMarginAlong=Math.Max(80,o.PlainMarginAlong);
            }
        }
    }
    static bool AirAt(int cx,int cz,ref SiteSpec __result)
    {
        var p=Current;if(p==null)return true;
        p.Fields.TryGetValue((cx,cz),out __result);return false;
    }
    static bool AirArea(RectI area,int pad,ref IEnumerable<SiteSpec> __result)
    {
        var p=Current;if(p==null)return true;
        var box=area.Grow(pad);
        __result=p.Airports.Where(a=>box.Intersects(a.LevelRect));return false;
    }
    static bool StationAt(int cx,int cz,ref StationSpec __result)
    {
        var p=Current;if(p==null)return true;
        p.Stops.TryGetValue((cx,cz),out __result);return false;
    }
    static bool StationArea(Rect area,int margin,ref IEnumerable<StationSpec> __result)
    {
        var p=Current;if(p==null)return true;
        var box=area.Grow(margin);
        __result=p.Stations.Where(s=>Math.Abs((long)s.X-box.X1)<box.Width+200L && Math.Abs((long)s.Z-box.Z1)<box.Depth+200L && box.Intersects(s.Footprint));return false;
    }
    static bool LineArea(Rect area,GridParams p,ref IEnumerable<LinkSpec> __result)
    {
        var plan=Current;if(plan==null)return true;
        __result=plan.Lines.Where(l=>l.Corridor(p.CorridorMargin).Intersects(area));return false;
    }
    static bool Direction(System.Reflection.MethodBase __originalMethod,StationSpec s,ref LinkSpec __result)
    {
        var p=Current;if(p==null)return true;
        p.Exits.TryGetValue((s?.Key,__originalMethod.Name),out __result);return false;
    }
}





