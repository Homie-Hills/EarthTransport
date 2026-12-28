"""Compile stable, independent national packs and explicit international links."""
import hashlib, json, math, re
from pathlib import Path
import networkx as nx
from scipy.spatial import cKDTree

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
LV=ROOT.parent/'latvia'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def canonical(d):return json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def require(ok,why):
    if not ok:raise ValueError(why)
def sitekey(s):return s['ref'] or s['name']
def lvpack():
    d=read(LV/'data/latvia-revised.json')
    # These identities are frozen to the original save. Never renumber after sorting.
    legacy=read(DATA/'legacy-ids.json')
    fields=read(DATA/'airfield-surveys.json')
    for s in d['stations']:
        s['sid']=legacy['stations'][sitekey(s)]
        s['uid']='LV/'+sitekey(s)
    for a in d['airports']:
        a['sid'],a['cell']=legacy['airports'][a['code']]
        a['uid']='LV/air/'+a['code']
        a.update(fields.get(a['code'],{}))
    for e in d['links']:
        for k in 'ab':e[k]=d['stations'][e[k]]['uid']
    return dict(country='LV',**d)
def assemble(packs,joins,groups,prime,*,direct_crossings=None):
    stations,fields,edges=[],[],[]
    used=set()
    for p in sorted(packs,key=lambda r:r['country']):
        tag=p['country']
        require(re.fullmatch('[A-Z]{2}',tag) and tag not in used,'Duplicate or invalid country code')
        used.add(tag)
        for src,dst in [('stations',stations),('airports',fields)]:
            for s in p[src]:
                require(s['uid'].startswith(tag+'/') and 0<s['sid']<2**31,'Invalid permanent ID')
                for attr in ('coord','build'):
                    x,y=s[attr]
                    require(-180<x<180 and -90<y<90,'Invalid position '+s['uid'])
                dst.append(dict(s,country=tag))
        edges.extend(p['links'])
    for entries in [stations,fields]:
        entries.sort(key=lambda s:s['sid'])
        require(len({s['sid'] for s in entries})==len(entries),'Reused native ID')
    require(len({s['uid'] for s in stations+fields})==len(stations)+len(fields),'Duplicate UID')
    require(len({s['name'] for s in stations})==len(stations),'Ambiguous rail name, qualify it with a region')
    refs=[s['ref'] for s in stations if s.get('ref')]
    require(len(set(refs))==len(refs),'Duplicate source rail object')
    require(len({tuple(s['cell']) for s in fields})==len(fields),'Duplicate airfield grid key')
    require(len({s['code'].casefold() for s in fields})==len(fields),'Duplicate airport code')
    for a in fields:
        require(len(a['cell'])==2 and all(isinstance(n,int) for n in a['cell']) and 250<=a['length']<=400,'Invalid runway or grid key')
    coords=[(s['build'][0]*11133.16,s['build'][1]*11132.62) for s in stations]
    require(not cKDTree(coords).query_pairs(80),'Overlapping station centres')
    lookup={s['uid']:i for i,s in enumerate(stations)}
    ports=set()
    graph=nx.Graph()
    graph.add_nodes_from(range(len(stations)))
    result=[]
    for link in edges+joins:
        i,j=lookup[link['a']],lookup[link['b']]
        ns=link['ns']
        require(ns in (0,1) and i!=j and not graph.has_edge(i,j),'Duplicate or invalid link')
        for port in [(i,ns,1),(j,ns,-1)]:
            require(port not in ports,'Two lines use the same station exit at '+stations[port[0]]['name'])
            ports.add(port)
        require((coords[j][ns]-coords[i][ns])*(1-2*ns)>130,'Insufficient longitudinal clearance')
        trace=link['trace']
        require(link['ways'] and len(trace)>=2,'Missing source trace')
        require(all(-180<x<180 and -90<y<90 for x,y in trace),'Invalid point')
        if stations[i]['country']!=stations[j]['country']:
            # Short international sections can cross a surveyed boundary between
            # two named platforms without space for a third installation.
            direct=(direct_crossings or {}).get(frozenset((stations[i]['uid'],stations[j]['uid'])))
            require(stations[i]['kind']=='border' or stations[j]['kind']=='border' or
                    (direct is not None and direct in trace), 'Unanchored border crossing')
            for k,t in [(i,trace[0]),(j,trace[-1])]:
                require(math.dist(stations[k]['coord'],t)*11133<25,'International trace misses anchor')
        graph.add_edge(i,j)
        result.append(dict(link,a=i,b=j))
    # Explicitly declare even intentional islands such as the museum railway.
    by_hub={lookup[k]:k for k in groups}
    components=[]
    for group in nx.connected_components(graph):
        hubs=group & by_hub.keys()
        require(len(hubs)==1,'Unexpected component at '+stations[min(group)]['name'])
        hub=by_hub[next(iter(hubs))]
        for i in group:stations[i]['hub']=hub
        components.append((hub,len(group)))
    require(all(uid in lookup or any(a['uid']==uid for a in fields) for uid in prime),'Unknown priming target')
    # Canonical port order makes output independent of the order in which packs are supplied.
    result.sort(key=lambda e:(stations[e['a']]['sid'],e['ns']))
    doc=dict(countries=sorted(used),stations=stations,links=result,airports=fields,prime=prime)
    doc['revision']=hashlib.sha256(canonical(doc).encode()).hexdigest()
    return doc,components

def build():
    manifest=read(DATA/'manifest.json')
    packs=[lvpack()]+[read(DATA/name) for name in manifest['packs']]
    joins=[]
    for c in manifest['connections']:
        route=read(DATA/c['file'])
        require(c['a'].split('/',1)[1]==route['start'] and c['b'].split('/',1)[1]==route['end'],'Mismatched trace references')
        joins.append(dict(a=c['a'],b=c['b'],ns=c['ns'],trace=route['trace'],ways=route['ways']))
    return assemble(packs,joins,manifest['hubs'],manifest['prime'])

if __name__=='__main__':
    doc,components=build()
    (DATA/'network.json').write_text(canonical(doc),encoding='utf8')
    print(doc['countries'],components,len(doc['links']),'sections',len(doc['airports']),'airfields',doc['revision'][:12])
