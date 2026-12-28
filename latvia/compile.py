import sys,os,json,csv,math,collections,heapq
from pathlib import Path
import shapely as sh
from shapely.geometry import Point, LineString,shape
from scipy.spatial import cKDTree
import networkx as nx
out=Path(__file__).resolve().parent/'data'
os.chdir(sys.argv[1])
border=shape(json.load(open('72594.json')))
sh.prepare(border)
rows=json.load(open('osm.json'))
def xy(p):return ((p[0]-24)*11133.16,(57-p[1])*11132.62)
def ll(p):return [round(24+p[0]/11133.16,7),round(57-p[1]/11132.62,7)]
def dist(a,b):return math.hypot(.55*(a[0]-b[0]),a[1]-b[1])
def center(c):return xy(LineString(c).centroid.coords[0] if len(c)>1 else c[0])
from functools import lru_cache
@lru_cache(None)
def inside(p):return sh.intersects_xy(border,*ll(p))
def dump(name,doc): (out/name).write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':')),encoding='utf8')
d=math.dist
G=nx.Graph()
S=[];stops=[];aer=[];rwy=[]
for i,t,c in rows:
 k=t.get('railway')
 if k in ('rail','narrow_gauge') and t.get('usage')!='crane' and t.get('service')!='crane':
  pts=[xy(p) for p in c]
  for a,b in zip(pts,pts[1:]):
   if a!=b:G.add_edge(a,b,w=dist(a,b)*(1.8 if t.get('service') else 1),service=bool(t.get('service')),ref=i,usage=t.get('usage'))
 elif k in ('station','halt','stop') and t.get('name') and inside(p:=center(c)):
  name=t['name'].replace('GULBENE - ALŪKSNE Bānītis','Alūksne').replace('Rīgas Centrālā stacija','Rīga Centrālā')
  (stops if k=='stop' else S).append((name,p,i,k))
 elif t.get('aeroway') in ('aerodrome','airstrip') and inside(p:=center(c)):aer.append((t.get('name'),p,i))
 elif t.get('aeroway')=='runway' and len(c)>1 and inside(p:=center(c)):
  line=LineString(list(map(xy,c)))
  if line.is_ring:
   pts=list(line.minimum_rotated_rectangle.exterior.coords)
   a,b=max(zip(pts,pts[1:]),key=lambda ab:dist(*ab))
  else:a,b=line.coords[0],line.coords[-1]
  rwy.append((dist(a,b),p,i,abs(a[0]-b[0])>abs(a[1]-b[1]),t.get('surface','')))
for id in [6784532,147154,18496718]:
 geom=shape(json.load(open(f'{id}.json')))
 if border.covers(geom.centroid):aer.append(({6784532:'M-Sola',147154:'RIX',18496718:'Jūrmala'}[id],xy(geom.centroid.coords[0]),'r'+str(id)))
for name,p,i,k in stops:
 if not any(name==s[0] and dist(p,s[1])<200 for s in S):S.append((name,p,i,k))
G.remove_nodes_from([u for comp in list(nx.connected_components(G)) if len(comp)<20 for u in comp])
# Intersect the rail centre lines with Latvia's national boundary.
ends={}
for u,v,e in list(G.edges(data=True)):
 if e['service'] or inside(u)==inside(v):continue
 end=u if inside(u) else v
 if not any(dist(end,s)<80 for s in ends):

  ends[end]=dict(name="Robeža "+str(len(ends)+1),p=end,ref=e['ref'],kind="border")
nodes=list(G)
tree=cKDTree([(p[0]*.55,p[1]) for p in nodes])
stations={}
for name,p,i,k in sorted(S,key=lambda s:(s[0],-s[1][0])):
 if name=='Baltava':continue
 a=min((nodes[j] for j in tree.query((p[0]*.55,p[1]),k=50)[1]),key=lambda u:dist(p,u)+12*all(e['service'] for e in G[u].values()))
 if dist(a,p)>25:print('offset',name,dist(a,p))
 if dist(a,p)>100:a=p
 if any(dist(p,s['p'])<100 and name==s['name'] for s in stations.values()):print('duplicate',name);continue
 if a in stations and name!='Kārsava':continue
 stations[a]=dict(name=name,p=p,ref=i,kind=k)
