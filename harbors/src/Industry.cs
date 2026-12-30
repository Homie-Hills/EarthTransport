using System;
using System.Collections.Generic;

namespace EarthTransport.Latvia;

// Local coordinates: u runs along the quay, v points inland. Block paths are
// vanilla VS 1.22.8. No block entities, inventory contents or moving parts.
public static class Industry
{
    public sealed class Model
    {
        public int Width { get; }
        public int Depth { get; }
        public int Height { get; }
        readonly string[,,] cells;

        internal Model(int width,int depth,int height,int ux,int uz,int vx,int vz)
        {
            if(Math.Abs(ux)+Math.Abs(uz)!=1||Math.Abs(vx)+Math.Abs(vz)!=1||ux*vx+uz*vz!=0)
                throw new ArgumentException("Use two perpendicular cardinal directions.");
            Width=width;
            Depth=depth;
            Height=height;
            cells=new string[width,depth,height];
            for(int u=0;u<width;u++)
            for(int v=0;v<depth;v++)
                cells[u,v,0]=u==0||u==width-1 ? "log-placed-oak-"+Axis(vx)
                    : v==0||v==depth-1 ? "log-placed-oak-"+Axis(ux) : "planks-oak-"+Axis(vx);
        }

        internal string this[int u,int v,int h] { set => cells[u,v,h]=value; }

        // Compose overlaps first. The builder only sees one edit per occupied voxel.
        public IEnumerable<(int u,int v,int h,string path)> Blocks
        {
            get {
                for(int h=0;h<Height;h++)
                for(int v=0;v<Depth;v++)
                for(int u=0;u<Width;u++)
                    if(cells[u,v,h] is string path)yield return (u,v,h,path);
            }
        }
    }

    const string Post="log-placed-oak-ud";
    const string Crate="woodencrate-closed"; // vanilla closed crate mesh without a storage entity
    const string Shoe="metalblock-corroded-riveted-rusty-iron";
    const string Foot="stonebricks-granite";
    static string Axis(int x)=>x==0?"ns":"we";
    static string Face(int x,int z)=>x>0?"east":x<0?"west":z>0?"south":"north";
    // The glass pane variant gives the normal, unlike the plank grain axis.
    static string Window(int normalX)=>"glasspane-leaded-oak-"+(normalX==0?"ns":"ew");
    static int Kind(int style)=>style==3?3:(style%3+3)%3;
    public static string Describe(int style)=>Kind(style) switch {
        1=>"Timber shed, slate shingles and stacked logs",
        2=>"Buff brick granary, dark tile and baled cargo",
        3=>"Clinker brick shed, slate shingles and a banded storage tank",
        _=>"Red brick transit shed, clay tile and crated goods"
    };

    public static Model Warehouse(int ux,int uz,int vx,int vz,int style=0)
    {
        var m=new Model(15,11,11,ux,uz,vx,vz);
        int kind=Kind(style);
        string wall=kind==3?"claybricks-clinkerrough":kind==1?"planks-pine-ud":"brickcourse-eight-running-"+(kind==2?"cream":"red");
        string roof=kind==1||kind==3?"slate":kind==2?"blackclay":"redclay";
        string tie="debarkedlog-walnut-"+Axis(vx), plate="debarkedlog-walnut-"+Axis(ux);
        string sill=kind==2?"stonebricks-basalt":Foot;

        // A through aisle, two loading bays opposite each other and windows
        // inset between oak uprights. Keep the centre three blocks clear.
        foreach(int v in new[]{1,9}) {
            for(int u=1;u<=13;u++) {
                if(u<6||u>8) {
                    int bay=Math.Min(u,14-u);
                    m[u,v,1]=bay==1||bay==5?Foot:sill;
                    for(int h=2;h<=4;h++)
                        m[u,v,h]=bay==1||bay==5?Post:bay!=3&&h<4?Window(vx):wall;
                }
                m[u,v,5]=plate;
                if(u>=5&&u<=9)m[u,v,4]=plate;
            }
            int lip=v==1?0:10;
            foreach(int u in new[]{1,5,9,13}) {
                m[u,lip,4]=tie;
                m[u,lip,3]="plankslab-oak-up-free";
            }
            for(int u=6;u<=8;u++)m[u,lip,4]="plankslab-pine-up-free";
        }
        foreach(int u in new[]{1,13}) {
            for(int v=2;v<=8;v++) {
                m[u,v,1]=sill;
                int d=Math.Abs(v-5);
                for(int h=2;h<10-d;h++)
                    m[u,v,h]=h==5?tie:
                        (d==2&&h<=3)||(d==0&&h>=6&&h<=7)?Window(ux):
                        h>=6?(d==0?"debarkedlog-oak-ud":"planks-larch-ud"):
                        d==0?Post:wall;
            }
        }
        // Cross ties between the two wall plates. The roof variants name
        // the high edge of each slope. Both eaves project a full block.
        foreach(int u in new[]{5,9})
            for(int v=2;v<=8;v++)m[u,v,5]=tie;
        for(int u=0;u<m.Width;u++) {
            m[u,5,9]=plate;
            m[u,5,10]="slantedroofingridge-"+roof+"-"+Axis(ux)+"-free";
            for(int v=0;v<5;v++) {
                m[u,v,5+v]="slantedroofing-"+roof+"-"+Face(vx,vz)+"-free";
                m[u,10-v,5+v]="slantedroofing-"+roof+"-"+Face(-vx,-vz)+"-free";
            }
        }
        // Stock is deliberately kept out of the 3-wide loading aisle.
        foreach(int u in new[]{2,3,10,11,12})
        for(int v=5;v<=7;v++) {
            int top=1+(u+v+kind)%2;
            for(int h=1;h<=top;h++)
                m[u,v,h]=u<=3?Crate:Stock(kind,vx,h);
        }
        return m;
    }

