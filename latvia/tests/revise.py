# Test candidate footprint clearances without changing stable IDs or the original data.
import json,math
from pathlib import Path
root=Path(__file__).resolve().parents[1]
plan=json.loads((root/'data/latvia.json').read_text(encoding='utf8'))
# Offsets from the tested 0.2.0 survey, in east/south blocks.
adjust={
 'Brasa':(-74,-28),'Zemitāni':(-118,45),'Sarkandaugava':(6,-84),'Dauderi':(20,-134),
 'Jāņavārti':(-74,0),'Daugmale':(20,14),'Šķirotava':(83,0),'Gaisma':(54,0),
 'LV · 307':(94,-84),'Depo':(-52,0),'Zolitūde':(-55,0),'Zasulauks':(31,-24),
 'Lāčupe':(-89,-24),'Iļģuciems':(-16,15),'Iļģuciema Kravas stacija':(37,0),
 'Jelgava':(-48,0),'Jelgava-2':(58,-12),'Cukurfabrika':(-104,-46),'Pārogre':(68,0),
 'Vecdaugava':(0,-54),'Ziemeļblāzma':(32,-122),'Mangaļi':(-51,-146),
 'Vagonu parks':(48,16),'LV · 306':(72,-16),'LV · 408':(122,0),'LV · 367':(47,0),
 'Muzejs':(-46,0),'Priedes':(58,0),
 'Rēzekne-2':(-68,0),'LV · 454':(0,-111),'LV · 455':(0,-99)
}
compact={'Lāčupe','Brasa','Zemitāni','Jāņavārti','Rēzekne-2'}
touched=set()
for i,s in enumerate(plan['stations']):
 if s['name'] in compact:s['compact']=True
 if s['name'] in adjust:
  dx,dz=adjust[s['name']]
  a,b=s['build']
  s['build']=[round(a+dx/11133.16,7),round(b-dz/11132.62,7)]
  touched.add(i)
assert len(touched)==len(adjust)
# Keep the Jēkabpils runway's reservation north of the Krustpils yard.
base=next(t for t in plan["airports"] if t["code"]=="EVKA")
base["build"][1]=round(base["build"][1]+96/11132.62,7)
base["shift"]=round(math.dist(base["coord"],base["build"])*11133)
dest=root/'.work'
dest.mkdir(exist_ok=True)
(dest/'adjusted.json').write_text(json.dumps(plan,ensure_ascii=False,separators=(',',':')),encoding='utf8')
items=['L'+str(i) for i,l in enumerate(plan['links']) if {l['a'],l['b']}&touched]
(dest/'adjusted.txt').write_text('\n'.join(items),encoding='utf8')
print(items)






