using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using EarthTransport.Latvia;
using EarthMap;
using rnrworldgen.Logic;
using VpAirfields.Logic;
using Vintagestory.API.MathTools;
using rnrworldgen.Game;
using rustandrailroads2;

// Only installed by VS Lab. The play mod cannot enroll a legacy world.
public class RegionalProbe:ModSystem {
    public override double ExecuteOrder()=>1.48;
    public static void ConnectExits(ICoreServerAPI api,LatviaPlan plan,RailWorldgenSystem rail,RailRoutingSystem routing,Action next){
#if PRECISION
        // Recover intentionally capped freight stops in an earlier lab copy.
        // Only use the generator's own record of names removed at buffer stops.
        if(File.Exists(Path.Combine(api.GetOrCreateDataPath("FullCheck"),"unplayed-lab-copy"))){
            var freight=new Queue<rnrworldgen.Game.SiteRecord>();
            for(int i=0;i<plan.Stations.Length;i++){
                if(!plan.Data.stations[i].uid.Contains("/branch-"))continue;
                var rec=rail.Registry.Get(plan.Stations[i].Key);
                if(rec?.State==rnrworldgen.Game.SiteState.Placed && !rec.PlayerEdited && rec.Unnamed?.Count>0)
                    freight.Enqueue(rec);
            }
            if(freight.Count>0){
                int attempts=0;long token=0;
                token=api.Event.RegisterGameTickListener(_=>{
                    var st=freight.Peek();
                    var pos=new BlockPos(st.X,st.Y,st.Z,0);
                    if(++attempts==1){api.WorldManager.LoadChunkColumn(st.X/32,st.Z/32,true);return;}
                    if(api.World.BlockAccessor.GetBlockEntity(pos) is BEPlatform){
                        StationJob.NameDeadEnds(rail,st,pos,true);
                        if(st.Unnamed.Count==0){
                            api.Logger.Notification("[LVFull] Restored freight name "+st.Key);
                            freight.Dequeue();attempts=0;
                        }
                    }
                    if(attempts>=80 || freight.Count==0){
                        api.Event.UnregisterGameTickListener(token);
                        if(freight.Count==0)ConnectExits(api,plan,rail,routing,next);
                        else next();
                    }
                },200);
                return;
            }
        }
#endif
        var work=new Queue<(rnrworldgen.Game.SiteRecord yard,BlockPos a,BlockPos b)>();
        foreach(var edge in plan.Data.links){
            bool valgaEast=plan.Data.stations[edge.a].name=="Valga" && edge.ns==0;
            if(!valgaEast && plan.Data.stations[edge.a].country==plan.Data.stations[edge.b].country)continue;
            foreach(int i in new[]{edge.a,edge.b}){
                if(plan.Data.stations[i].kind!="border" && !(valgaEast && i==edge.a))continue;
                if(rail.Registry.Get(plan.Lines[Array.IndexOf(plan.Data.links,edge)].Key)?.State!=rnrworldgen.Game.SiteState.Placed)continue;
                var yard=rail.Registry.Get(plan.Stations[i].Key);
                if(yard==null||yard.PlayerEdited||yard.State!=rnrworldgen.Game.SiteState.Placed)continue;
                var coords=i==edge.a?(edge.ns==1?yard.PortalS:yard.PortalE):(edge.ns==1?yard.PortalN:yard.PortalW);
                if(coords==null)continue;
                var a=Track.Pos(coords);
                var spec=rail.StationOf(yard.Key);
                spec=spec.MovedBy(yard.X-spec.X,yard.Z-spec.Z);
                var layout=spec.Layout;
                var anchors=layout.Nodes.Select(n=>Track.AtFrame(spec,n,yard.Y)).ToList();
                foreach(var (left,right) in layout.Links){
                    if(!anchors[left].Equals(a)&&!anchors[right].Equals(a))continue;
                    var b=anchors[left].Equals(a)?anchors[right]:anchors[left];
                    if(routing.Graph.Get(a)?.EdgeTo(b)!=null && routing.Graph.Get(b)?.EdgeTo(a)!=null)continue;
                    work.Enqueue((yard,a,b));
                }
            }
        }
        api.Logger.Notification("[LVFull] Missing internal border links "+work.Count);
        int ticks=0;long listener=0;
        listener=api.Event.RegisterGameTickListener(_=>{
            if(work.Count==0){api.Event.UnregisterGameTickListener(listener);next();return;}
            var (yard,a,b)=work.Peek();
            if(++ticks==1){
                foreach(var x in new[]{a,b})api.WorldManager.LoadChunkColumn(x.X/32,x.Z/32,true);
                return;
            }
            if(ticks<15)return;
            var ba=api.World.BlockAccessor;
            if(ba.GetBlockEntity(a) is BEPlatform first && ba.GetBlockEntity(b) is BEPlatform second &&
                !yard.PlayerEdited && first.Gauge==second.Gauge){
                // Untrim alone returns early if the line already placed its portal.
                // Restore only an exact pair of the generator's own yard layout.
                StationJob.Untrim(rail,yard,a);
                bool linked=Track.Link(api,a,b);
                first.MarkDirty();second.MarkDirty();
                api.Logger.Notification($"[LVFull] Restored interior {a} to {b}: {linked}");
            }else if(ticks<100)return;
            work.Dequeue();ticks=0;
        },200);
    }
    public override void StartServerSide(ICoreServerAPI server){
        var dir=server.GetOrCreateDataPath("FullCheck");
        server.Event.ServerRunPhase(EnumServerRunPhase.WorldReady,()=>{
            var file=Path.Combine(dir,"fields.json");
            if(!File.Exists(file)||!File.Exists(Path.Combine(dir,"verify")))return;
            var samples=new List<(int i,int x,int y,int z)>();
            foreach(var r in JObject.Parse(File.ReadAllText(file))["sites"]){
                if((string)r["state"]!="Placed")continue;
                int count=(int)r["length"];
                for(int u=-count/2+4;u<count/2-4;u++){
                    bool axis=(bool)r["AxisX"];
                    samples.Add(((int)r["i"],(int)r["x"]+(axis?u:0),(int)r["y"],(int)r["z"]+(axis?0:u)));
                }
            }
            var materials=new Dictionary<int,Dictionary<string,int>>();
            foreach(var group in samples.GroupBy(t=>(cx:t.x/32,cz:t.z/32))){
                var chunks=server.WorldManager.BlockingLoadChunkColumn(group.Key.cx,group.Key.cz);
                try{
                    foreach(var pt in group){
                        int idx=((pt.y%32)*32+pt.z%32)*32+pt.x%32;
                        var ch=chunks?.ElementAtOrDefault(pt.y/32);
                        var mat=ch==null?"missing":server.World.GetBlock(ch.UnpackAndReadBlock(idx,BlockLayersAccess.Solid)).Code.ToString();
                        if(!materials.TryGetValue(pt.i,out var row))materials[pt.i]=row=new Dictionary<string,int>();
                        row[mat]=row.GetValueOrDefault(mat)+1;
                    }
                }finally{if(chunks!=null)foreach(var ch in chunks)ch?.Dispose();}
            }
            File.WriteAllText(Path.Combine(dir,"runways.json"),JsonConvert.SerializeObject(new{samples=samples.Count,materials}));
        });
        var earth=server.ModLoader.GetModSystem<EarthMapSystem>();
        earth.ParamsReady+=p=>{
            var save=server.WorldManager.SaveGame;
#if BALTIC
#if CENTRAL
            const string parent="0306b39feca779ae5507d2d1a6f1aad929d8ce77ab2058854bdf988f86ff6b35";
#elif EUROPE
            const string parent="a6da2db19254e9fc1ed75f51db250035266b67c0a88fab65bdff365f0446ecdc";
#elif MAPPED
            const string parent="253aaa3c6d44e48deacd4e88a1f31a0a66fd2c465be8dd554f34d6d1d7cf1217";
#else
            const string parent="07bbbf90bcc943df2e2a4d0145fc6908a4facc0a23250f666205969c793b65c9";
#endif
            if(!File.Exists(Path.Combine(dir,"unplayed-lab-copy")) ||
                !(File.Exists(Path.Combine(dir,"add-border"))||File.Exists(Path.Combine(dir,"apply-surveys"))) ||
                System.Text.Encoding.UTF8.GetString(save.GetData("earthtransport.regional.v1")??Array.Empty<byte>())!=parent)return;
#else
            if(!File.Exists(Path.Combine(dir,"unplayed-lab-copy")) ||
                save.GetData("earthtransport.regional.v1")!=null ||
                save.GetData("earthtransport.latvia.v2")==null)return;
#endif
            var doc=Catalog.Read();
            save.StoreData("earthtransport.regional.v1",System.Text.Encoding.UTF8.GetBytes(doc.revision));
        };
        server.Event.ServerRunPhase(EnumServerRunPhase.RunGame,()=>{
            var plan=server.ModLoader.GetModSystem<LatviaSystem>().Plan;
            if(plan==null)return;
            if(File.Exists(Path.Combine(dir,"add-border")) && File.Exists(Path.Combine(dir,"unplayed-lab-copy"))){
                var rail=server.ModLoader.GetModSystem<rnrworldgen.Game.RailWorldgenSystem>();
                var size=server.WorldManager.RegionSize;
#if BALTIC
                foreach(var crossing in plan.Lines.Where(l=>l.From.Name=="Valga" ||
#if EUROPE
                    (l.From.CellX==2000175 && l.To.CellX>=3000000) ||
#endif
                    (l.From.CellX<1000000 && l.To.CellX>=2000000) ||
                    (l.To.CellX<1000000 && l.From.CellX>=2000000))){
                var target=crossing.From.CellX>crossing.To.CellX?crossing.From:crossing.To;
                // These rotated Latvia termini saved the physical south stub in PortalE.
                // The new through line also needs the native south-direction alias.
                if(crossing.NS && crossing.From.Rot==1 && (crossing.From.CellX==209 || crossing.From.CellX==210 || crossing.From.CellX==2000175)){
                    var end=rail.Registry.Get(crossing.From.Key);
                    if(end!=null && !end.PlayerEdited && end.State==rnrworldgen.Game.SiteState.Placed &&
                       end.PortalS==null && end.PortalN!=null && end.PortalW!=null && end.PortalE!=null &&
                       end.PortalN.SequenceEqual(end.PortalW) && end.PortalN[0]==end.PortalE[0] &&
                       end.PortalN[2]<end.PortalE[2]){
                        end.PortalS=end.PortalE.ToArray();
                        server.Logger.Notification("[LVFull] Matched rotated south portal "+end.Name);
                    }
                }
#else
                var crossing=plan.Lines.Single(l=>l.To.Name=="Valga");
                var target=crossing.To;
#endif
                foreach(var s in new[]{crossing.From,crossing.To})rail.DecideRegion(s.X/size,s.Z/size);
                var yard=rail.Registry.Get(target.Key);
                var line=rail.Registry.Get(crossing.Key);
                foreach(var r in new[]{yard,line}){
                    if(r==null)continue;
                    server.Logger.Notification($"[LVFull] Border {r.Key} {r.State} {r.Reason}");
                    if(!r.PlayerEdited && r.State==rnrworldgen.Game.SiteState.Skipped &&
                       (r.Reason?.Contains("terrain existed")==true ||
                        (crossing.NS && r==line && r.Reason?.Contains("without the junction branch")==true &&
                         rail.Registry.Get(crossing.From.Key)?.PortalS!=null)))rail.Retry(r);
                }
#if BALTIC
                }
#endif
            }
            var rand=new Random(715191);
            int checkedQueries=0;
            for(int i=0;i<600;i++){
                var focus=plan.Stations[rand.Next(plan.Stations.Length)];
                int x=focus.X+rand.Next(-1200,1200),z=focus.Z+rand.Next(-1200,1200);
                int w=rand.Next(1,1300),h=rand.Next(1,1300),m=rand.Next(0,256);
                var q=new Rect(x,z,x+w,z+h);var f=new RectI(x,z,x+w,z+h);
                if(!plan.NearStops(q).SequenceEqual(plan.Stations.Where(s=>q.Intersects(s.Footprint))))throw new Exception("Station query mismatch");
                if(!plan.NearLinks(q,m).SequenceEqual(plan.Lines.Where(s=>s.Corridor(m).Intersects(q))))throw new Exception("Section query mismatch");
                if(!plan.NearFields(f).SequenceEqual(plan.Airports.Where(s=>f.Intersects(s.LevelRect))))throw new Exception("Runway query mismatch");
                checkedQueries+=3;
            }
            File.WriteAllText(Path.Combine(dir,"lookup.json"),JsonConvert.SerializeObject(new{checkedQueries,plan.Data.revision}));
        });
    }
}
