"""Extend the measured network viewer with paths returned by the native router."""
from pathlib import Path
import json,sys,subprocess,os
import numpy as np
root=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_text(encoding='utf8'))
lab=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'/'RegionalProof'
base=Path(sys.argv[1]) if len(sys.argv)>1 else lab/load(lab/'session.json')['world']/'FullCheck'
output=root/'Regional.html'
subprocess.run([sys.executable,str(root.parent/'latvia/tests/view.py'),str(base),str(base/'audit'),str(base/'base-map.html')],check=True)
html=(base/'base-map.html').read_text(encoding='utf8')
def edit(old,new):
    global html
    assert old in html,old
    html=html.replace(old,new)
doc=load(base/'catalog.json')
lookup={s['name']:i for i,s in enumerate(doc['stations'])}
routes=load(base/'routes.json')
lines=load(base/'route-lines.json')
service=[]
# Render the actual yard graph too. A gap in the section geometry is typically
# the interior of a station, which the route planner hands off to its template.
index={r['id']:r for r in load(base/'index.json')}
trace=load(base/'traces.json')
control=[(a,b) for i,t in enumerate(doc['links']) for a,b in zip(trace[index[f'L{i}']['key']],t['trace'],strict=True)]
xy,ll=map(np.asarray,zip(*control))
geo=[np.polyfit(xy[:,i],ll[:,i],1)for i in range(2)]
def point(xyz):return [round(float(a*v+b),7)for (a,b),v in zip(geo,(xyz[0],xyz[2]))]
inner={tuple(t)for r in load(base/'progress.json')['railSites'] for t in r.get('Nodes') or []}
yards=[]
for n in load(base/'graph.json'):
    if tuple(n['pos']) in inner:continue
    for q in n['edges']:
        if n['pos']<q and tuple(q) not in inner:yards.append([point(n['pos']),point(q)])
edit("const sites=data.stations.concat", "const yardEdges="+json.dumps(yards,separators=(',',':'))+";const sites=data.stations.concat")
for i in range(0,len(routes),2):
    if not all(r['ok'] for r in routes[i:i+2]):continue
    for r,ids in zip(routes[i:i+2],lines[i:i+2],strict=True):
        service.append([lookup[r['a']],lookup[r['b']],round(r['length'],1),ids])
edit('Latvia · Test results','Earth Transport · Latvia and Valga')
edit('Latvia by rail','Latvia + Valga')
edit('Revised · Reload tested','Regional · Reload tested')
edit("['Liepāja','Daugavpils'","['Valga','Liepāja','Daugavpils'")
edit('Inspect failures and largest offsets','Inspect largest offsets')
edit('<div id="filters"></div>',"""<div id="journey">
<small>Route planner</small>
<div class="pair"><select id="from" aria-label="Start station"></select><button id="swap" aria-label="Reverse route">⇅</button></div>
<select id="to" aria-label="Destination station"></select>
<div class="pair"><button id="show">Show route</button><button id="clear">Clear</button></div>
<div id="trip" role="status"></div></div>
<style>
#journey{margin:14px 0;padding:12px;background:#e0ebe3;border-radius:9px}
#journey select{border-radius:5px;padding:6px;min-width:0}
.pair{display:flex;gap:5px;margin:5px 0}
.pair button{padding:5px 12px;font-size:14px}
#show{background:#9e4219;color:white;flex:1}
#trip{font-size:14px;line-height:1.4;white-space:pre-line;max-height:140px;overflow:auto}
#trip:empty{display:none}#issues{margin-top:4px}
#cross{background:#174e40;color:white}
aside{padding:18px 16px}
nav button{padding:8px 10px}
@media(max-width:750px){nav{right:5px;top:5px}nav button{font-size:12px}}
</style>
<div id="filters"></div>""")
edit('<nav><button id="less"','<nav><button id="cross">Border crossing</button><button id="less"')
edit("let chosen=sites.find", "let itinerary=null;let chosen=sites.find")
edit("ctx.font='italic 14px Georgia'", """if(checks[4].checked && zoom>3){
  ctx.beginPath();
  for(const [a,b] of yardEdges){const [x,y]=project(a);if(x < -150 || x>W+150 || y< -150 || y>H+150)continue;ctx.moveTo(x,y);ctx.lineTo(...project(b))}
  ctx.strokeStyle='#436462';ctx.lineWidth=zoom>20?2.4:1.5;ctx.stroke();
 }
 if(zoom>12){
  ctx.font='italic 16px Georgia';ctx.fillStyle='#52685d';
  for(let [x,y,label] of [[26.047,57.781,'Estonia'],[26.015,57.758,'Latvia']])ctx.fillText(label,...project([x,y]));
 }
 if(itinerary){
  for(let k of itinerary.lines){let line=data.links[k];path(line.actual);ctx.strokeStyle='#fff7df';ctx.lineWidth=7;ctx.stroke();ctx.strokeStyle='#c1521c';ctx.lineWidth=4;ctx.stroke()}
  for(let k of itinerary.stops)dot(...project(data.stations[k].build),6,'#af3811');
 }
 ctx.font='italic 14px Georgia'""")
edit("if(!checks[group(chosen)].checked)return;", "if(!checks[group(chosen)].checked||itinerary)return;")
edit("let list=[...sites,...data.links];", "const services="+json.dumps(service,separators=(',',':'))+";\n"+(root/'itinerary.js').read_text(encoding='utf8')+"\nlet list=[...sites,...data.links];")
edit("chosen=t;$('kind')","resetTrip();chosen=t;$('kind')")
edit("t.id+' · '+t.state","(t.country?t.country+' · ':'')+t.id+' · '+t.state")
edit("Red marks failed jobs or connections. Select a stop for directions. Toggle built track to compare its nodes with the mapped route between station exits. Offsets use game blocks.","Orange shows tested sections. Zoom in for grey yard tracks. The planner uses routes checked in the saved world. In game, use /etroute for live directions.")
output.write_text(html,encoding='utf8')
print(len(service),'directional services in the map')
