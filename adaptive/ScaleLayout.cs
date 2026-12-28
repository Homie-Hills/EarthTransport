using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using EarthMap.Core;
using HarmonyLib;
using rnrworldgen.Game;
using rnrworldgen.Logic;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using P=(double X,double Z);

namespace EarthTransport.Latvia;

internal static class ScaleLayout
{
    internal static void Install(Harmony h) =>
        h.Patch(AccessTools.Method(typeof(StationJob),"ProbeReject"),
            postfix:new HarmonyMethod(typeof(ScaleLayout),nameof(CheckApproach)));
    // The two terrain surveys run independently. Give each endpoint half
    // the spare distance along its connected axes, leaving lateral movement
    // available for avoiding water and previously generated structures.
    internal static void Reserve(LatviaPlan p,StationSpec a,StationSpec b,bool ns){
        int distance=ns?b.Z-a.Z:b.X-a.X;
        int room=Math.Max(0,(distance-138)/2);
        int[] Limits(StationSpec s){
            if(!p.SurveyLimits.TryGetValue(s.Key,out var l))
                p.SurveyLimits.Add(s.Key,l=new[]{96,96,80,80});
            return l;
        }
        int axis=ns?2:0;
        Limits(a)[axis+1]=room;
        Limits(b)[axis]=room;
    }
    static void CheckApproach(string key,int dx,int dz,ref bool __result){
        var p=LatviaPlan.Current;
        if(p==null || __result || !p.SurveyLimits.TryGetValue(key,out var l))return;
        __result=dx < -l[0] || dx > l[1] || dz < -l[2] || dz > l[3];
    }
    internal static int Denominator(EarthGeometry geo)
    {
        foreach(int size in new[]{5,10,25,50,100})
            if(Math.Abs(geo.BlocksPerDegreeZ*size-111320)<260)return size;
        return 0;
    }

    static T Read<T>(string name)
    {
        using var input=typeof(ScaleLayout).Assembly.GetManifestResourceStream(name+".json");
        using var reader=new StreamReader(input);
        using var json=new JsonTextReader(reader);
        return JsonSerializer.CreateDefault().Deserialize<T>(json);
    }

    internal static Dictionary<Edge,Crossing[]> Apply(Catalog data,int size,Func<double[],P> project)
    {
        if(size==0)throw new InvalidDataException("Unexpected Earth geometry");
        var source=data.links;
        var sites=data.stations;
        // Some map-only strips have an OSM identifier but no name tag.
        foreach(var field in data.airports)field.name??=field.code;
        var raw=new Dictionary<int,List<Crossing>>();
        foreach(var span in Read<JArray>("structures")){
            int id=(int)span[0];
            var path=span[2].ToObject<double[][]>().Select(project).ToArray();
            var item=new Crossing((int)span[1]==1,path);
#if WORLDPILOT
            item.Pilot=(int)span[1]==3;
#endif
#if CRITICAL
            // Retain tiny waterway hints separately from the native span list.
            if(item.Length<(item.Tunnel?8:.5))continue;
#else
            if(item.Length<(item.Tunnel?8:5))continue;
#endif
            if(!raw.TryGetValue(id,out var list))raw.Add(id,list=new());
            list.Add(item);
        }
        var parts=new Dictionary<Edge,Crossing[]>();
        if(size<=10){
            foreach(var entry in raw)parts.Add(source[entry.Key],entry.Value.ToArray());
        }else{
            var layout=Read<JObject>("layout-"+size);
            if((int)layout["scale"]!=size||(string)layout["source"]!=data.revision)
                throw new InvalidDataException("Layout does not match the transport catalogue");
            var hubs=new Dictionary<string,string>();
            var index=new Dictionary<int,int>();
            var kept=new List<Site>();
            foreach(var row in layout["sites"]){
                int i=(int)row[0];
                var site=sites[i];
                index.Add(i,kept.Count);
                kept.Add(site);
                site.build=row[1].ToObject<double[]>();
                site.vertical=(int)row[2]!=0;
                site.northArm=(int)row[3];
                site.southArm=(int)row[4];
                site.micro=site.northArm!=0||site.southArm!=0;
                site.compact=true;
                var aliases=new HashSet<string>(site.aliases??Array.Empty<string>());
                site.shared=row[5].Values<int>().Select(j=>sites[j].name).ToArray();
                hubs.Add(site.uid,site.uid);
                foreach(int j in row[5].Values<int>()){
                    var other=sites[j];
                    hubs.Add(other.uid,site.uid);
                    aliases.Add(other.name);
                    if(other.aliases!=null)aliases.UnionWith(other.aliases);
                }
                site.aliases=aliases.ToArray();
            }
            if(hubs.Count!=sites.Length)throw new InvalidDataException("Incomplete station groups");
            foreach(var site in kept)site.hub=hubs[site.hub];
            var edges=new List<Edge>();
            foreach(var row in layout["edges"]){
                var line=new Edge{a=index[(int)row[0]],b=index[(int)row[1]],ns=(int)row[2]};
                var trace=new List<double[]>();
                var spans=new List<Crossing>();
                foreach(int id in row[3].Values<int>()){
                    int k=Math.Abs(id)-1;
                    var path=source[k].trace;
                    trace.AddRange(id>0?path:path.Reverse());
                    if(raw.TryGetValue(k,out var segment))spans.AddRange(segment);
                }
                if(spans.Count>0)parts.Add(line,spans.ToArray());
                line.trace=trace.ToArray();
                edges.Add(line);
            }
            data.stations=kept.ToArray();
            data.links=edges.ToArray();
        }
        data.revision="adaptive1-"+size+"-"+data.revision;
        return parts;
    }
}