print(len(stations),len(G),len(aer))
components=list(nx.connected_components(G))
for comp in sorted(components,key=len,reverse=True):
 names=[s['name'] for a,s in stations.items() if a in comp]
 if names:print(len(comp),len(names),names[:12])


# Find possible rail connections from adjacent station catchments on the OSM graph.
for end,rec in ends.items():
 if min(dist(end,s) for s in stations)>80:stations[end]=rec
# Connect all tracks at each station to the same passenger or freight hub.
for a,s in stations.items():
 if a not in G:continue
 for n in tree.query_ball_point((a[0]*.55,a[1]),r=9):
  b=nodes[n]
  if a!=b and not G.has_edge(a,b):G.add_edge(a,b,w=dist(a,b),ref='platform')
for a in list(G):
 if not inside(a):G.remove_node(a)
lengths,paths=nx.multi_source_dijkstra(G,[a for a in stations if a in G],weight='w')
options={}
for a,b,attr in G.edges(data=True):
 if a not in paths:continue
 s,t=paths[a][0],paths[b][0]
 if s==t:continue
 w=lengths[a]+lengths[b]+attr['w']
 key=tuple(sorted((s,t)))
 if w<options.get(key,(math.inf,))[0]:options[key]=(w,paths[a]+paths[b][::-1])
H=nx.Graph()
name=lambda u:stations[u]['name']
for w,p in sorted(options.values()):
 a,b=p[0],p[-1]
 if any(any(dist(u,s)<12 for s in stations if s!=a and s!=b) for u in p[::8][1:-1]):continue
 if a in H and b in H and nx.has_path(H,a,b) and nx.shortest_path_length(H,a,b,weight='w')<w*1.45:continue
 H.add_edge(a,b,w=w,path=p)
# Fixed-wing sites, use closed records to identify inactive sites for exclusion
air=[]
for a in csv.DictReader(open('airports.csv',encoding='utf-8-sig')):
 if a['iso_country']!='LV' or a['type'] in ('heliport','balloonport','seaplane_base'): continue
 p=xy((float(a['longitude_deg']),float(a['latitude_deg'])))
 air.append(dict(name=a['name'],p=p,code=a['ident'],kind=a['type'],ref=[]))
for n,p,i in aer:
 a=min(air,key=lambda s:dist(p,s['p']))
 if dist(a['p'],p)<165:a['ref'].append(i)
 else:air.append(dict(name=n,p=p,code=i,kind='airstrip',ref=[i]))
for length,p,i,axis,surface in sorted(rwy,reverse=True):
 a=min(air,key=lambda s:dist(p,s['p']))
 if dist(p,a['p'])>180:
  if length<26:continue
  a=dict(name='Skrejceļš '+i,p=p,code=i,kind='runway',ref=[])
  air.append(a)
 if 'axis' not in a:
  a.update(axis=axis,surface=surface,meters=round(length*10))
 a['ref'].append(i)
for r in csv.DictReader(open('runways.csv',encoding='utf-8-sig')):
 a=next((a for a in air if a['code']==r['airport_ident']),None)
 if not a or not r['length_ft']:continue
 length=round(int(r['length_ft'])*0.3048)
 if length<=a.get('meters',0):continue
 if r['le_longitude_deg'] and r['he_longitude_deg']:
  a['axis']=abs(float(r['le_longitude_deg'])-float(r['he_longitude_deg']))>abs(float(r['le_latitude_deg'])-float(r['he_latitude_deg']))
 a.update(meters=length,surface=r['surface'])
for a in air:
 a['axis']=a.get('axis',False)
 a['length']=max(250,min(400,round(a.get('meters',0)/10)))
 a['coord']=ll(a['p'])
