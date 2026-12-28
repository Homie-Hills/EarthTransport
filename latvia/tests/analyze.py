"""Audit a FullCheck export using the native rail graph and measured line geometry."""
import sys,json,csv,collections,re,math,os,hashlib
from pathlib import Path
import networkx as nx
import numpy as np
import shapely as sh
root=Path(__file__).resolve().parents[1]
lab=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'/'LatviaFull'
def load(path):return json.loads(path.read_text(encoding='utf8'))
base=Path(sys.argv[1]) if len(sys.argv)>1 else lab/load(lab/'session.json')['world']/'FullCheck'
dest=Path(sys.argv[2]) if len(sys.argv)>2 else base/'audit'
dest.mkdir(parents=True,exist_ok=True)
def read(key):return load(base/(key+'.json'))
def table(key,rows):
 with (dest/(key+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]))
  writer.writeheader()
  writer.writerows(rows)
D=read('catalog') if (base/'catalog.json').exists() else load(root/'data'/'latvia.json')
S,L,A=D['stations'],D['links'],D['airports']
P=read('progress')
I={w['id']:w for w in read('index')}
R={r['Key']:r for r in P['railSites']+P['airports']}
T=read('traces')
assert len(I)==len(S)+len(A)+len(L) and len(T)==len(L)
decisions={}
for line in (base/'events.jsonl').read_text(encoding='utf8').splitlines():
 try:e=json.loads(line)
 except json.JSONDecodeError:continue
 decisions[e['id']]=e
def entry(code):
 w=I[code];r=R.get(w['key'],{})
 status=r.get('state','Pending')
 reason=r.get('Reason') or ''
 if status in ('Pending','Planned') and code in decisions and decisions[code]['state'] in ('Timeout','Blocked'):
  status=decisions[code]['state'];reason=decisions[code]['reason']
 return w,r,status,reason if status!='Placed' else ''
nodes=read('graph')
# A route must enter a switch from the correct direction. Each state is a directed rail edge.
edges=set()
turns=nx.DiGraph()
stops=collections.defaultdict(list)
names={t['name']:i for i,t in enumerate(S)}
physical=nx.Graph()
for n in nodes:
 b=tuple(n['pos'])
 if n['Name'] in names:stops[names[n['Name']]].append(b)
 for incoming,options in zip(n['edges'],n['turns'],strict=True):
  a=tuple(incoming)
  edges.add((b,a));physical.add_edge(a,b)
  turns.add_node((b,a))
  for out in options:turns.add_edge((a,b),(b,tuple(out)))
# Reachability masks on the component DAG cover every ordered pair without a route search per pair.
dag=nx.condensation(turns)
mapping=dag.graph['mapping']
reach=collections.defaultdict(int)
start=collections.defaultdict(set)
end={point:i for i,points in stops.items() for point in points}
for a,b in edges:
 k=mapping[a,b]
 if b in end:reach[k]|=1<<end[b]
 if a in end:start[end[a]].add(k)
for u in reversed(list(nx.topological_sort(dag))):
 for v in dag[u]:reach[u]|=reach[v]
mask=collections.defaultdict(int)
for i,starts in start.items():
 for k in starts:mask[i]|=reach[k]
def connected(i,j):return bool(mask[i]&(1<<j))
def mutual(i,j):return connected(i,j) and connected(j,i)
def real(i):return S[i]['kind'] not in ('loop','border')
planned=nx.Graph([(l['a'],l['b']) for l in L])
networks={}
if D.get('countries'):
 ids={t['uid']:i for i,t in enumerate(S)}
 for part in sorted(nx.connected_components(planned),key=len,reverse=True):
  uid,={S[i]['hub'] for i in part}
  assert ids[uid] in part
  hub=S[ids[uid]]['name']
  key={'Rīga Centrālā':'main','Muzejs':'museum'}.get(hub,uid)
  networks[key]=part,hub
