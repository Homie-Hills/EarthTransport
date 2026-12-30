using System;
using System.Collections.Generic;
using System.Linq;
using EarthTransport.Latvia;

static class MultiBerthTests
{
    static void Check(bool ok,string reason)
    {
        if(!ok)throw new Exception("Multi-berth: "+reason);
    }

    public static void Run()
    {
        const int n=256,x0=2168800,z0=367808;
        foreach(var (dx,dz) in new[]{(1,0),(0,1),(-1,0),(0,-1)}){
            var h=new int[n,n];
            for(int i=0;i<n;i++)
            for(int j=0;j<n;j++)h[i,j]=Math.Clamp((i-128)*dx+(j-128)*dz,0,8);
            Dock[] Survey()=>Berth.Find(h,x0,z0,110,x0+128,z0+128,44).ToArray();
            var options=Survey();
            var first=options.First();
            int Side(Dock d)=>(d.z-first.z)*dx-(d.x-first.x)*dz;
            var group=new List<Dock>{first};
            foreach(int side in new[]{-1,1}){
                group.RemoveRange(1,group.Count-1);
                foreach(var d in MultiBerth.Find(first,options,group,side)){
                    group.Add(d);
                    if(group.Count==3)break;
                }
                Check(group.Count==3,"three piers on open coast");
                Check(Side(group[1])==40*side && Side(group[2])==-40*side,"preferred frontage and spacing");
            }
            group.RemoveRange(1,group.Count-1);
            var vetoed=MultiBerth.Find(first,options,group,1).First();
            var retry=MultiBerth.Find(first,options,group,1).First(d=>d!=vetoed);
            Check(Side(retry)>0 && Math.Abs(Side(retry)-Side(vetoed))==1,"uncommitted plan blocked a retry");
            group.Add(vetoed);
            Check(!MultiBerth.Find(first,new[]{first,retry},group).Any(),"accepted neighbor or primary crossed");
            group.RemoveAt(1);
            var crowded=options.Where(d=>Math.Abs(Side(d))<33).ToArray();
            Check(!MultiBerth.Find(first,crowded,group).Any(),"overlapping turning circles");
            var edge=options.Single(d=>Side(d)==33);
            Check(MultiBerth.Find(first,new[]{edge},group).Single()==edge,"non-overlapping edge rejected");
            var otherBank=edge with {dx=-dx,dz=-dz};
            var far=edge with {x=edge.X(0,100),z=edge.Z(0,100)};
            Check(!MultiBerth.Find(first,new[]{otherBank,far,edge with {y=111}},group).Any(),"unrelated shore");

            // Rendering a copy of the primary at a regular interval would
            // bury a hull here. Use a newly surveyed location instead.
            h[vetoed.X(-12,7)-x0,vetoed.Z(-12,7)-z0]=1;
            var alternate=MultiBerth.Find(first,Survey(),group,1).First();
            Check(alternate!=vetoed && Side(alternate)>0,"ignored shoal or abandoned viable frontage");
        }
        Console.WriteLine("Multi-berth spacing, orientation, veto, overlap, bank and shoal tests passed.");
    }
}