print('air',len(air),collections.Counter(a['kind'] for a in air))
# Audit primary tracks outside the selected interstation graph.
trace=sh.MultiLineString([e['path'] for u,v,e in H.edges(data=True)])
covered=trace.buffer(35,quad_segs=2)
sh.prepare(covered)
missing=nx.Graph()
for a,b,e in G.edges(data=True):
 if e.get('usage') in ('main','branch') and not e.get('service') and not sh.intersects_xy(covered,*a): missing.add_edge(a,b,**e)
for cc in nx.connected_components(missing):
 m=missing.subgraph(cc)
 if m.size(weight='w')>150:print('miss',round(m.size(weight='w')),ll(min(cc)),ll(max(cc)),name(min(stations,key=lambda s:d(s,min(cc)))))

# Split long builds into native sections. Never move the source trace to fit the template.
from shapely.ops import substring
from scipy.optimize import milp,LinearConstraint,Bounds
import numpy as np
real=len(stations)-len([s for s in stations.values() if s['kind']=='border'])
nodes=list(stations)
segments=[]
for _,_,e in sorted(H.edges(data=True),key=lambda e:(e[2]['path'][0],e[2]['path'][-1])):
 path=e['path']
 src=LineString(path).simplify(1.5)
 breaks=[0]
 def divide(a,b):
  section=substring(src,a,b)
  x,y,X,Y=section.bounds
  chord=LineString([section.coords[0],section.coords[-1]])
  error=section.hausdorff_distance(chord)
  if b-a>460 and (b-a>1100 or (X-x)*(Y-y)>280000 or error>75):
   candidates=[]
   for ratio in [.5,.45,.55,.4,.6,.35,.65]:
    at=a+(b-a)*ratio
    u=src.interpolate(at).coords[0]
    sep=min(d(u,v) for v in nodes)
    if sep>170 and min(at-a,b-at)>190:candidates.append((min(25,chord.distance(Point(u)))-abs(.5-ratio)*70,at))
   if candidates:
    cut=max(candidates)[1]
    divide(a,cut);divide(cut,b);return
  breaks.append(b)
 divide(0,src.length)
 refs=sorted(set(G[a][b]['ref'] for a,b in zip(path,path[1:]) if G[a][b]['ref']!='platform'))
 prev=path[0]
 for lo,hi in zip(breaks,breaks[1:]):
  curr=path[-1]
  if hi<src.length:
   curr=src.interpolate(hi).coords[0]
   stations[curr]=dict(p=curr,name='LV · '+str(len(nodes)+1),kind='loop',ref='')
   nodes.append(curr)
  coords=list(substring(src,lo,hi).coords)
  segments.append((nodes.index(prev),nodes.index(curr),coords,refs))
  prev=curr
# Where corridors share the same approach, re-use its station / passing loop as the fork.
# The fixture is pinned to this extract. Check the nearest trace before trimming.
def fork(city,branch,junction):
 lookup={name(u):k for k,u in enumerate(nodes)}
 i,j,k=map(lookup.get,(city,branch,junction))
 q=next(q for q,(a,b,_,_) in enumerate(segments) if {a,b}=={i,j})
 a,b,c,refs=segments[q]
 route=LineString(c if a==i else c[::-1])
 start=route.project(Point(nodes[k]))
 assert route.distance(Point(nodes[k]))<110 and start<route.length-60,(city,branch,start,route.length)
 segments[q]=(k,j,[nodes[k]]+list(substring(route,start,route.length).coords),refs)
fork('Rīga Centrālā','Zemitāni','Vagonu parks')
fork('Jelgava','LV · 295','LV · 294')
fork('Jelgava','LV · 298','LV · 294')
fork('Daugavpils','LV · 400','LV · 390')
fork('Daugavpils','LV · 402','LV · 391')
# Make room for templates at close platforms. Preserve original locations in the catalogue.
pos=np.array(nodes)
for _ in range(30):
 for i,j in sorted(cKDTree(pos).query_pairs(166)):
  delta=pos[i]-pos[j]; length=np.linalg.norm(delta)
  shift=delta/length*(166-length)*.51
  pos[i]+=shift;pos[j]-=shift
