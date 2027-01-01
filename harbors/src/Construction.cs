using System;
using System.Linq;
using System.Collections.Generic;
using Vintagestory.API.Common;
using Vintagestory.API.MathTools;
using rnrworldgen.Logic;
using VpAirfields.Logic;

namespace EarthTransport.Latvia;

public sealed partial class LatviaSystem
{
    string PlaceHarbor(ref Dock proposal,Terminal profile,List<Dock> accepted,int left,int top,int width,int height)
    {
        var d=proposal;
        var b=api.World.BlockAccessor;
        var (x0,z0,x1,z1)=d.Bounds(-d.length-2,Berth.Ahead,-9,23);
        string reason=Exclusion((x0,z0,x1,z1));
        if(reason!=null)return reason;
        foreach(var other in built.Values){
            var box=other.Bounds(-other.length-2,Berth.Ahead,-9,23);
            if(box.x0<x1 && box.z0<z1 && box.x1>x0 && box.z1>z0)return "port";
        }
        var pos=new BlockPos(0);
        bool Grass(Block block)=>block.Code?.Domain=="game" && block.Replaceable>=3000
            && (block.Code.Path.StartsWith("tallgrass-") || (block.CollisionBoxes is not {Length:>0}
                && (block.Code.Path.StartsWith("aquatic-") || block.Code.Path.StartsWith("aquaticplant-") || block.Code.Path.StartsWith("seaweed-")
                    || d.id.StartsWith("wpi",StringComparison.Ordinal) &&
                        (block.Code.Path.StartsWith("tallplant-") || block.Code.Path=="waterlily")
                    || block.Code.Path.StartsWith("flower-") || block.Code.Path.StartsWith("fern-"))));
        Block Solid(int u,int v,int h)=>b.GetBlock(pos.Set(d.X(u,v),d.y+h,d.Z(u,v)),BlockLayersAccess.Solid);
        Block Fluid(int u,int v,int h)=>b.GetBlock(pos.Set(d.X(u,v),d.y+h,d.Z(u,v)),BlockLayersAccess.Fluid);
        bool Water(int u,int v,int h){
            var block=Fluid(u,v,h);
            return block.IsLiquid()&&block.Code.Path.Contains("water");
        }
        // A player can reach the deck from a dry, unmodified shore.
        for(int u=-d.length-1;u<=-d.length;u++)
        for(int v=-1;v<=1;v++){
            if(Water(u,v,-1)||Solid(u,v,-1).Id==0)return "shore";
            for(int h=1;h<=3;h++){
                var block=Solid(u,v,h);
                // A thin layer of snow on land is walkable. Leave it in place.
                if(h==1 && block.Code?.Domain=="game" && block.Code.Path=="snowlayer-1")continue;
                if(block.Id!=0&&!Grass(block))return "bank "+block.Code.Path;
            }
        }
        int BlockId(string path)=>api.World.GetBlock(new AssetLocation("game",path))?.Id??throw new InvalidOperationException(path);
        int post=BlockId("log-placed-oak-ud");
        string axis=d.dx==0?"ns":"we";
        int planks=BlockId("planks-oak-"+axis),rim=BlockId("planks-pine-"+axis);
        int marker=BlockId("planks-birch-"+axis);
        var edits=new List<(int x,int y,int z,int block)>();
        for(int u=1-d.length;u<=0;u++)
        for(int v=-2;v<=2;v++){
            bool edge=Math.Abs(v)==2,pile=edge && u%6==0;
            for(int h=0;h<=3;h++){
                var block=Solid(u,v,h);
                // Loose surface snow at deck height is replaced by the
                // planks. Never clear ice, the ship channel or deep snow.
                bool snow=block.Code?.Domain=="game" && block.Code.Path=="snowlayer-1"
                    && (h==0 || h==1 && u+d.length<=4 && Solid(u,v,0).Id!=0);
                if(block.Id!=0&&!Grass(block)&&!snow)return "deck "+block.Code.Path;
                // Permanent sea ice occupies the fluid layer even where
                // the solid layer above the apparent waterline is air.
                var fluid=Fluid(u,v,h);
                if(fluid.Id!=0)return "deck "+fluid.Code.Path;
                if(h!=0&&block.Id!=0)edits.Add((d.X(u,v),d.y+h,d.Z(u,v),0));
            }
            // One pale plank to launch from, two at the outer ladder.
            bool mark=(u==-12 && v==-1) || ((u==-14 || u==-15) && v==2);
            edits.Add((d.X(u,v),d.y,d.Z(u,v),pile?post:mark?marker:edge?rim:planks));
            if(!pile)continue;
            if(v<0)edits.Add((d.X(u,v),d.y+1,d.Z(u,v),post));
            int level=-1;
            while(level>=-32 && Water(u,v,level)){
                var block=Solid(u,v,level);
                if(block.Id!=0&&!Grass(block))return "pile "+block.Code.Path;
                edits.Add((d.X(u,v),d.y+level,d.Z(u,v),post));
                level--;
            }
            if(Solid(u,v,level).Id==0)return "bottom";
        }
        // Check actual liquid and solid layers. A depth map alone would miss
        // submerged terrain, buildings, ice and low bridges.
        for(int u=-Berth.Back;u<=Berth.Ahead;u++)
        for(int v=u<5?3:-9;v<=(u<5?Berth.Width:23);v++){
            for(int h=-d.clearance;h<=Berth.Headroom;h++){
                var block=Solid(u,v,h);
                bool debris=h<0 && block.Code.Domain=="game" && block.CollisionBoxes is not {Length:>0}
                    && (block.Code.Path.StartsWith("seashell-")||block.Code.Path.StartsWith("loosestones-"));
                if(block.Id!=0&&!Grass(block)&&!debris)return (h>=0?"overhead ":"channel ")+block.Code.Path;
                if(h<0&&!Water(u,v,h))return "depth";
                if(h==0 && Fluid(u,v,h).Id!=0)return "covered water";
            }
        }
        bool Allowed(Dock plan){
            if(AcceptHarbor!=null)foreach(System.Func<Dock,bool> test in AcceptHarbor.GetInvocationList())
                if(!test(plan))return false;
            return true;
        }
        if(!Allowed(d))return "road";
        var bulk=api.World.GetBlockAccessorBulkUpdate(true,true,false);
        foreach(var yard in Aprons(d,profile,accepted,left,top,width,height)){
            var extended=d with {Yard=yard};
            var apron=new List<(int x,int y,int z,int block)>();
            if(!Allowed(extended)||!PlanApron(d,yard,apron,Grass,BlockId)||!HarborReservation(extended))continue;
            edits.AddRange(apron);
            proposal=extended;
            break;
        }
        if(proposal.Yard==null&&!HarborReservation(d))return "reserved";
        foreach(var e in edits)bulk.SetBlock(e.block,pos.Set(e.x,e.y,e.z),BlockLayersAccess.Solid);
        bulk.Commit();
        return null;
    }
}
