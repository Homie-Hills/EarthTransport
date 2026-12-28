"""Trace one extension across the border, using only mapped rail edges."""
import argparse
import json
import math
from pathlib import Path
import networkx as nx

def meters(a,b):
    return 111320*math.hypot((a[0]-b[0])*math.cos(math.radians((a[1]+b[1])/2)),a[1]-b[1])

def trace(rows,start,stop_ref,radius=.12):
    target=next(c[0] for ref,t,c in rows if ref==stop_ref and t.get('railway') in ('station','halt','stop'))
    limits=[(min(a,b)-radius,max(a,b)+radius) for a,b in zip(start,target)]
    graph=nx.Graph()
    for ref,t,pts in rows:
        if t.get('railway') not in ('rail','narrow_gauge') or t.get('service')=='crane':continue
        prev=None
        for q in pts:
            if not all(lo<=v<=hi for (lo,hi),v in zip(limits,q)):
                prev=None
                continue
            p=tuple(q)
            if prev and prev!=p:
                cost=meters(prev,p)*(1.8 if t.get('service') else 1)
                if not graph.has_edge(prev,p) or graph[prev][p]['cost']>cost:
                    graph.add_edge(prev,p,cost=cost,way=ref)
            prev=p
    if tuple(start) not in graph:raise ValueError('Border must match an actual rail node')
    stop=min(nx.node_connected_component(graph,tuple(start)),key=lambda p:meters(p,target))
    if meters(stop,target)>80:raise ValueError('No connected track near target')
    path=nx.shortest_path(graph,tuple(start),stop,weight='cost')
    ways=list(dict.fromkeys(graph[a][b]['way'] for a,b in zip(path,path[1:])))
    if not ways:raise ValueError('Empty path')
    return dict(coord=target,build=stop,trace=path,ways=ways)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('osm',type=Path)
    parser.add_argument('border_ref')
    parser.add_argument('target_ref')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    base=Path(__file__).resolve().parents[1]/'latvia/data/latvia-revised.json'
    anchor,=[s for s in json.loads(base.read_text(encoding='utf8'))['stations'] if s['kind']=='border' and s['ref']==args.border_ref]
    result=trace(json.loads(args.osm.read_text(encoding='utf8')),anchor['coord'],args.target_ref)
    result.update(start=args.border_ref,end=args.target_ref)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(len(result['trace']),'rail points on',len(result['ways']),'OSM ways')
