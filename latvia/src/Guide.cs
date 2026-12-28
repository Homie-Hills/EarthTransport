using System;
using System.Linq;

using rnrworldgen.Logic;
using P=(double X,double Z);
using End=(double X,double Z,double Y);

namespace EarthTransport.Latvia;

internal static class Guide
{
    [ThreadStatic] static bool inside;
    static double Dist(P a,P b)=>Math.Sqrt((a.X-b.X)*(a.X-b.X)+(a.Z-b.Z)*(a.Z-b.Z));
    internal static double Offset(P pt,P[] trace)
    {
        double best=double.MaxValue;
        for(int i=1;i<trace.Length;i++)
        {
            var a=trace[i-1];var b=trace[i];double x=b.X-a.X,z=b.Z-a.Z;
            double f=Math.Clamp(((pt.X-a.X)*x+(pt.Z-a.Z)*z)/Math.Max(.0001,x*x+z*z),0,1);
            best=Math.Min(best,Dist(pt,(a.X+x*f,a.Z+z*f)));
        }
        return best;
    }
    // The original A* search, smoothing, grades and structure rules all run inside the corridor.
    // Restrict the search only for generated links with a matching pair of portals.
    public static bool Follow(HeightField hf,End a,P aDir,End b,P bDir,RouteParams rp,RouteMode mode,ref RoutePlan __result)
    {
        var p=LatviaPlan.Current;
        if(inside || p==null || mode==RouteMode.Free)return true;
        P start=(a.X,a.Z),end=(b.X,b.Z);
        if(!p.Jobs.TryGetValue(((int)a.X,(int)a.Z,(int)b.X,(int)b.Z),out var key))return true;
        var trace=p.Tracks[key];
        var old=hf.Blocked?.ToArray();
        var box=hf.Area;
        if(old==null || old.Length!=box.Width*box.Depth)return true;
        inside=true;
        try
        {
#if ADAPTIVE
            p.Structures.TryGetValue(key,out Crossing.Active);
            Crossing.Roof=p.RoofClearance.TryGetValue(key,out var roof)?roof:10;
#if SURVEY
            FieldCapture.Record(key,hf,a,aDir,b,bDir,rp,mode,trace);
#endif
            if(p.Scale==10){
#endif
#if MAPPED
            // Reserve space for the other incoming track even when it loads later.
            // Lagedi's north and west throats run parallel four blocks apart.
            // At Gavys, take the return loop around the north of the station
            // instead of fencing the Stovykla approach inside the loop.
            switch(key){
                case "l1000149_1000149_1000075":
                    hf.BlockRect(new Rect((int)b.X-68,(int)b.Z-34,(int)b.X-20,(int)b.Z-1));
                    break;
                case "n2000155_2000155_2000156":
                    hf.BlockRect(new Rect((int)a.X-184,(int)a.Z-28,(int)a.X-150,box.Z2));
                    break;
                // The scaled Gavys loop sits beside the Ignalina approaches.
                // Keep the westbound approach clear of the Stovykla throat,
                // and leave the other arm a straight final lead into Ignalina.
                case "l2000437_2000437_2000154":
                    hf.BlockRect(new Rect((int)b.X-280,box.Z1,(int)b.X-150,(int)b.Z+132));
                    break;
                case "n2000438_2000438_2000154":
                    hf.BlockRect(new Rect((int)b.X-30,(int)b.Z+1,box.X2,box.Z2));
                    break;
            }
            Array.Copy(hf.Blocked,old,old.Length);
#endif
#if ADAPTIVE
            }
#endif
            RoutePlan original=null;
            double mappedLength=0;
            for(int i=1;i<trace.Length;i++)mappedLength+=Dist(trace[i-1],trace[i]);
            double direct=Dist(start,end);
            // A crossing can leave two portals facing the same axis but offset by a whole yard.
            // The directional searches require forward progress. As a last resort the native
            // free planner can bend back around the yard while retaining the portal headings.
            foreach(var (radius,flex) in new[]{(10,false),(20,false),(36,false),(0,false),(36,true),(0,true)})
            {
                if(flex && Dist(start,end)>650)break;
                if(radius>0)
                {
                    var mask=new bool[old.Length];
                    Array.Fill(mask,true);
                    void Open(P at,double r)
                    {
                        // Rect's far edges are exclusive. Opening an approach may reach either boundary.
                        int minX=Math.Max(box.X1,(int)(at.X-r)),maxX=Math.Min(box.X2-1,(int)(at.X+r));
                        for(int z=Math.Max(box.Z1,(int)(at.Z-r));z<=Math.Min(box.Z2-1,(int)(at.Z+r));z++)
                        {
                            int offset=(z-box.Z1)*box.Width-box.X1;
                            for(int x=minX;x<=maxX;x++)mask[offset+x]=old[offset+x];
                        }
                    }
                    for(int i=1;i<trace.Length;i++)
                    {
                        P u=trace[i-1],v=trace[i];int n=Math.Max(1,(int)Math.Ceiling(Dist(u,v)/4));
                        for(int j=0;j<=n;j++)Open((u.X+(v.X-u.X)*j/n,u.Z+(v.Z-u.Z)*j/n),radius);
                    }
                    Open(start,Math.Max(44,Offset(start,trace)+radius));
                    Open(end,Math.Max(44,Offset(end,trace)+radius));
                    mask.CopyTo(hf.Blocked,0);
                }
                else old.CopyTo(hf.Blocked,0);
                var settings=rp;
                if(!flex && radius>0 && direct<400){
                    settings=rp.Copy();
                    settings.Loops=false;
                }
                if(flex){
                    settings=rp.Copy();
                    settings.Lead=8;
                    settings.FlatLead=12;
                    settings.Loops=false;
                    settings.Grid=Dist(start,end)<200?2:4;
                }
                var route=RoutePlanner.Plan(hf,a,aDir,b,bDir,settings,flex?RouteMode.Free:mode);
                if(!flex && radius==0)original=route;
                if((route?.Points?.Count??0)>1 && string.IsNullOrEmpty(route.Failure))
                {
                    if(flex && (RoutePlanner.CrossesItself(route) || route.Length>Dist(start,end)*2.5+50))continue;
                    if(!flex && direct<400 && route.Length>Math.Max(mappedLength,direct)*1.65+40)continue;
#if ADAPTIVE
                    if(!Crossing.Accept(hf,route,key))continue;
#if FIT
                    route=Fit.Choose(hf,old,a,aDir,b,bDir,settings,flex?RouteMode.Free:mode,key,trace,route);
#endif
#endif
                    var offsets=route.Points.Select(t=>Offset((t.X,t.Z),trace)).ToArray();
                    p.Log($"Route {key} {(flex?"free ":"")}{(radius==0?"fallback":"corridor "+radius)} mean={offsets.Average():F1} max={offsets.Max():F1} blocks");
                    __result=route;return false;
                }
            }
#if MAPPED
            // Short, offset entrances sometimes fail the original direction grid.
            // Reuse the terrain and obstruction mask and both actual portal headings.
            if(direct<=320 && (original==null || !string.IsNullOrEmpty(original.Failure)
#if CENTRAL
                // A successful native grade loop may be several times longer
                // than the surveyed approach. Give the tight grid a chance too.
                || original.Length>Math.Max(mappedLength,direct)*1.65+40
#endif
                )){
                old.CopyTo(hf.Blocked,0);
#if CENTRAL
                foreach(int lead in new[]{16,8,24,12,6}){
#else
                foreach(int lead in new[]{16,8,24}){
#endif
                    var r=rp.Copy();
                    r.Grid=2;r.Loops=false;r.Lead=lead;
                    r.FlatLead=lead+4;r.NodeSpacing=8;r.MinRadius=Math.Min(24,r.MinRadius);
                    var trial=RoutePlanner.Plan(hf,a,aDir,b,bDir,r,RouteMode.Free);
                    if((trial?.Points?.Count??0)<2||!string.IsNullOrEmpty(trial.Failure)
                        ||RoutePlanner.CrossesItself(trial)||trial.Length>Math.Max(mappedLength,direct)*1.65+40)continue;
                    var errors=trial.Points.Select(pt=>Offset((pt.X,pt.Z),trace)).ToArray();
                    if(errors.Max()>Math.Max(80,Math.Max(Offset(start,trace),Offset(end,trace))+32))continue;
#if ADAPTIVE
                    if(!Crossing.Accept(hf,trial,key))continue;
#if FIT
                    trial=Fit.Choose(hf,old,a,aDir,b,bDir,r,RouteMode.Free,key,trace,trial);
                    errors=trial.Points.Select(pt=>Offset((pt.X,pt.Z),trace)).ToArray();
#endif
#endif
                    p.Log($"Route {key} fine grid lead={lead} mean={errors.Average():F1} max={errors.Max():F1} blocks");
                    __result=trial;return false;
                }
                p.Log($"No fine grid route {key} {a}/{aDir} to {b}/{bDir} field {box.Width}x{box.Depth}");
            }
#endif
#if ADAPTIVE
#if CRITICAL
#if REFINEMENT
            // Native grade loops can leave a short mapped corridor entirely.
            // Retain the loop if the extra search cannot improve both measures.
            if(original?.Failure==null && original?.Points?.Count>1 && p.PilotLinks.Contains(key)
                && Crossing.Active==null && original.Length>Math.Max(mappedLength,direct)*1.65+40){
                var shorter=Relief.Recover(hf,old,a,aDir,b,bDir,rp,key,trace,mappedLength,direct,true);
                if(shorter!=null && shorter.Points.Average(q=>Offset((q.X,q.Z),trace)) <
                    original.Points.Average(q=>Offset((q.X,q.Z),trace))){
                    __result=shorter;return false;
                }
            }
#endif
            if(original==null||!string.IsNullOrEmpty(original.Failure)){
                var recovery=Fit.Recover(hf,old,a,aDir,b,bDir,rp,key,trace,mappedLength,direct);
#if RELIEF
                if(recovery==null&&p.PilotLinks.Contains(key))
                    recovery=Relief.Recover(hf,old,a,aDir,b,bDir,rp,key,trace,mappedLength,direct);
#endif
                if(recovery!=null){__result=recovery;return false;}
            }
#endif
            Crossing.Accept(hf,original,key);
#endif
            if((original?.Points?.Count??0)>1 && string.IsNullOrEmpty(original.Failure))
                p.Log($"Route {key} retained native detour after shorter alternatives failed");
            __result=original;return false;
        }
        finally {
#if ADAPTIVE
            Crossing.Active=null;
#endif
            old.CopyTo(hf.Blocked,0);inside=false;
        }
    }
}




