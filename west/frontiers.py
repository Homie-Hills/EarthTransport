"""Rebuild a band across each shared border before connecting the national graphs."""
import json
import itertools
import sys
import numpy as np
import shapely as sh
from extract import CACHE,load,source
from rail import rail_graph,path_from,ll

def build(a,b):
    left,la=load(a)
    right,lb=load(b)
    # Use national boundaries to limit the graph. Discover connections from
    # continuous track across both extracts, never from city proximity.
    radius=.36 if a+b=="PLSK" else .23
    band=la.simplify(.003).buffer(radius).intersection(lb.simplify(.003).buffer(radius))
    mask=la.union(lb).intersection(band)
    sh.prepare(mask)
    combined={"rows":[],"areas":[]}
    for obj in left,right:
        points=np.array([r[2][0] for r in obj["rows"]])
        combined["rows"].extend(itertools.compress(obj["rows"], sh.intersects_xy(mask,*points.T)))
        combined["areas"].extend(obj["areas"])
    graph,sites,_,_=rail_graph(combined,mask,a+b,[])
    sh.prepare(la)
    sh.prepare(lb)
    country={k:a if sh.intersects_xy(la,*ll(s["p"])) else b for k,s in sites.items()}
    paths=[]
    transits=[]
    for u,v in graph.edges:
        if country[u]==country[v]:
            # Some approaches cross the frontier twice between stops. Neither
            # national graph can see the whole track (e.g. Plesná to Vojtanov).
            pts,ways=path_from(graph,u,v)
            other=lb if country[u]==a else la
            if sum(sh.intersects_xy(other,*np.asarray([ll(p) for p in pts]).T))>=2:
                transits.append(dict(tag=country[u],src=sites[u]["ref"],dst=sites[v]["ref"],
                                     path=pts,ways=ways,names=[sites[u]["name"],sites[v]["name"]]))
            continue
        if country[u]!=a:u,v=v,u
        pts,ways=path_from(graph,u,v)
        paths.append(dict(src=sites[u]["ref"],dst=sites[v]["ref"],path=pts,ways=ways,
                          names=[sites[u]["name"],sites[v]["name"]]))
    (CACHE/(a+b+"-transit.json")).write_text(source.b.canonical(transits),encoding="utf8")
    (CACHE/(a+b+".json")).write_text(source.b.canonical(paths),encoding="utf8")
    print(a,b,len(paths),[p["names"] for p in paths],flush=True)

if __name__=="__main__":
    for pair in sys.argv[1:]:
        build(pair[:2],pair[2:])
