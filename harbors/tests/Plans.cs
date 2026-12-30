using System;
using System.Linq;
using EarthTransport.Latvia;

static void Check(bool ok,string reason){
    if(!ok)throw new Exception(reason);
}
MultiBerthTests.Run();
const int n=200;
foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)}){
    var depths=new int[n,n];
    for(int i=0;i<n;i++)
    for(int j=0;j<n;j++){
        int offshore=(i-100)*dx+(j-100)*dz;
        depths[i,j]=Math.Clamp(offshore,0,8);
    }
    var dock=Berth.Find(depths,0,0,111,100,100,44).First();
    Check(dock.RoadEnd==(100,100),"shifted dry access");
    Check((dock.dx,dock.dz)==(dx,dz),"incorrect bearing");
    Check(dock.length==44,"longer than needed");
    Check(dock.BridgeFloorMinY==141,"mast clearance");
    static bool Inside((int x0,int z0,int x1,int z1) b,int x,int z)=>
        x>=b.x0&&z>=b.z0&&x<b.x1&&z<b.z1;
    Check(!Inside(dock.Deck,100,100),"road blocked");
    Check(Inside(dock.Deck,dock.X(-43,2),dock.Z(-43,2)),"missing first plank");
    Check(Inside(dock.Approach,dock.X(-30,7),dock.Z(-30,7)),"missing berth");
    Check(Inside(dock.Basin,dock.X(20,7),dock.Z(20,7)),"missing turning space");
    var box=dock.Bounds(-dock.length-2,Berth.Ahead,-9,23);
    Check(box.x0>=0&&box.z0>=0&&box.x1<=n&&box.z1<=n,"outside survey");
    depths[dock.X(-12,7),dock.Z(-12,7)]=1;
    Check(!Berth.Find(depths,0,0,111,100,100,44).Any(d=>d.x==dock.x&&d.z==dock.z),"shoal at launch");
    depths[dock.X(-12,7),dock.Z(-12,7)]=8;
    depths[dock.X(29,20),dock.Z(29,20)]=0;
    Check(!Berth.Find(depths,0,0,111,100,100,44).Any(d=>d.x==dock.x&&d.z==dock.z),"turn into shoal");
}
Check(!Berth.Find(new int[192,192],0,0,111,50,50,44).Any(),"dry map");
var strip=new int[n,n];
for(int i=0;i<n;i++)for(int j=0;j<n;j++)strip[i,j]=j<70?0:2;
Check(!Berth.Find(strip,0,0,111,100,70,36).Any(),"shallow bay");
for(int i=0;i<n;i++)for(int j=0;j<n;j++)
    strip[i,j]=i>20 && i<180 && j>20 && j<180?6:0;
Check(!Berth.Find(strip,0,0,111,100,20,36).Any(),"landlocked pond");
for(int i=96;i<104;i++)for(int j=0;j<22;j++)strip[i,j]=6;
Check(!Berth.Find(strip,0,0,111,100,20,36).Any(),"too narrow to exit");
for(int j=0;j<22;j++)strip[104,j]=6;
Check(Berth.Find(strip,0,0,111,100,20,36).Any(),"open inlet");
Console.WriteLine("Four bearings, road, bridge, bounds, draft, turning, shallow and landlocked tests passed.");
int count=0;
foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)})
foreach(int side in new[]{-1,1})
foreach(int length in new[]{44,83})
foreach(bool shed in new[]{true,false})
foreach(bool crane in new[]{true,false})
foreach(int style in Enumerable.Range(0,4)){
    var d=new Dock{dx=dx,dz=dz,length=length,x=100,z=150,y=110};
    foreach(var q in Quay.Options(d,side,style,shed,crane,4).GroupBy(q=>(q.Width,q.Side)).Select(g=>g.First())){
        var yard=q.Bounds(d);
        foreach(var b in d.Footprints())
            Check(yard.x0>=b.x1||yard.z0>=b.z1||b.x0>=yard.x1||b.z0>=yard.z1,"working apron crossing ship or deck");
        var used=new System.Collections.Generic.HashSet<(int,int,int)>();
        foreach(var (u,v,model) in q.Buildings(d)){
            foreach(var cell in model.Blocks){
                int i=cell.u+u,j=cell.v+v;
                Check(i>=0&&j>=0&&i<q.Width&&j<q.Depth&&cell.h is >=0 and <14,"facility outside yard");
                Check(used.Add((i,j,cell.h)),"overlapping buildings");
                int x=q.X(d,i,j),z=q.Z(d,i,j);
                Check(x>=yard.x0&&x<yard.x1&&z>=yard.z0&&z<yard.z1,"outside reservation");
            }
        }
        if(shed)for(int i=8;i<=10;i++)for(int j=8;j<q.Depth;j++)for(int h=1;h<=3;h++)
            Check(!used.Contains((i,j,h)),"blocked warehouse access");
        count++;
    }
}
Console.WriteLine($"{count} working apron variants passed.");
