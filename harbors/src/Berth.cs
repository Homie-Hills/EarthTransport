using System;
using System.Collections.Generic;
using System.Linq;

namespace EarthTransport.Latvia;

// Coordinates are solid-block indices. Local u increases seaward, v to the
// boarding side. The sea surface is one block below the deck block.
public sealed record Dock
{
    public string id {get;init;}
    public string source {get;init;}
    public double bankLat {get;init;}
    public double bankLon {get;init;}
    public int x {get;init;}
    public int y {get;init;}
    public int z {get;init;}
    public int dx {get;init;}
    public int dz {get;init;}
    public int length {get;init;}
    public int clearance {get;init;}=Berth.Depth;
    public Quay Yard {get;init;}
    public IEnumerable<(int x0,int z0,int x1,int z1)> Footprints(){
        yield return Deck; yield return Approach; yield return Basin;
        if(Yard!=null)yield return Yard.Bounds(this);
    }
    public int X(int u,int v=0)=>x+dx*u-dz*v;
    public int Z(int u,int v=0)=>z+dz*u+dx*v;
    public (int x,int z) RoadEnd => (X(-length),Z(-length));
    // Half-open envelopes for other generators. Deck starts one step
    // seaward of RoadEnd. Leave the berth and turning basin navigable.
    public (int x0,int z0,int x1,int z1) Deck => Bounds(1-length,0,-2,2);
    public (int x0,int z0,int x1,int z1) Approach => Bounds(-Berth.Back,4,3,Berth.Width);
    public (int x0,int z0,int x1,int z1) Basin => Bounds(5,Berth.Ahead,-9,23);
    public int BridgeFloorMinY => y+Berth.Headroom+1;
    public (int x0,int z0,int x1,int z1) Bounds(int u0,int u1,int v0,int v1)
    {
        int a=X(u0,v0), b=X(u1,v1), c=Z(u0,v0), d=Z(u1,v1);
        return (Math.Min(a,b),Math.Min(c,d),Math.Max(a,b)+1,Math.Max(c,d)+1);
    }
}

internal static class Berth
{
    public const int Back=30, Ahead=36, Width=13, Depth=4, Headroom=29;
    // Keep ordinary and Baltic surveys unchanged. A combined survey
    // may reach across a shallow shelf. Only consider the caravel's
    // three-block minimum when no four-block approach fits anywhere.
    public static Dock[] Survey(int[,] depths,int x0,int z0,int y,int tx,int tz,int preferred,bool extended){
        var plans=Find(depths,x0,z0,y,tx,tz,preferred,extended?320:140).ToArray();
        return extended && plans.Length==0
            ?Find(depths,x0,z0,y,tx,tz,preferred,320,3).ToArray():plans;
    }
    // Positive cells give water depth, zero is an accessible bank, -1
    // means unsuitable. Never accept a plan extending beyond surveyed cells.
    public static IEnumerable<Dock> Find(int[,] depths,int x0,int z0,int y,int tx,int tz,int preferred,int limit=140,int required=Depth)
    {
        int n=depths.GetLength(0),m=depths.GetLength(1);
        int D(int i,int j)=>i<0||j<0||i>=n||j>=m?-1:depths[i,j];
        var open=Approaches(depths,required);
        var found=new List<(int score,Dock d)>();
        for(int i=0;i<n;i++)
        for(int j=0;j<m;j++){
            if(depths[i,j]!=0)continue;
            foreach(var (dx,dz) in Directions){
                int At(int u,int v)=>D(i+dx*u-dz*v,j+dz*u+dx*v);
                if(At(1,0)<1 || At(-1,0)!=0 || At(0,-1)!=0 || At(0,1)!=0)continue;
                int score=(i+x0-tx)*(i+x0-tx)+(j+z0-tz)*(j+z0-tz);
                int lastBad=0;
                for(int k=1;k<=limit+Ahead;k++){
                    if(k<=limit && At(k,0)<1 && k<preferred)break;
                    for(int v=3;v<=Width;v++)
                        if(At(k,v)<required){lastBad=k;break;}
                    int len=k-Ahead;
                    if(len<preferred || lastBad>=len-Back)continue;
                    if(!open[i+(len+20)*dx-7*dz,j+(len+20)*dz+7*dx])continue;
                    // A clear straight approach with enough open water ahead
                    // for the caravel to turn about its middle.
                    bool clear=true;
                    for(int u=len+5;u<=len+Ahead && clear;u++)
                    for(int v=-9;v<=23;v++)if(At(u,v)<required){clear=false;break;}
                    if(!clear)continue;
                    for(int u=1;u<=len && clear;u++)
                    for(int v=-2;v<=2;v++){
                        int d=At(u,v);
                        if(d<0 || d==0 && u>4 || d>32){clear=false;break;}
                    }
                    if(!clear)break;
                    found.Add((score+len*len/2,new Dock{x=x0+i+dx*len,z=z0+j+dz*len,y=y,
                        dx=dx,dz=dz,length=len,clearance=required}));
                    break;
                }
            }
        }
        return found.OrderBy(d=>d.score).Select(d=>d.d);
    }
    // Flood from the survey boundary with a nine-block-wide swept square.
    // This rejects enclosed ponds and channels narrower than the hull. It
    // does not assert that the entire voyage to sea has been surveyed.
    static bool[,] Approaches(int[,] grid,int required){
        const int r=4;
        int n=grid.GetLength(0),m=grid.GetLength(1);
        var sums=new int[n+1,m+1];
        var result=new bool[n,m];
        for(int i=0;i<n;i++)
        for(int j=0;j<m;j++)sums[i+1,j+1]=sums[i+1,j]+sums[i,j+1]-sums[i,j]+(grid[i,j]<required?1:0);
        var queue=new Queue<(int,int)>();
        void Visit(int i,int j){
            if(i<r||j<r||i>=n-r||j>=m-r||result[i,j])return;
            if(sums[i+r+1,j+r+1]-sums[i-r,j+r+1]-sums[i+r+1,j-r]+sums[i-r,j-r]!=0)return;
            result[i,j]=true;
            queue.Enqueue((i,j));
        }
        for(int i=r;i<n-r;i++){ Visit(i,r); Visit(i,m-1-r); }
        for(int j=r;j<m-r;j++){ Visit(r,j); Visit(n-1-r,j); }
        while(queue.TryDequeue(out var p))
            foreach(var (dx,dz) in Directions)Visit(p.Item1+dx,p.Item2+dz);
        return result;
    }
    static readonly (int,int)[] Directions={(1,0),(0,1),(-1,0),(0,-1)};
}
