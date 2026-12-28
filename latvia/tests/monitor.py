"""Watch an isolated full-network test. Refresh the offline page and stop after the last graph export."""
import json,os,sys,subprocess,time
from pathlib import Path
from datetime import datetime
root=Path(__file__).resolve().parents[1]
profile=sys.argv[1] if len(sys.argv)>1 else 'LatviaFull'
if profile not in ('LatviaFull','LatviaFullF'):raise ValueError('Unknown profile')
lab=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'/profile
def read(path):return json.loads(path.read_text(encoding='utf8'))
session=read(lab/'session.json')
data=lab/session['world']
base=data/'FullCheck'
def log(s):
 with (base/'monitor.txt').open('a',encoding='utf8') as out:print(datetime.now().isoformat(timespec='seconds'),s,file=out)
def stop():
 if read(lab/'session.json')!=session:raise RuntimeError('Session changed')
 subprocess.run(['pwsh','-NoProfile','-File',str(root.parents[1]/'VS-Lab'/'Lab.ps1'),'stop','-Profile',profile],check=True,timeout=45)
prev=None
while read(lab/'session.json')==session:
 try:
  progress=base/'progress.json'
  p=read(progress)
  if time.time()-progress.stat().st_mtime>300:
   log('Progress stale. Check the server.');break
  if p['at']!=prev:
   if p['final']:time.sleep(6)
   for name in ['analyze','view']:
    args=[sys.executable,str(root/'tests'/(name+'.py')),str(base)]
    if name=='view' and profile=='LatviaFullF':
     args.extend([str(base/'audit'),str(root/'Network-revised.html')])
    subprocess.run(args,check=True,timeout=110)
   log(f"{p['decided']} of {p['total']} processed, {p['placed']} placed, {p['nodes']} graph nodes")
   prev=p['at']
  if p['final'] and read(base/'audit'/'summary.json')['graph_nodes']==p['nodes']:
   log('Final graph exported. Saving and shutting down.')
   stop()
   log('Stopped')
   break
 except (subprocess.SubprocessError,ValueError,OSError) as err:log(str(err))
 time.sleep(55)
