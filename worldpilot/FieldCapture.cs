#if SURVEY
using System;
using System.IO;
using Newtonsoft.Json;
using rnrworldgen.Logic;
using P=(double X,double Z);
using End=(double X,double Z,double Y);
namespace EarthTransport.Latvia;
internal static class FieldCapture {
    internal static string Folder;
    internal static void Record(string key,HeightField hf,End a,P ad,End b,P bd,RouteParams rp,RouteMode mode,P[] trace){
        if(Folder==null)return;
#if !RELIEF
        if(Crossing.Active==null)return;
#endif
        var file=Path.Combine(Folder,key+".json");
#if RELIEF
        if(File.Exists(file))file=Path.Combine(Folder,key+"-"+hf.Area.Width+"x"+hf.Area.Depth+".json");
#endif
        if(File.Exists(file))return;
        var box=hf.Area;
        var raw=new byte[box.Width*box.Depth*5];
        int k=0;
        for(int z=box.Z1;z<box.Z2;z++)for(int x=box.X1;x<box.X2;x++){
            int y=hf.BedAt(x,z),s=hf.SurfaceAt(x,z);
            raw[k++]=(byte)y;raw[k++]=(byte)(y>>8);
            raw[k++]=(byte)s;raw[k++]=(byte)(s>>8);
            raw[k++]=(byte)(hf.BlockedAt(x,z)?1:0);
        }
        File.WriteAllText(file,JsonConvert.SerializeObject(new{key,box,a,ad,b,bd,rp,mode,trace,roof=Crossing.Roof,
           spans=Array.ConvertAll(Crossing.Active??Array.Empty<Crossing>(),s=>new{s.Tunnel,s.Pilot,s.Geometry}),raw}));
    }
}
#endif
