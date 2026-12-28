"""Join national rail graphs, assign station exits and airfields, preserve the pilot."""
import argparse
import csv
import json
import math
import pickle
from collections import Counter
import networkx as nx
import shapely as sh
from extract import CACHE, ROOT, source, depots
from rail import connect, ll, xy
import layout
import topology

read=source.read
b=source.b

def frontier(H,S,areas,pair,refs):
    a,c=pair[:2],pair[2:]
    count=0
    for item in read(CACHE/(pair+"-transit.json")):
        u,v=(refs.get((item["tag"],item[k])) for k in ("src","dst"))
        if u is not None and v is not None and not H.has_edge(u,v):
            print("Restored frontier transit",pair,item["names"],flush=True)
            connect(H,u,v,item["path"],item["ways"])
    for item in read(CACHE/(pair+".json")):
        u,v=refs.get((a,item["src"])),refs.get((c,item["dst"]))
        if u is None or v is None:
            raise ValueError(("unknown crossing",pair,item["names"],u,v))
        path,ways=item["path"],item["ways"]
        if H.has_edge(u,v):continue
        assert any(ways)
        at=next((i for i,p in enumerate(path) if sh.intersects_xy(areas[c],*ll(p))),None)
        if at is None:raise ValueError(("no boundary",item["names"]))
        # Retain a real point at the boundary where both sides have room.
        good=[i for i in range(1,len(path)-1) if any(ways[:i]) and any(ways[i:]) and
              min(math.dist(path[i],q) for q in (path[0],path[-1]))>=165]
        if not good:
            connect(H,u,v,path,ways)
            H[u][v]["crossing"]=ll(path[at])
        else:
            j=min(good,key=lambda i:math.dist(path[i],path[at]))
            key="border-"+pair+"-"+str(count)
            tag=a if sh.intersects_xy(areas[a],*ll(path[j])) else c
            S[key]=dict(name=a+" · "+c+" · "+item["names"][0]+" / "+item["names"][1],
                        kind="border",p=path[j],country=tag,ref="")
            connect(H,u,key,path[:j+1],ways[:j])
            connect(H,key,v,path[j:],ways[j:])
        count+=1
    print(pair,count,"crossings",flush=True)

def join(out,tags):
    out.mkdir(exist_ok=True, parents=True)
    old=read(source.BASE/"network.json")
    stations=old["stations"]
    H,S,omissions=nx.Graph(),{},[]
    areas,air,refs={},{},{}
    for tag in tags:
        areas[tag]=sh.geometry.shape(read(CACHE/(tag+".json"))["polygons"][tag])
        sh.prepare(areas[tag])
        air[tag]=read(CACHE/(tag+"-air.json"))
        # Trusted, locally generated intermediate from extract.py.
        with (CACHE/(tag+".pkl")).open("rb") as f:
            g,sites,missing=pickle.load(f)
        omissions.extend(missing)
        for k,s in sites.items():
            key=tag+str(k)
            refs[tag,s["ref"]]=key
            S[key]=s
            H.add_node(key)
        for i,j,e in g.edges(data=True):
            H.add_edge(tag+str(i),tag+str(j),**dict(e,start=tag+str(e["start"])))
        del g,sites
    for pair in ["PLCZ","PLSK","CZSK","PLDE","CZDE"]:
        if pair[:2] in tags and pair[2:] in tags:frontier(H,S,areas,pair,refs)
    topology.anchor(H,S,stations)
    hubs=sorted(set(t["hub"] for t in stations))
    islands=[]
    for group in sorted(nx.connected_components(H),key=lambda g:-len(g)):
        if any("old" in S[i] for i in group):continue
        if len(group)==1:
            i=next(iter(group))
            s=S.pop(i)
            H.remove_node(i)
            omissions.append([s["ref"],s["name"],"isolated track with no second station"])
        else:
            islands.append(min(group,key=lambda k:(S[k]["kind"]!="station",-H.degree(k),S[k]["ref"],k)))
    print("Separate groups",len(islands),[(S[i]["name"],len(nx.node_connected_component(H,i))) for i in islands[:10]],flush=True)
    topology.forks(H,S)
    segments=topology.split(H,S)
    ids=read(ROOT.parent/"central/data/ids.json")
    nextid=max(ids.values())
    def number(uid):
        nonlocal nextid
        if uid not in ids:
            nextid+=1
            ids[uid]=nextid
        return ids[uid]
    names={s["name"] for s in stations}
    new=[]
    for i,s in S.items():
        if "old" in s:continue
        name=s["name"]
        if name in names:
            s.setdefault("aliases",[]).append(name)
            name+=" ("+s["country"]+")"
            if name in names:name+=" "+(s["ref"] or i)
        names.add(name)
        key=s["ref"] or s["kind"]+"-"+"-".join(map(str,ll(s["p"])))
        uid=s["country"]+"/"+key
        s.update(name=name,uid=uid,sid=number(uid))
        new.append(s)
    hubs.extend(S[i]["uid"] for i in islands)
    links=layout.place(S,segments,stations)
    print("Planning airfields",flush=True)
    airports=source.place_fields(old,new,links,areas,air,number)
    packs=[dict(country=t,stations=[s for s in stations+new if s["country"]==t],
                airports=[a for a in old["airports"]+airports if a["country"]==t],links=[])
           for t in sorted(set(old["countries"])|set(areas))]
    edges=[dict(e,a=stations[e["a"]]["uid"],b=stations[e["b"]]["uid"]) for e in old["links"]]
    byid={s["uid"]:s for s in stations+new}
    short={}
    for e in links:
        a,c=byid[e["a"]],byid[e["b"]]
        if a["country"]==c["country"] or "border" in (a["kind"],c["kind"]):continue
        # A short direct crossing or a section split by a passing loop.
        entry=next((p for p in e["trace"] if sh.intersects_xy(areas[c["country"]],*p)),None)
        if entry is None:raise ValueError(("crossing lacks anchor",a["name"],c["name"]))
        short[frozenset((e["a"],e["b"]))]=entry
    plan,groups=b.assemble(packs,edges+links,hubs,old["prime"],direct_crossings=short)
    assert plan["stations"][:len(stations)]==stations
    assert plan["airports"][:len(old["airports"])]==old["airports"]
    assert [e for e in plan["links"] if max(e["a"],e["b"])<len(stations)]==old["links"]
    land=read(ROOT.parent/"baltic/data/borders.json")
    land.update({tag:sh.geometry.mapping(v.simplify(.002)) for tag,v in areas.items()})
    for name,obj in [("network",plan),("land",land),("ids",ids)]:
        (out/(name+".json")).write_text(b.canonical(obj),encoding="utf8")
    with (out/"omissions.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["ref","name","reason"])
        w.writerows(omissions)
    print(plan["revision"],len(new),"new sites",len(links),"new links",len(airports),"new airfields",len(groups),"components",flush=True)
    inv,rows,sources=depots.screen(plan,lambda tag:depots.evidence(CACHE,tag))
    for name,obj in [("facilities",inv),("extracts",sources)]:
        (out/(name+".json")).write_text(b.canonical(obj),encoding="utf8")
    with (out/"screening.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(inv),"depot candidates",Counter(x["uid"][:2] for x in inv))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--trial",action="store_true")
    args=parser.parse_args()
    join(CACHE/"trial" if args.trial else ROOT/"data",["PL","CZ","SK"]+([] if args.trial else ["DE"]))
