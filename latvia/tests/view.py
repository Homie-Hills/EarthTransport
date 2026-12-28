"""Create a standalone progress and alignment viewer without changing the catalogue map."""
from pathlib import Path
import json,csv,os,sys
from datetime import datetime
import numpy as np
root=Path(__file__).resolve().parents[1]
def load(path):return json.loads(path.read_text(encoding='utf8'))
lab=Path(os.environ['LOCALAPPDATA'])/'VintageStoryLab'/'LatviaFull'
base=Path(sys.argv[1]) if len(sys.argv)>1 else lab/load(lab/'session.json')['world']/'FullCheck'
audit=Path(sys.argv[2]) if len(sys.argv)>2 else base/'audit'
out=Path(sys.argv[3]) if len(sys.argv)>3 else root/'Network-test.html'
D=load(base/'catalog.json') if (base/'catalog.json').exists() else load(root/'data'/'latvia.json')
summary=load(audit/'summary.json')
actual=load(audit/'actual.json')
traces=load(base/'traces.json')
def rows(k):
 with (audit/(k+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
sections=rows('sections')
trips={t['station']:t for t in rows('journeys')} if 'native' in summary else {}
tested={(t['a'],t['b']):t['ok']=='True' for t in rows('route-search') if t['kind']=='section'} if trips else {}
def explain(reason):
 if 'kein ausreichend flacher Abschnitt' in reason:return 'No sufficiently flat runway segment.'
 if 'Gelände schon vorhanden' in reason:return 'The site already had generated terrain.'
 if 'fremde Bauten' in reason:return 'Existing structures occupied part of the runway area.'
 if 'reserviert von rnrworldgen' in reason:return 'World Railways had reserved this area.'
 if 'zu viel Wasser' in reason:return 'Too much of the runway area was under water.'
 if 'area reserved' in reason:return 'The site was reserved for another build.'
 return reason[:180]
pairs=[(pt,geo) for l,r in zip(D['links'],sections,strict=True) for pt,geo in zip(traces[r['key']],l['trace'],strict=True)]
xy,ll=map(np.asarray,zip(*pairs))
coeffs=[np.polyfit(xy[:,i],ll[:,i],1) for i in range(2)]
def geo(p):return [round(float(a*x+b),7) for (a,b),x in zip(coeffs,p)]
assert max(np.max(abs(np.polyval(c,xy[:,i])-ll[:,i])) for i,c in enumerate(coeffs))<1e-6
def failed(row):return row['status'] not in ('Placed','Pending','Planned')
for site,r in zip(D['stations']+D['airports'],rows('sites')+rows('airfields'),strict=True):
 site['id']=r['id'];site['state']=r['status'];site['failed']=failed(r)
 if r['status']=='Placed':
  site['build']=geo((int(r['x']),int(r['z'])))
  site['note']=(r['platforms']+' named platform nodes · '+r['links']+'/'+r['expected']+' links verified') if 'links' in r else 'Runway placed'
  if r.get('mapped_offset'):site['note']+=f". {r['mapped_offset']} blocks from the mapped site."
  trip=trips.get(site['name']) if 'links' in r else None
  if trip and trip['hub']!=site['name']:
   if trip['reachable']=='True':
    site['note']+='\n\nTested both ways · '+format(int(trip['blocks']),',')+' blocks\n'+trip['itinerary']
    if int(trip['changes']):site['note']+='\nRestart the route at each intermediate stop.'
   else:site['note']+='\n\nNo verified journey from '+trip['hub']+'.'
 else:site['note']=explain(r['reason'])
for l,r in zip(D['links'],sections,strict=True):
 l.pop('ways',None)
 l.update(id=r['id'],name=D['stations'][l['a']]['name']+' – '+D['stations'][l['b']]['name'],kind='line',
          build=l['trace'][len(l['trace'])//2],state=r['status'],failed=failed(r),
          note=r['reason'][:170],actual=[geo(pt) for pt in actual.get(r['id'],[])])
 if r['mean']:
  l['note']=f"Mean offset {r['mean']} blocks · maximum {r['max']}. "
  if r['gaps']:l['note']+=f"Reported gaps {r['gaps']}. "
  a,b=r['station_a'],r['station_b']
  if r['unmatched_edges']=='0' and r['forward']==r['backward']=='True' and (not tested or (tested[a,b] and tested[b,a])):
   l['note']+='Connected in both directions.'
  elif summary['generation_complete']:
   l.update(failed=True,state='Check connection')
   l['note']+='Two-way connection check failed.'
  else:l['note']+='Both directions not yet verified.'
  l['build']=l['actual'][len(l['actual'])//2]
def replace(s,a,b):
 assert a in s,a
 return s.replace(a,b)
html=(root/'map.template.html').read_text(encoding='utf8')
when=datetime.fromisoformat(summary['timestamp']).astimezone().strftime('%H:%M:%S')
progress='Reload tested' if trips else 'Full run complete' if summary['generation_complete'] else 'Generation in progress'
if (base/'catalog.json').exists():progress='Revised · '+progress
totals=' · '.join(f"{summary[k].get('Placed',0)}/{sum(summary[k].values())} {label}" for k,label in [('named','stops'),('sections','sections'),('airports','airfields')])
verified=sum(l['state']=='Placed' and not l['failed'] for l in D['links']) if tested else summary['checked_links']
panel=f"""<small>{progress} · {when}</small><p>{totals}<br>{verified} sections verified both ways.</p>
<style>#detail{{white-space:pre-line}}#issues{{border-radius:6px;margin-bottom:7px}}</style>
<style>h1{{font-size:35px}}p{{font-size:14px;margin:7px 0 10px}}label{{padding:3px 0}}#filters{{margin:10px 0}}select{{width:100%;padding:6px;background:#fffefa;border:1px solid #aabfb6;color:#193732}}</style>
<select id="issues" aria-label="Inspect exceptions"></select>"""
for a,b in [
 ('Latvia · Earth Transport','Latvia · Test results'),
 ('<h1>Latvia</h1>','<h1>Latvia by rail</h1>'),
 ('<p>Explore the plan. Select a site for its in-game teleport command.</p>',panel),
 ('Lines show mapped routes. Dots show planned sites. The generators may shift, reroute or skip them. Drag to pan and scroll to zoom.',
  'Red marks failed jobs or connections. Select a stop for directions. Toggle built track to compare its nodes with the mapped route between station exits. Offsets use game blocks.' if trips else
  'Grey shows pending sites. Red shows failures. Compare mapped lines with the generated track nodes between station exits. Graph checks can lag placement by three minutes. Reload for the latest snapshot.'),
 ("'Rail sections','Stations and stops','Airfields','Loops and border sites'","'Mapped routes','Stations and stops','Airfields','Loops and border sites','Built track','Failures'"),
 ("'#9f3645','#72253a','#005e8d','#68886e'","'#b4864c','#126151','#005e8d','#68886e','#00826e','#c13330'"),
 ('const group=t=>t.code?', "const group=t=>t.kind==='line'?0:t.code?"),
 ("let chosen=sites.find(s=>s.code==='EVRA')","let chosen=sites.find(s=>s.name==='Rīga Centrālā')"),
 ("i<3?'checked'", "i!==3?'checked'"),
 ('(i?sites.filter',"(i===5?[...sites,...data.links].filter(t=>t.failed).length:i===4?data.links.filter(t=>t.state==='Placed').length:i?sites.filter"),
 ('ctx.font=\'italic 14px',"""for(let l of data.links){
 if(l.actual.length&&checks[4].checked){ctx.strokeStyle=colors[4];ctx.lineWidth=zoom>4?3.5:2.7;path(l.actual);ctx.stroke()}
 if(l.failed&&checks[5].checked){ctx.strokeStyle=colors[5];ctx.lineWidth=4;path(l.actual.length?l.actual:l.trace);ctx.stroke()}
 }
 ctx.font='italic 14px"""),
 ('let r=(g===2?',"""let color=t.failed&&checks[5].checked?colors[5]:t.state==='Placed'?colors[g]:'#9caeaa';
 let r=(t.failed&&checks[5].checked?6:g===2?"""),
 ('ctx.fillStyle=colors[g]','ctx.fillStyle=color'),('else dot(x,y,r,colors[g])','else dot(x,y,r,color)'),
 ('for(let t of sites.filter','for(let t of [...sites,...data.links].filter'),
 ('[t.name,t.code,','[t.name,t.id,t.code,'),
 ('zoom=Math.max(zoom,12)','zoom=t.kind===\'line\'?20:Math.max(zoom,12)'),
 ('if(d<best){best=d;near=t}}return near',"""if(d<best){best=d;near=t}}if(near)return near;
 for(let l of data.links){for(let a of [l.trace,l.actual]){if(!a.length)continue;path(a);ctx.lineWidth=12;if(ctx.isPointInStroke(e.offsetX,e.offsetY))return l}}return null"""),
 ("$('tip').textContent=t.name","$('tip').textContent=t.name+' · '+t.state"),
 ('window.onresize=draw;',"""let list=[...sites,...data.links];let issues=$('issues');
 issues.add(new Option('Inspect failures and largest offsets',''));
 for(let t of list.filter(t=>t.failed))issues.add(new Option(t.state+' · '+t.name,t.id));
 for(let t of data.links.filter(t=>t.actual.length).sort((a,b)=>parseFloat(b.note.split(' ')[2])-parseFloat(a.note.split(' ')[2])).slice(0,20))issues.add(new Option(t.note.split(' ')[2]+' blocks · '+t.name,t.id));
 issues.onchange=()=>{if(issues.value)choose(list.find(t=>t.id===issues.value),true)};
 window.onresize=draw;""")]:
 html=replace(html,a,b)
start=html.index(' let dx=Math.round')
end=html.index(" $('cmd').textContent",start)
html=html[:start]+""" $('kind').textContent=t.id+' · '+t.state;
 $('detail').textContent=t.note||'Waiting for the generator.';
"""+html[end:]
html=html.replace('__DATA__',json.dumps(D,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')).replace('__BORDER__',(root/'data'/'border.json').read_text())
temp=out.with_suffix('.tmp')
temp.write_text(html,encoding='utf8')
temp.replace(out)
print(when,totals)
