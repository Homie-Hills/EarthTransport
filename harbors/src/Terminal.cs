using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using rnrworldgen.Logic;
using VpAirfields.Logic;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem
{
    sealed class Frontage { public int score {get;set;} public string @ref {get;set;} public int dx {get;set;} public int dz {get;set;} }
    sealed class Terminal
    {
        public string id {get;set;}
        public string cargo {get;set;}
        public int berths {get;set;}
        public int warehouses {get;set;}
        public int cranes {get;set;}
        public int stacks {get;set;}
        public int dx {get;set;}
        public int dz {get;set;}
        public Frontage[] candidates {get;set;}
        public int Side(Dock d){
            var a=candidates?.FirstOrDefault(c=>c.@ref==d.source);
            return Math.Sign((a?.dz??dz)*d.dx-(a?.dx??dx)*d.dz);
        }
    }
    sealed class Terminals { public Terminal[] ports {get;set;} }
    Dictionary<string,Terminal> industry;
    void ReadIndustry(){
        industry=ReadHarborData<Terminals>("industry.json").ports
            .Concat(ReadHarborData<Terminals>("baltic-industry.json").ports)
            .Concat(ReadHarborData<Terminals>("world-industry.json").ports).ToDictionary(t=>t.id);
    }

    string Exclusion((int x0,int z0,int x1,int z1) bounds){
        var (x0,z0,x1,z1)=bounds;
        if(Plan.NearStops(new Rect(x0,z0,x1,z1).Grow(80)).Any()
            ||Plan.NearLinks(new Rect(x0,z0,x1,z1),20).Any())return "rail";
        if(Plan.NearFields(new RectI(x0,z0,x1,z1).Grow(64)).Any())return "airfield";
        if(api.World.Claims.All.Any(c=>c.Areas.Any(r=>r.X1<x1&&r.X2>=x0&&r.Z1<z1&&r.Z2>=z0)))return "claim";
        return null;
    }

    // Every footprint is surveyed in the same loaded window as the pier.
    // A failed fit only discards the pending edit list, never clears land.
    IEnumerable<Quay> Aprons(Dock d,Terminal profile,List<Dock> accepted,int left,int top,int width,int height){
        if(profile==null)yield break;
        var yards=accepted.Where(b=>b.Yard!=null).Select(b=>b.Yard).ToList();
        int stacks=profile.stacks-yards.Sum(q=>q.Stacks);
        bool shed=profile.warehouses>yards.Count(q=>q.Warehouse);
        bool crane=profile.cranes>yards.Count(q=>q.Crane);
        if(!shed&&!crane&&stacks<=0)yield break;
        int style=profile.cargo switch{"liquid"=>3,"bulk"=>2,"timber"=>1,_=>0};
        if(yards.Count>0)style=(style+yards.Count)%3;
        int side=profile.Side(d);
        foreach(var yard in Quay.Options(d,side,style,shed,crane,stacks)){
            var b=yard.Bounds(d);
            if(b.x0<left || b.z0<top || b.x1>left+width || b.z1>top+height)continue;
            if(Exclusion(b)!=null)continue;
            // Keep dry access to other road endpoints as well as berths.
            if(built.Values.Any(other=>other.RoadEnd.x>=b.x0-2 && other.RoadEnd.x<b.x1+2 &&
                other.RoadEnd.z>=b.z0-2 && other.RoadEnd.z<b.z1+2))continue;
            yield return yard;
        }
    }

    bool PlanApron(Dock d,Quay q,List<(int x,int y,int z,int block)> edits,
                   System.Func<Block,bool> grass,System.Func<string,int> blockId){
        var ba=api.World.BlockAccessor;
        var pos=new BlockPos(0);
        int post=blockId("log-placed-oak-ud");
        string axis=d.dx==0?"ns":"we";
        int floor=blockId("planks-oak-"+axis),edge=blockId("planks-pine-"+axis);
        // Validate the whole deck, full roof volume and submerged piles.
        // No banks are levelled. All supports terminate on a solid bottom.
        var surface=new int[q.Width,q.Depth];
        for(int u=0;u<q.Width;u++)
        for(int v=0;v<q.Depth;v++){
            int x=q.X(d,u,v),z=q.Z(d,u,v);
            bool rim=u==q.Width-1 || v==0 || v==q.Depth-1;
            bool pile=(u%6==0||u==q.Width-1)&&(v%6==0||v==q.Depth-1);
            surface[u,v]=pile?post:rim?edge:floor;
            for(int h=0;h<=13;h++){
                pos.Set(x,d.y+h,z);
                var solid=ba.GetBlock(pos,BlockLayersAccess.Solid);
                if(solid.Id!=0&&!grass(solid) || ba.GetBlock(pos,BlockLayersAccess.Fluid).Id!=0)return false;
                if(h>0 && solid.Id!=0)edits.Add((x,d.y+h,z,0));
            }
            if(!pile)continue;
            for(int h=-1;;h--){
                pos.Set(x,d.y+h,z);
                var solid=ba.GetBlock(pos,BlockLayersAccess.Solid);
                var water=ba.GetBlock(pos,BlockLayersAccess.Fluid);
                if(!water.IsLiquid()||!water.Code.Path.Contains("water")){
                    if(solid.Id==0||grass(solid))return false;
                    break;
                }
                if(h < -32 || solid.Id!=0&&!grass(solid))return false;
                edits.Add((x,d.y+h,z,post));
            }
        }
        var palette=new Dictionary<string,int>();
        foreach(var (u,v,model) in q.Buildings(d)){
            if(u<0||v<0||u+model.Width>q.Width||v+model.Depth>q.Depth||model.Height>14)
                throw new InvalidOperationException("Invalid terminal footprint");
            foreach(var cell in model.Blocks){
                if(!palette.TryGetValue(cell.path,out int id))palette[cell.path]=id=blockId(cell.path);
                int i=u+cell.u,j=v+cell.v;
                if(cell.h==0)surface[i,j]=id;
                else edits.Add((q.X(d,i,j),d.y+cell.h,q.Z(d,i,j),id));
            }
        }
        for(int u=0;u<q.Width;u++)
        for(int v=0;v<q.Depth;v++)
            edits.Add((q.X(d,u,v),d.y,q.Z(d,u,v),surface[u,v]));
        return true;
    }
}
