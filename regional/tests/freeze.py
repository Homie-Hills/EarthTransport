"""One-time import of the Latvia registry and regional airfield survey results."""
from pathlib import Path
import json, math, os
import numpy as np
root=Path(__file__).resolve().parents[1]
lab=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'
def load(p):return json.loads(p.read_text(encoding='utf8'))
def save(name,d): (root/'data'/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
def folder(name):return lab/name/load(lab/name/'session.json')['world']/'FullCheck'
lv=folder('LatviaFullF')
res=load(folder('RegionalProof')/'fields.json')
if not res['final'] or res['placed']!=59:raise ValueError('Wait for the full airfield survey')
D=load(lv/'catalog.json')
stations=D['stations']
fields=D['airports']
index={r['id']:r for r in load(lv/'index.json')}
legacy=dict(stations={s['ref'] or s['name']:i+1 for i,s in enumerate(stations)},
    airports={a['code']:[i+1,list(map(int,index['A'+str(i)]['key'].split(',')))]for i,a in enumerate(fields)})
save('legacy-ids.json',legacy)
valga=load(root/'data/valga.json')
save('ee.json',dict(country='EE',airports=[],links=[],stations=[dict(name='Valga',uid='EE/'+valga['end'],sid=1000001,kind='station',ref=valga['end'],coord=valga['coord'],build=valga['build'])]))
def uid(name):return 'LV/'+next(s['ref'] for s in stations if s['name']==name)
save('manifest.json',dict(packs=['ee.json'],connections=[dict(a='LV/'+valga['start'],b='EE/'+valga['end'],ns=0,file='valga.json')],
    hubs=[uid('Rīga Centrālā'),uid('Muzejs')],prime=['LV/air/EVRA']+list(map(uid,['Rīga Centrālā','Vagonu parks','Zemitāni','Vagonu parks','Vagonu parks','Jāņavārti']))))
traces=load(lv/'traces.json')
pairs=[(a,b)for j,l in enumerate(D['links'])for a,b in zip(l['trace'],traces[index[f'L{j}']['key']],strict=True)]
ll,xy=map(np.asarray,zip(*pairs))
coef=[np.polyfit(xy[:,i],ll[:,i],1)for i in range(2)]
out={}
for t in res['sites']:
    i=t['i']
    if t['state']!='Placed' or not any(r['current']==i and r['state']=='Placed' for r in res['attempts']):continue
    a=fields[i]
    assert t['Key']==index['A'+str(i)]['key']
    build=[round(float(np.polyval(c,v)),7) for c,v in zip(coef,(t['CenterX'],t['CenterZ']))]
    out[a['code']]=dict(build=build,axis=t['AxisX'],shift=round(math.dist(build,a['coord'])*11133))
save('airfield-surveys.json',out)
print('Surveys',len(out),'placed',res['placed'],'finished',res['final'])
