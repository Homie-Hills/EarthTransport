"""Accept only fully connected, reloaded lab exports with a matching release ZIP."""
from pathlib import Path
import json,os,zipfile,csv,shutil,hashlib
root=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_text(encoding='utf8'))
def world(profile):
    lab=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'/profile
    return lab/read(lab/'session.json')['world']
def check(ok,msg):
    if not ok:raise ValueError(msg)
lab=world('RegionalProof')
out=root/'results'
base=lab/'FullCheck'
def result(name):return read(base/(name+'.json'))
doc=result('catalog')
check(doc==read(root/'data/network.json'),'Changed layout')
check(result('lookup')==dict(checkedQueries=1800,revision=doc['revision']),'Index verification')
p=result('progress')
n=len(doc['links'])
real=sum(t['kind'] not in ('border','loop')for t in doc['stations'])
s=result('audit/summary')
check(p['final'] and p['total']==p['placed']==p['decided']==1013,'Unfinished generation')
check(s['generation_complete'] and s['checked_links']==n and s['reported_gaps']==0,'Incomplete graph chains')
check(s['native']['section']==dict(passed=2*n,total=2*n) and s['native']['reachable_with_changes']==real,'Native searches')
check(s['saved_blocks']['matching_coordinates'] and s['saved_blocks']['missing']==0,'Missing rail blocks')
check(s['main']['components']==[203] and s['museum']['components']==[4],'Unexpected physical split')
check(len(result('route-lines'))==len(result('routes')),'Map geometry')
live=result('live')
check(len(live)==416 and all('→' in q['answer'] for q in live[:410]),'Unconfirmed live journey')
check('direct' in live[410]['answer'] and 'No route' in live[412]['answer'],'Through service or separate network failed')
sample=result('runways')
check(len(sample['materials'])==59 and all(not {'missing','game:air'}&set(v) for v in sample['materials'].values()),'Runway surfaces')
bykey={r['Key']:r for r in p['airports']}
for t in doc['airports']:
    rec=bykey[','.join(map(str,t['cell']))]
    check(rec['state']=='Placed' and rec['Length']>=250,'Unbuilt airport')
old=read(world('LatviaFullF')/'FullCheck/progress.json')
new={r['Key']:r for r in p['railSites']}
for r in old['railSites']:
    check(all(r[k]==new[r['Key']][k] for k in ('X','Y','Z','Nodes','Name','state')),'Existing railway moved '+r['Key'])
check({r['Key'] for r in old['airports']}==bykey.keys(),'Changed native airfield key')
fresh=world('RegionalFresh')/'FullCheck'
smoke=read(fresh/'progress.json')
check(smoke['final'] and smoke['placed']==smoke['total']==3,'Fresh world crossing')
check(read(fresh/'catalog.json')==doc,'Smoke layout mismatch')
motion=read(world('RegionalMotion')/'FullCheck/motion.json')
check(motion['final'] and not motion['error'] and len(motion['trips'])==2 and all(t['seen']==t['segments'] for t in motion['trips']),'Vehicle traversal')
def payload(file):
    with zipfile.ZipFile(file) as z:return {name:z.read(name) for name in z.namelist() if not name.endswith('/')}
package='earthtransport_0.4.0.zip'
shipped=payload(root/'dist'/package)
check(shipped==payload(lab/'Mods'/package),'Different release files')
check(set(shipped)=={'EarthTransport.dll','assets/game/lang/worldconfig-en.json','worldconfig.json','modinfo.json'},'Unexpected payload')
for name in ['lookup','runways','live','blocks']:
    shutil.copyfile(base/(name+'.json'),out/(name+'.json'))
for file in (base/'audit').iterdir():
    if file.suffix=='.csv' or file.name in ('connectivity.json','summary.json'):shutil.copyfile(file,out/file.name)
(out/'motion.json').write_text(json.dumps(motion,indent=2),encoding='utf8')
report=dict(revision=doc['revision'],dll=hashlib.sha256(shipped['EarthTransport.dll']).hexdigest(),
            originalRailRecords=len(old['railSites']),smokeJobs=smoke['placed'],runwaySamples=sample['samples'],
            fieldAttempts=len(result('fields')['attempts']),liveJourneys=410,liveExamples=len(live)-410,
            verified=real,sections=n,status='pass')
(out/'release.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