else:
 main,museum=sorted(nx.connected_components(planned),key=len,reverse=True)
 networks={'main':(main,'Rīga Centrālā'),'museum':(museum,'Muzejs')}
membership={i:k for k,(part,hub) in networks.items() for i in part}
bridges={frozenset(e) for e in nx.bridges(planned)}
track=nx.Graph()
track.add_nodes_from(range(len(S)))
rows=[]
samples=[]
def xz(a):return a[0],a[2]
def sampled(line):
 return sh.line_interpolate_point(line,np.linspace(0,line.length,1+max(1,math.ceil(line.length/4))))
def gapcount(stats):
 m=re.search(r'(\d+) gaps?',stats or '')
 return int(m[1]) if m else None
polys={}
for k,l in enumerate(L):
 i,j=l['a'],l['b']
 code='L'+str(k)
 w,r,status,reason=entry(code)
 sa,sb=S[i]['name'],S[j]['name']
 assert w['dep1']==I['S'+str(i)]['key'] and w['dep2']==I['S'+str(j)]['key']
 fwd,rev=connected(i,j),connected(j,i)
 bad=mean=p95=peak=reverse=length=gaps=None
 if status=='Placed':
  r1=R[w['dep1']];r2=R[w['dep2']]
  first,last=('PortalS','PortalN') if l['ns'] else ('PortalE','PortalW')
  path=[r1[first],*(r['Nodes'] or []),r2[last]]
  gaps=gapcount(r['Stats'])
  if all(path):
   path=list(dict.fromkeys(map(tuple,path)))
   bad=sum((a,b) not in edges or (b,a) not in edges for a,b in zip(path,path[1:]))
   if bad==0 and fwd and rev:track.add_edge(i,j)
   actual=sh.LineString(list(map(xz,path)))
   polys[code]=list(actual.coords)
   reference=sh.LineString(T[w['key']])
   offsets=sh.distance(sampled(actual),reference)
   samples.extend(offsets)
   mean,p95,peak=map(lambda x:round(float(x),1),(offsets.mean(),np.percentile(offsets,95),offsets.max()))
   length=round(actual.length,1)
   if track.has_edge(i,j):track[i][j]['weight']=length+80
   # Omit parts of the trace covered by station interiors.
   a,b=sorted(reference.project(sh.Point(xz(point))) for point in (path[0],path[-1]))
   if b>a:
    sub=sh.line_interpolate_point(reference,np.linspace(a,b,1+math.ceil((b-a)/4)))
    reverse=round(float(sh.distance(sub,actual).max()),1)
 rows.append(dict(id=code,key=w['key'],station_a=sa,station_b=sb,status=status,forward=fwd,backward=rev,
     bridge=frozenset([i,j]) in bridges,gaps=gaps,unmatched_edges=bad,length=length,mean=mean,p95=p95,max=peak,shortcut=reverse,reason=reason))
table('sections',rows)
(dest/'actual.json').write_text(json.dumps(polys,separators=(',',':')),encoding='utf8')
stations=[]
airports=[]
controls=[(pt,geo) for l,row in zip(L,rows,strict=True)
          for pt,geo in zip(T[row['key']],l['trace'],strict=True)]
xy,ll=map(np.asarray,zip(*controls))
projection=[np.polyfit(ll[:,i],xy[:,i],1) for i in range(2)]
assert max(np.max(abs(np.polyval(c,ll[:,i])-xy[:,i])) for i,c in enumerate(projection))<0.02
for code,group,result in [('S',S,stations),('A',A,airports)]:
 for i,t in enumerate(group):
  id=code+str(i)
  w,r,status,reason=entry(id)
  placed=status=='Placed'
  target=[np.polyval(c,val) for c,val in zip(projection,t['coord'])]
  row=dict(id=id,key=w['key'],name=t['name'],kind=t['kind'],status=status,x=r.get('X'),z=r.get('Z'),
           mapped_offset=round(math.dist(target,(r['X'],r['Z'])),1) if placed else None,
           survey_shift=round(math.hypot(w['x']-r['X'],w['z']-r['Z']),1) if placed else None,reason=reason)
  if code=='S':
   network=membership[i]
   part,hub=networks[network]
   anchor=names[hub]
   row.update(network=network,platforms=len(stops[i]),links=track.degree(i),
              expected=planned.degree(i),from_hub=connected(anchor,i) if anchor!=i else bool(stops[i]),
              to_hub=connected(i,anchor) if anchor!=i else bool(stops[i]),
              other_stops_direct=sum(connected(i,j) for j in part if i!=j and real(j)))
  result.append(row)
