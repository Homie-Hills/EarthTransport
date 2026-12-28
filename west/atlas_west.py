"""Reuse the previous atlas and add in-game command examples for the national plan."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"central"))
import atlas

html=atlas.render(HERE/"data")
def replace(old,new):
    global html
    assert html.count(old)==1,old
    html=html.replace(old,new)

replace("const cities=[","const cities=['Berlin Hauptbahnhof','München Hauptbahnhof','Hamburg Hauptbahnhof','Köln Hauptbahnhof','Frankfurt (Main) Hauptbahnhof','Praha hlavní nádraží','Brno hlavní nádraží','Bratislava hlavná stanica',")
replace("'Žilina','Białystok'","'Žilina osobná stanica','Białystok'")
replace("<h1>Central Europe</h1>","<h1>Central Europe</h1><small>Earth Transport 0.10 · On demand</small>")
replace("</style>","""
.buildcmd {display:block; user-select:all; padding:8px 10px; margin:8px 0; font:13px/1.4 Consolas,monospace;
           overflow-wrap:anywhere; border-left:3px solid #337a69; background:#edf3ec; color:#103f38}
.buildcmd:empty{display:none}
</style>""")
replace('<div id="info"></div>','<div id="info"></div><code class="buildcmd" id="buildSite"></code>')
replace("$('use').hidden=layer(t)!==2;", """$('buildSite').textContent=t.code||layer(t)===2?'/etbuild '+(t.code||t.name):'';
  $('use').hidden=layer(t)!==2;""")
replace('<div id="trip" role="status"></div>','<div id="trip" role="status"></div><div id="buildRoute"></div>')
replace("$('trip').textContent='';","$('trip').textContent='';$('buildRoute').textContent='';")
replace("$('itinerary').hidden=false;","""const legs=$('buildRoute');
  if(route.length>256)legs.textContent='Run one leg at a time. Wait for /etbuild status to show 0 pending before the next leg.';
  for(let start=0;start<route.length-1;){
    let end=route.length-1;
    if(end-start>255){
      end=start+220;
      while(end>start+1 && layer(places[route[end]])!==2)end--;
    }
    const cmd=document.createElement('code');cmd.className='buildcmd';
    cmd.textContent='/etbuild '+places[route[start]].name+' > '+places[route[end]].name;
    legs.append(cmd);start=end;
  }
  $('itinerary').hidden=false;""")
replace("Lines follow mapped alignments.","Explore in game to generate nearby sites. Server admins can select and copy the build commands above. Lines follow mapped alignments.")
replace("'Warszawa Centralna','Białystok'].find","'Berlin Hauptbahnhof','Warszawa Centralna','Białystok'].find")
(HERE/"CentralEurope.html").write_text(html,encoding="utf8")