# Solve port allocation globally. One opposite pair per link and one neighbour per exit.
ports=collections.defaultdict(list)
cost=[]
for q,(i,j,c,_) in enumerate(segments):
 delta=pos[j]-pos[i]
 for axis in (0,1):
  sign=1 if delta[axis]>=0 else -1
  ports[i,axis,sign].append(q*2+axis)
  ports[j,axis,-sign].append(q*2+axis)
  v=abs(delta[axis]);length=np.linalg.norm(delta)
  cost.append((1-v/length)*10+max(0,145-v)*.7+max(0,85-v)*2)
A=np.zeros((len(ports)+len(segments),len(cost)))
for q in range(len(segments)):A[q,q*2:q*2+2]=1
for q,ids in enumerate(ports.values(),len(segments)):A[q,ids]=1
result=milp(cost,integrality=1,bounds=Bounds(0,1),constraints=LinearConstraint(A,[1]*len(segments)+[0]*len(ports),1))
assert result.success,result.message
for iteration in range(20):
 for q,(i,j,c,refs) in enumerate(segments):
  k=int(result.x[q*2+1]>.5)
  delta=pos[j,k]-pos[i,k]
  if abs(delta)<134:
   shift=math.copysign((134-abs(delta))/2,delta)
   pos[j,k]+=shift;pos[i,k]-=shift
links=[]
for q,(i,j,c,refs) in enumerate(segments):
 ns=int(result.x[2*q+1]>.5)
 if pos[i,ns]>pos[j,ns]:i,j,c=j,i,c[::-1]
 if pos[j,ns]-pos[i,ns]<95:print('tight',name(nodes[i]),name(nodes[j]),pos[j]-pos[i],ns)
 links.append(dict(a=i,b=j,ns=ns,trace=list(map(ll,c)),ways=refs))
# Keep runway reservations away from tracks. Resolve close pairs in favour of active sites.
from shapely import box
railzone=sh.union_all([trace.buffer(65,quad_segs=2)]+[Point(pt).buffer(115,quad_segs=2) for pt in pos])
sh.prepare(railzone)
protected=[]
air=[a for a in air if a['kind']!='closed']
for a in air:
 x,y=a.pop('p')
 for r in range(0,800,10):
  for theta in range(0,360,15):
   X,Y=x+r*math.cos(math.radians(theta)),y+r*math.sin(math.radians(theta))
   if not inside((X,Y)):continue
   l=a['length']/2+50
   h,w=(145,l) if a['axis'] else (l,145)
   zone=box(X-w,Y-h,X+w,Y+h)
   if not railzone.intersects(zone) and not any(z.intersects(zone) for z in protected):
    protected.append(zone);a.update(build=ll((X,Y)),shift=r);break
  if 'build' in a:break
 assert 'build' in a
for idx,(u,v) in enumerate(zip(nodes,pos)):
 s=stations[u]
 s.update(coord=ll(s.pop('p')),build=ll(v))
assert len(set(x['name'] for x in stations.values()))==len(nodes)
print('plan',real,len(nodes),len(links),len(air),'airport adjustments',sum(a['shift']>0 for a in air),max(a['shift'] for a in air))
print('station shifts',sorted([(round(d(x['build'],x['coord'])*11133),x['name']) for x in stations.values()],reverse=True)[:10])
for link in links:
 i,j=link['a'],link['b']
 if 'Rīga Centrālā' in [name(nodes[i]),name(nodes[j])]:print(i,j,name(nodes[i]),name(nodes[j]),link['ns'])
dump('latvia.json',dict(stations=list(stations.values()),airports=air,links=links))
dump('border.json',sh.geometry.mapping(border.simplify(.003)))