table('sites',stations)
table('airfields',airports)
def count(items):return dict(collections.Counter(t['status'] for t in items))
def report(group):
 ids=sorted(i for i in group if real(i))
 ready=[i for i in ids if stops[i]]
 phys=sorted([len({end[b] for b in comp if b in end and end[b] in ids}) for comp in nx.connected_components(physical)],reverse=True)
 return dict(total=len(ids),named=len(ready),components=[n for n in phys if n],
     direct_pairs=sum(connected(i,j) for i in ready for j in ready if i!=j),expected=len(ids)*(len(ids)-1),
     hub_return=sum(stations[i]['from_hub'] and stations[i]['to_hub'] for i in ids))
def connections(group,hub):
 ids={i for i in group if real(i)}
 components=sorted((sorted(S[i]['name'] for i in part&ids) for part in nx.connected_components(track) if part&ids),key=len,reverse=True)
 reached=nx.node_connected_component(track,names[hub])&ids if stops[names[hub]] else set()
 return dict(hub=hub,reached=len(reached),missing=sorted(S[i]['name'] for i in ids-reached),groups=components)
connectivity={k:connections(part,hub) for k,(part,hub) in networks.items()}
(dest/'connectivity.json').write_text(json.dumps(connectivity,ensure_ascii=False,indent=2),encoding='utf8')
summary=dict(timestamp=P['at'],generation_complete=P['final'] and P['total']==len(I) and P['decided']==len(I),graph_nodes=len(nodes),registered_nodes=P['nodes'],
 named=count([s for i,s in enumerate(stations) if real(i)]),support=count([s for i,s in enumerate(stations) if not real(i)]),
 sections=count(rows),airports=count(airports),**{k:report(part) for k,(part,hub) in networks.items()},
 checked_links=track.number_of_edges(),reported_gaps=sum(r['gaps'] or 0 for r in rows),
 connected_with_transfers={k:v['reached'] for k,v in connectivity.items()},
 offsets=dict(mean=round(float(np.mean(samples)),1),median=round(float(np.median(samples)),1),
              p95=round(float(np.percentile(samples,95)),1),max=round(float(max(samples)),1),
              within20=round(float(np.mean(np.array(samples)<=20)*100),1)) if samples else {})
shifts=[s['mapped_offset'] for i,s in enumerate(stations) if real(i) and s['mapped_offset'] is not None]
if shifts:
 summary['named_offsets']=dict(median=round(float(np.median(shifts)),1),p95=round(float(np.percentile(shifts,95)),1),max=max(shifts))
# Propose through legs for stations beyond a switch or reversal. Test each
# suggested leg with FindRoute on the next reload before using it for directions.
legs=set()
for group,hub in networks.values():
 anchor=names[hub]
 for i,path in nx.single_source_dijkstra_path(track,anchor).items():
  if not real(i) or i==anchor:continue
  pos=0
  while pos<len(path)-1:
   options=[j for j in range(pos+1,len(path)) if mutual(path[pos],path[j])]
   if not options:break
   j=max((v for v in options if real(path[v])),default=max(options))
   pair=path[pos],path[j]
   if not planned.has_edge(*pair) and (anchor not in pair or not real(path[j])):
    legs.add(tuple(sorted(S[v]['name'] for v in pair)))
   pos=j
