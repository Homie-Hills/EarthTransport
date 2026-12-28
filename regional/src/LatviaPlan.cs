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
#if WORLDPILOT
    public int side;
#endif
    public string uid,country,hub;
    public int sid;
    public int[] cell;
    public string name,kind,code,surface;
    public double[] build,coord;
    public string[] aliases;
    public bool axis,compact;
#if PRECISION
    public bool micro,vertical;
    public int northArm,southArm;
#endif
    public int length;
#if ADAPTIVE
    public double? meters;
    public string[] shared;
#endif
}
public sealed class Edge
{
    public int a,b,ns;
    public double[][] trace;
}
public sealed class Catalog
{
    public string revision;
    public string[] countries;
    public string[] prime;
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
#if PRECISION
    internal readonly Dictionary<string,StationLayout> YardPlans=new();
#endif
    public readonly SiteSpec[] Airports;
    readonly SpatialIndex<StationSpec> yards;
    readonly SpatialIndex<LinkSpec> sections;
    readonly SpatialIndex<SiteSpec> runways;
#if WORLDPILOT
    readonly List<SiteSpec> reserveEarly=new();
#endif
    internal readonly Action<string> Log;
#if ADAPTIVE
    public readonly int Scale;
    internal readonly HashSet<string> DeferredAirports=new();
    internal readonly Dictionary<string,Crossing[]> Structures=new();
#if CRITICAL
    internal readonly Dictionary<string,Crossing[]> ShortBridges=new();
#if RELIEF
    internal readonly HashSet<string> PilotLinks=new();
#if MAPPEDSTOPS
    internal readonly HashSet<string> SurveyedStops=new();
#endif
#endif
#endif
    internal readonly ConcurrentDictionary<string,int> RoofClearance=new();
    internal readonly Dictionary<string,int[]> SurveyLimits=new();
#endif
    public LatviaPlan(EarthGeometry geo,long seed,int cell,Action<string> log
#if ADAPTIVE
        ,int? airGradeMargin=null
#endif
    )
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
#if ADAPTIVE
        Scale=ScaleLayout.Denominator(geo);
#if WORLDPILOT
        if(Scale!=10)throw new InvalidDataException("This terrain preview requires Earth 1:10.");
#endif
        var spans=ScaleLayout.Apply(Data,Scale,Project);
#endif
        Stations=new StationSpec[Data.stations.Length];
        Airports=new SiteSpec[Data.airports.Length];
        for(int i=0;i<Stations.Length;i++)
        {
            var t=Data.stations[i];
            var (x,z)=Project(t.build);
            // Both virtual cell coordinates are unique. RnR serializes links by source cell and target axis.
            if(t.sid<=0)throw new InvalidDataException("Missing permanent rail ID");
            var s=new StationSpec { CellX=t.sid,CellZ=t.sid,X=(int)Math.Round(x),Z=(int)Math.Round(z),
                Name=t.name,Hash=unchecked((ulong)seed+0x9e3779b97f4a7c15UL*(ulong)t.sid),
                Side=t.sid%2==1 ? 1:-1,Kind=StationKind.Station,Rank=StationRank.Through,
                Decay=DecayState.Intact };
            Stations[i]=s;
            Stops.Add((s.CellX,s.CellZ),s);
#if MAPPEDSTOPS
            if(Scale==10 && Mountain.Pilot(t.sid) && t.kind is "station" or "halt" or "stop" or "yard")
                SurveyedStops.Add(s.Key);
#endif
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
#if ADAPTIVE
#if RELIEF
            if(Scale==10&&Mountain.Pilot(a.CellX)&&Mountain.Pilot(b.CellX))PilotLinks.Add(line.Key);
#endif
            if(spans.TryGetValue(e,out var parts)){
#if FIT
                if(Scale==10&&Mountain.Pilot(a.CellX)&&Mountain.Pilot(b.CellX))
                    foreach(var part in parts)part.International=true;
#endif
#if CRITICAL
                var hints=parts.Where(s=>s.International&&!s.Tunnel&&s.Length<5).ToArray();
                if(hints.Length>0)ShortBridges.Add(line.Key,hints);
                parts=parts.Where(s=>s.Length>=5).ToArray();
                if(parts.Length>0)
#endif
                Structures.Add(line.Key,parts);
            }
            if(Scale>=25)ScaleLayout.Reserve(this,a,b,ns);
#endif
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
#if PRECISION
            var t=Data.stations[i];
#if ADAPTIVE
            if(Scale>=25 && n==4 && SurveyLimits[s.Key].Min()<48){
                // Two native turnouts shorten the four long crossing approaches.
                t.micro=true;t.vertical=false;t.northArm=-1;t.southArm=1;
            }
            if(Scale>=25 && n==2 && !t.micro && SurveyLimits[s.Key].Min()<24 && t.name!="Kaunas"){
                s.Kind=StationKind.Halt;s.Rank=StationRank.Halt;
            }
#endif
#if CENTRAL
            // At Skalité the terrain survey can move both platforms toward
            // each other. Use the native 24-block halt throats at both ends
            // to leave enough track for the climb and the offset curve.
            if(t.uid=="SK/n293895539"||t.uid=="PL/n2123554082"){
                s.Kind=StationKind.Halt;s.Rank=StationRank.Halt;
            }
            if(t.uid=="PL/n3298971170"
#if ADAPTIVE
                && Scale<=10
#endif
            )YardPlans.Add(s.Key,Yards.ThroughDepot(s,west,east));
            else
#endif
            if(t.micro)YardPlans.Add(s.Key,Yards.Create(t,s,west,east,n));
#endif
        }
#if CENTRAL
        using var surveyStream=typeof(LatviaPlan).Assembly.GetManifestResourceStream("central-surveys.json");
        using var surveyText=new StreamReader(surveyStream);
        var surveys=JsonConvert.DeserializeObject<Dictionary<string,Dictionary<string,int>>>(surveyText.ReadToEnd());
#endif
#if RELIEF
        foreach(var line in Lines)if(PilotLinks.Contains(line.Key))Relief.Reserve(this,line);
#endif
        for(int i=0;i<Airports.Length;i++)
        {
            var t=Data.airports[i];
            var (x,z)=Project(t.build);
            bool big=t.kind=="large_airport"||t.kind=="medium_airport";
            if(t.sid<=0 || t.cell?.Length!=2)throw new InvalidDataException("Missing permanent airfield key");
            int cx=t.cell[0],cz=t.cell[1];
            var s=new SiteSpec { CellX=cx,CellZ=cz,CenterX=(int)Math.Round(x),CenterZ=(int)Math.Round(z),
                Seed=seed^(0x45565241L+(t.sid-1)*1000003L),AxisX=t.axis,Side=1,PlannedLength=t.length,
                Width=big?28:20,Size=big?SiteSize.Medium:SiteSize.Field,Epoch=Epoch.Modern,
                Surface=big||IsPaved(t.surface)?Surface.Concrete:Surface.Grass,Condition=0 };
#if CENTRAL
            // Retain the original map coordinates and permanent cell key.
            // Both /etfind and the atlas use the native surveyed location.
            if(t.code!=null && surveys.TryGetValue(t.code,out var move)){
                s.CenterX+=move["x"];s.CenterZ+=move["z"];s.Side=move["side"];
                var loc=geo.ToGeo(s.CenterX,s.CenterZ);
                t.build=new[]{(double)loc.Lon,(double)loc.Lat};
            }
#endif
            Airports[i]=s;
#if WORLDPILOT
            if(t.sid>=9000000){
                if(t.side==-1)s.Side=-1;
                reserveEarly.Add(s);
            }
#endif
            Fields.Add((cx,cz),s);
        }
#if ADAPTIVE
        int gradeMargin=airGradeMargin??new SiteParams().GradeMargin;
        AirportScale.Apply(this,geo,Scale,gradeMargin);
        if(Scale!=10)Data.revision+="-air"+gradeMargin;
        Log($"1:{Scale} Earth geometry, {Structures.Count} sections with mapped structures, {DeferredAirports.Count} airfields deferred");
#endif
#if PRECISION
        yards=new(Stations,t=>YardPlans.ContainsKey(t.Key)?(t.X-64,t.Z-64,t.X+65,t.Z+65):Bounds(t.Footprint));
#else
        yards=new(Stations,t=>Bounds(t.Footprint));
#endif
        sections=new(Lines,t=>Bounds(t.Corridor(0)));
        runways=new(Airports
#if ADAPTIVE
            .Where(t=>!DeferredAirports.Contains(t.Key)).ToArray()
#endif
            ,t=>{var b=t.LevelRect;return (b.X0,b.Z0,b.X1,b.Z1);});
    }
    static (int,int,int,int) Bounds(Rect r)=>(r.X1,r.Z1,r.X2,r.Z2);
    public IEnumerable<StationSpec> NearStops(Rect b)=>
        yards.Candidates(b.X1,b.Z1,b.X2,b.Z2).Where(s=>b.Intersects(s.Footprint));
    public IEnumerable<LinkSpec> NearLinks(Rect b,int margin){
        var scan=b.Grow(Math.Max(margin,0));
        return sections.Candidates(scan.X1,scan.Z1,scan.X2,scan.Z2).Where(l=>l.Corridor(margin).Intersects(b));
    }
    public IEnumerable<SiteSpec> NearFields(RectI b)=>
        runways.Candidates(b.X0,b.Z0,b.X1,b.Z1).Where(s=>b.Intersects(s.LevelRect));
    static bool IsPaved(string surface)
    {
        var s=surface?.ToLowerInvariant()??"";
        return s.Contains("asp")||s.Contains("con")||s.Contains("pav");
    }
    public static void Install(Harmony h)
    {
#if CENTRAL
        h.Patch(AccessTools.Method(typeof(Track),"Place"),postfix:new HarmonyMethod(typeof(LatviaPlan),nameof(PersistRail)));
#endif
#if PRECISION
        Yards.Install(h);
#endif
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
#if ADAPTIVE
        Crossing.Install(h);
        AirportScale.Install(h);
        ScaleLayout.Install(h);
#if WORLDPILOT
        Mountain.Install(h);
#if AUTOMATIC
        Coastal.Install(h);
#if HIGHLANDS
        Highlands.Install(h);
#endif
#endif
#endif
#endif
    }
