"""Audit the exact country payload, reference codes, graph, projections and ODbL data."""
import json,sys,math,collections,zipfile,hashlib,os,networkx as nx
from pathlib import Path
from shapely.geometry import LineString,Point,shape
root=Path(__file__).resolve().parent
raw=(root/'data'/('latvia-revised.json' if '--revised' in sys.argv else 'latvia.json')).read_bytes()
data=json.loads(raw)
stations,airports,lines=[data[x] for x in ['stations','airports','links']]
assert len({s['name'] for s in stations})==len(stations)
assert len({a['code'] for a in airports})==len(airports)
assert len({tuple(t['build']) for t in stations+airports})==len(stations+airports)
assert all(a['length']>=250 for a in airports)
graph=nx.Graph()
exits=set()
length=0
for l in lines:
 i,j=l['a'],l['b']
 ns=l['ns']
 assert (i,ns,1) not in exits and (j,ns,-1) not in exits
 assert (stations[j]['build'][ns]-stations[i]['build'][ns])*(1-2*ns)*11133>130
 exits.update([(i,ns,1),(j,ns,-1)])
 assert l['ways'] and len(l['trace'])>=2
 assert not graph.has_edge(i,j)
 graph.add_edge(i,j)
 length+=sum(math.hypot((a[0]-b[0])*111.32*math.cos(math.radians(a[1])),(a[1]-b[1])*111.32) for a,b in zip(l['trace'],l['trace'][1:]))
current=[i for i,s in enumerate(stations) if s['kind'] in ('station','halt','stop')]
assert all(i in graph for i in current)
components=sorted(nx.connected_components(graph),key=len,reverse=True)
assert len(components)==2
assert set(stations[i]['name'] for i in components[1])=={'Pludmale','Muzejs','Kalns','Priedes'}
assert sum(i in components[0] for i in current)==202
assert len(current)==206
assert len(airports)==59
assert len(lines)==477
assert len(stations)==475
assert len(graph)==len(stations)
assert not any(s['kind'] in ('closed','legacy') for s in airports+stations)
for a in stations+airports:
 assert 20.8<a['build'][0]<28.3 and 55.6<a['build'][1]<58.2
if len(sys.argv)>1 and not sys.argv[1].startswith('--'):
 osm=Path(sys.argv[1])
 border=shape(json.loads((osm/'72594.json').read_text()))
 assert all(border.covers(Point(s['coord'])) for s in airports+stations if s['kind']!='border')
 import csv
 with open(osm/'airports.csv',encoding='utf-8-sig') as source:
  fixed={r['ident'] for r in csv.DictReader(source) if r['iso_country']=='LV' and r['type'] in ('small_airport','medium_airport','large_airport')}
 assert fixed<={s['code'] for s in airports}
 print('OurAirports fixed-wing records matched',len(fixed))
print('Network components',list(map(len,components)))
print('Estimated source trace km',round(length,1))
print('Rail sites',collections.Counter(s['kind'] for s in stations))
print('Airfields',collections.Counter(s['kind'] for s in airports))
print('Airport shifts',sum(a['shift']>0 for a in airports),'max',max(a['shift'] for a in airports))
print('Connected stations and halts',len(current),'support sites',len(stations)-len(current))
print('Sections',len(lines),'unique directional exits',len(exits))
print('Payload SHA256',hashlib.sha256(raw).hexdigest())
print('PASS')