    static string Stock(int kind,int alongX,int h)=>kind switch {
        1=>(h==3?"debarkedlog-pine-":"log-placed-pine-")+Axis(alongX),
        2=>"hay-normal-"+Axis(alongX),
        _=>Crate
    };

    public static Model Cargo(int ux,int uz,int vx,int vz,int style=0)
    {
        var m=new Model(5,4,4,ux,uz,vx,vz);
        int kind=Kind(style);
        if(kind==3) {
            // Static timber storage tank. Keep the front clear for a service
            // ladder and taper the corners with vertical half-block staves.
            for(int u=1;u<=3;u++)
            for(int v=1;v<=3;v++) {
                bool corner=u!=2&&v!=2;
                string stave=corner?"plankslab-oak-"+Face((2-u)*ux,(2-u)*uz)+"-free":"planks-oak-ud";
                m[u,v,1]=corner?stave:Shoe;
                m[u,v,2]=stave;
                m[u,v,3]=corner?stave:u==2&&v==2?"planks-walnut-"+Axis(ux):Shoe;
            }
            for(int h=1;h<=3;h++)m[2,0,h]="ladder-wood-oak-"+Face(vx,vz);
            m[0,2,1]=m[0,3,1]=m[0,3,2]=Crate;
            return m;
        }
        for(int u=0;u<5;u++)
        for(int v=1;v<4;v++) {
            int top=kind==1?(v==2?3:2):
                u==2?0:u<2?(v==2?2:1):v==1?1:u==3?3:2;
            for(int h=1;h<=top;h++)
                m[u,v,h]=kind==2&&u==0?Crate:Stock(kind,ux,h);
        }
        if(kind==1) {
            foreach(int u in new[]{0,4})m[u,0,1]="woodenfence-oak-empty-free";
        } else m[1,0,1]=Crate;
        return m;
    }

    public static Model Crane(int ux,int uz,int vx,int vz,int style=0)
    {
        var m=new Model(7,9,13,ux,uz,vx,vz);
        string boom="debarkedlog-oak-"+Axis(vx), axle="debarkedlog-oak-"+Axis(ux);
        string rim="planks-walnut-"+Axis(vx);
        // Splayed four-footed stand, bearing and walkable winding platform.
        foreach(int u in new[]{1,5})
        foreach(int v in new[]{3,7}) {
            m[u,v,1]=Foot;
            m[u,v,2]=Post;
        }
        for(int u=1;u<=5;u++)
        for(int v=3;v<=7;v++)
            m[u,v,3]=v==3||v==7?axle:u==1||u==5?boom:"planks-larch-"+Axis(vx);
        for(int h=1;h<=12;h++)m[3,5,h]=h==1?Foot:h==4||h==9?Shoe:Post;
        m[3,7,1]=Foot; m[3,7,2]=Post;
        for(int h=1;h<=3;h++)m[3,8,h]="ladder-wood-oak-"+Face(-vx,-vz);

        // Octagonal treadwheel cheeks on a shared transverse shaft.
        foreach(int u in new[]{1,5}) {
            for(int d=-1;d<=1;d++) {
                m[u,5+d,4]=rim;
                m[u,5+d,8]=rim;
                m[u,3,6+d]="planks-walnut-ud";
                m[u,7,6+d]="planks-walnut-ud";
            }
            m[u,5,5]=m[u,5,7]="lognarrow-placed-cypress-ud";
            m[u,4,6]=m[u,6,6]="plankslab-oak-down-free";
        }
        for(int u=0;u<=6;u++)m[u,5,6]=u==0||u==6?Shoe:axle;

        // Braced jib, counterweight, hoist cable and one static suspended load.
        for(int v=0;v<=8;v++)m[3,v,9]=v==0||v==5?Shoe:boom;
        for(int v=1;v<=4;v++) {
            m[3,v,9-v]="debarkedlog-larch-ud";
            m[3,v,10-v]=boom;
        }
        m[3,6,8]=boom;
        m[3,7,8]=m[3,8,8]="stonebricks-basalt";
        m[3,4,10]=m[3,6,10]=boom;
        m[3,5,12]="plankslab-walnut-down-free";
        for(int h=5;h<=8;h++)m[3,0,h]="ironfence-base-empty";
        m[3,0,4]=Kind(style)==2?"hay-normal-ud":Crate;
        return m;
    }
}