#if CENTRAL
    // Vanilla chunk generation can finish saving a column while the native
    // station builder is still laying rails. Mark the column again on the
    // server thread after placement and once the block entity has settled.
    static void PersistRail(Vintagestory.API.Server.ICoreServerAPI sapi,BlockPos pos,rustandrailroads2.BEPlatform __result)
    {
        var plan=Current;
        if(plan==null||__result==null)return;
        var at=pos.Copy();
        void Save(){
            if(Current!=plan)return;
            var accessor=sapi.World.BlockAccessor;
            if(accessor.GetChunkAtBlockPos(at) is not {} chunk || accessor.GetBlockEntity(at)!=__result)return;
            chunk.MarkModified();
            __result.MarkDirty();
        }
        Save();
        sapi.Event.RegisterCallback(_=>Save(),2500);
    }
#endif
    // Capture the actual two portal cells. The native terrain survey can shift either station.
    static void Capture(string key,BlockPos pa,BlockPos pb,LineBuild.Options o)
    {
        var p=Current;
        if(p!=null && key!=null && p.Tracks.ContainsKey(key))
        {
            p.Jobs[(pa.X,pa.Z,pb.X,pb.Z)]=key;
#if ADAPTIVE
            p.RoofClearance[key]=rustandrailroads2.TrackGauges.Server(o.Gauge).TunnelHeight+3;
#endif
            if ((o.Mode==RouteMode.East ? pb.X-pa.X : pb.Z-pa.Z)<140){
                o.MarginAlong=Math.Max(80,o.MarginAlong);
                o.PlainMarginAlong=Math.Max(80,o.PlainMarginAlong);
            }
        }
    }
    static bool AirAt(int cx,int cz,ref SiteSpec __result)
    {
        var p=Current;if(p==null)return true;
        p.Fields.TryGetValue((cx,cz),out __result);
#if ADAPTIVE
        if(__result!=null && p.DeferredAirports.Contains(__result.Key))__result=null;
#endif
        return false;
    }
    static bool AirArea(RectI area,int pad,ref IEnumerable<SiteSpec> __result
#if WORLDPILOT
        ,SiteParams __3
#endif
    )
    {
        var p=Current;if(p==null)return true;
        var box=area.Grow(pad);
        __result=p.NearFields(box);
#if WORLDPILOT
        // Match VP Airfields' circular reservation's bounding square in Decide.
        // Discover the site on the first region it guards. Never clear its
        // existing-terrain, story, shared-claim or foreign-block protections.
        if(pad==160){
            __result=__result.Concat(p.reserveEarly.Where(s=>{
                if(p.DeferredAirports.Contains(s.Key))return false;
                s.ReserveCenter(out int x,out int z);
                int r=s.ReserveRadius(__3)+pad;
                return area.Intersects(new RectI(x-r,z-r,x+r+1,z+r+1));
            })).Distinct();
        }
#endif
        return false;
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
        __result=p.NearStops(box);return false;
    }
    static bool LineArea(Rect area,GridParams p,ref IEnumerable<LinkSpec> __result)
    {
        var plan=Current;if(plan==null)return true;
        __result=plan.NearLinks(area,p.CorridorMargin);return false;
    }
    static bool Direction(System.Reflection.MethodBase __originalMethod,StationSpec s,ref LinkSpec __result)
    {
        var p=Current;if(p==null)return true;
        p.Exits.TryGetValue((s?.Key,__originalMethod.Name),out __result);return false;
    }
}





