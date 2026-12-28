"""Candidate positions for a controlled airfield survey in an unplayed lab copy."""
from pathlib import Path
import json, sys, os, math, csv
from shapely.geometry import shape,box
from shapely.prepared import prep
import numpy as np
root=Path(__file__).resolve().parents[2]/'latvia'
dst=Path(sys.argv[1])
def load(p):return json.loads(p.read_text(encoding='utf8'))
src=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'/'LatviaFullF'
lab=src/load(src/'session.json')['world']/'FullCheck'
border=prep(shape(load(root/'data/border.json')))
D=load(lab/'catalog.json')
index={r['id']:r for r in load(lab/'index.json')}
trace=load(lab/'traces.json')
pairs=[(a,b) for j,l in enumerate(D['links']) for a,b in zip(l['trace'],trace[index[f'L{j}']['key']],strict=True)]
ll,xy=map(np.asarray,zip(*pairs))
coef=[np.polyfit(ll[:,i],xy[:,i],1) for i in range(2)]
def coords(p):return tuple(round(np.polyval(c,v))for c,v in zip(coef,p))
def geo(x,y):return [(v-b)/a for v,(a,b) in zip((x,y),coef)]
out={}
for r in csv.DictReader((lab/'audit/airfields.csv').open(encoding='utf-8-sig')):
 if r['status']=='Placed':continue
 i=int(r['id'][1:])
 s=D['airports'][i]
 base=coords(s['build'])
 origin=coords(s['coord'])
 points=[]
 for rad in (0,100,180,270,370,425):
  for ang in range(0,360,45 if rad else 360):
   x=origin[0]+round(rad*math.cos(math.radians(ang)))
   z=origin[1]+round(rad*math.sin(math.radians(ang)))
   for axis in (s['axis'],not s['axis']):
    if r['status']=='Rejected' and axis==s['axis'] and math.dist((x,z),base)<50:continue
    w,h=(190,120) if axis else (120,190)
    if not border.covers(box(*geo(x-w,z+h),*geo(x+w,z-h))):continue
    penalty=0 if axis==s['axis'] else 85
    if axis==s['axis'] and abs((z-base[1]) if axis else (x-base[0]))<60:penalty+=120
    if r['status']=='Skipped' and rad==0 and axis==s['axis']:penalty=0
    points.append((rad+penalty,x,z,axis))
 out[i]=[dict(x=x,z=z,axis=axis) for _,x,z,axis in sorted(points)]
(dst/'options.json').write_text(json.dumps(out),encoding='utf8')
print('Airfield candidates', {i:len(pts) for i,pts in out.items()})
