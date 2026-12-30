using System;
using System.Collections.Generic;

namespace EarthTransport.Latvia;

// A working apron on piles attached to one side of a pier. Local v goes
// inland from the crane rail, u out across the waterfront from the pier.
public sealed record Quay(int Width,int Depth,int Side,int Front,int Style,bool Warehouse,bool Crane,int Stacks)
{
    public (int x0,int z0,int x1,int z1) Bounds(Dock d) =>
        d.Bounds(Front-Depth+1,Front,3*Side,(Width+2)*Side);
    public int X(Dock d,int u,int v)=>d.X(Front-v,(u+3)*Side);
    public int Z(Dock d,int u,int v)=>d.Z(Front-v,(u+3)*Side);

    // Keep a continuous path from the pier behind the crane to the loading doors.
    public IEnumerable<(int u,int v,Industry.Model model)> Buildings(Dock d)
    {
        int ux=-d.dz*Side,uz=d.dx*Side,vx=-d.dx,vz=-d.dz;
        if(Warehouse)yield return (2,Depth-12,Industry.Warehouse(ux,uz,vx,vz,Style));
        if(Crane)yield return (Width-8,0,Industry.Crane(ux,uz,vx,vz,Style));
        for(int i=0;i<Stacks;i++){
            int style=i==0?Style:(Style+i)%3;
            int u=i==2?Width-6:1+7*i;
            int v=i==2?Depth-7:3;
            yield return (u,v,Industry.Cargo(ux,uz,vx,vz,style));
        }
    }

    internal static IEnumerable<Quay> Options(Dock d,int preferred,int style,bool warehouse,bool crane,int stacks)
    {
        // Replicate full working aprons where possible. Short piers with
        // a shoal or trees may only have space on the non-boarding side.
        foreach(int width in new[]{25,19})
        foreach(int side in preferred>0?new[]{1,-1}:new[]{-1,1}){
            int depth=warehouse?24:crane?14:10;
            int capacity=width==25 && depth>=16?3:width==25?2:1;
            for(int gap=1;gap<=23;gap+=2){
                int front=-d.length+gap+depth-1;
                if(front> (side>0?-Berth.Back-2:-8))break;
                yield return new Quay(width,depth,side,front,style,warehouse,crane,Math.Min(stacks,capacity));
            }
        }
    }
}