if D.get('countries'):
 # For the regional pilot find potential transfers outside the shortest physical path.
 # The game still has to verify each proposed pair during the separate reload pass.
 for group,hub in networks.values():
  anchor=names[hub]
  pending={i for i in group if i!=anchor and real(i)}
  parents={anchor:None}
  layer=[anchor]
  while layer and pending:
   following=[]
   for u in layer:
    for v in sorted(group-parents.keys()):
     if mutual(u,v):
      parents[v]=u
      pending.discard(v)
      following.append(v)
   layer=sorted(following,key=lambda i:(not real(i),i))
  used=set(parents.values())
  for v,u in parents.items():
   if u is None or (u==anchor and real(v)) or planned.has_edge(u,v):continue
   if real(v) or v in used:
    legs.add(tuple(sorted((S[v]['name'],S[u]['name']))))
 # Through service to the last named domestic neighbour is a distinct crossing test.
 for e in L:
  v,w=e['a'],e['b']
  if S[v]['country']==S[w]['country']:continue
  if S[w]['kind']=='border':v,w=w,v
  for u in planned[v]:
   if u!=w and real(u):legs.add(tuple(sorted((S[u]['name'],S[w]['name']))))
(dest/'legs.json').write_text(json.dumps(sorted(legs),ensure_ascii=False),encoding='utf8')
if (base/'routes.json').exists():
 native=read('routes')
 assert all(native[2*i]['a']==row['station_a'] and native[2*i]['b']==row['station_b'] for i,row in enumerate(rows))
 table('route-search',native)
 summary['native']={kind:dict(passed=sum(bool(r['ok']) for r in native if r['kind']==kind),total=sum(r['kind']==kind for r in native)) for kind in ('journey','section','leg')}
 summary['native']['both_directions']=sum(bool(native[2*i]['ok'] and native[2*i+1]['ok']) for i in range(len(rows)))
 # A journey may restart from another platform of the same named site.
 # Only use actual successful native route searches, with both directions tested.
 service=nx.Graph()
 service.add_nodes_from(names)
 # Prioritize fewer transfers, then shorter distance. No simple path can
 # outweigh one extra change using only the sampled route lengths.
 change_cost=1+sum(r['length'] or 0 for r in native)
 for a,b in zip(native[::2],native[1::2],strict=True):
  assert (a['a'],a['b'])==(b['b'],b['a'])
  if a['ok'] and b['ok']:
   distance=max(a['length'],b['length'])
   service.add_edge(a['a'],a['b'],weight=change_cost+distance,distance=distance)
 trips=[]
 for group,hub in networks.values():
  paths=nx.single_source_dijkstra_path(service,hub) if stops[names[hub]] else {}
  for i in sorted(group):
   if not real(i):continue
   stop=S[i]['name']
   path=paths.get(stop,[])
   trips.append(dict(hub=hub,station=stop,reachable=bool(path),direct=bool(path) and (stop==hub or service.has_edge(stop,hub)),
                     blocks=round(sum(service[a][b]['distance'] for a,b in zip(path,path[1:]))) if path else None,
                     changes=max(len(path)-2,0) if path else None,itinerary=' → '.join(path)))
 table('journeys',trips)
 summary['native']['reachable_with_changes']=sum(t['reachable'] for t in trips)
 summary['native']['most_changes']=max((t['changes'] or 0 for t in trips))
 if (base/'blocks.json').exists():
  survey=read('blocks')
  points=sorted(','.join(map(str,n['pos'])) for n in nodes)
  digest=hashlib.sha256('\n'.join(points).encode()).hexdigest().upper()
  absent={tuple(v['pos']) for v in survey['absent']}
  served=set(physical.nodes)|set(end)
  summary['saved_blocks']=dict(columns=survey['columns'],checked=survey['checkedNodes'],
      missing=len(absent),in_use=len(served),missing_in_use=len(served&absent),
      matching_coordinates=digest==survey.get('coordinates'))
(dest/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
print(json.dumps(summary,ensure_ascii=False))
