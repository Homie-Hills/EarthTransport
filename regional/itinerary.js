const departures=data.stations.map(()=>[]);
for(let [a,b,d,lines] of services)departures[a].push({b,d,lines});
const choices=data.stations.filter(t=>!['border','loop'].includes(t.kind)).sort((a,b)=>a.name.localeCompare(b.name,'lv'));
for(let t of choices)for(let target of ['from','to'])$(target).add(new Option(t.name+' · '+t.country,data.stations.indexOf(t)));
const stationId=name=>data.stations.findIndex(t=>t.name===name);
$('from').value=stationId('Rīga Centrālā');
$('to').value=stationId('Valga');
function resetTrip(){itinerary=null;$('trip').textContent='';$('card').hidden=false}
function connections(a,b){
 const done=new Set(),best=new Map([[a,{d:0,lines:[],stops:[a]}]]);
 while(true){
  let at=null,p=null;
  const faster=(t,u)=>!u||t.stops.length<u.stops.length||(t.stops.length===u.stops.length&&t.d<u.d);
  for(const [i,trip] of best)if(!done.has(i)&&faster(trip,p)){p=trip;at=i}
  if(!p)return null;
  if(at===b)return p;
  done.add(at);
  for(let edge of departures[at]){
   if(done.has(edge.b))continue;
   let path={stops:[...p.stops,edge.b],lines:[...p.lines,...edge.lines],d:p.d+edge.d};
   if(faster(path,best.get(edge.b)))best.set(edge.b,path);
  }
 }
}
function showTrip(){
 resetTrip();
 let a=+$('from').value,b=+$('to').value;
 let trip=connections(a,b);
 $('card').hidden=true;
 if(!trip){$('trip').textContent='No tested connection. The Ventspils museum line is separate.';draw();return}
 itinerary=trip;
 let names=trip.stops.map(i=>data.stations[i].name);
 let changes=names.length-2;
 $('trip').textContent=(a===b?'Same station':changes>0?changes+' change'+(changes>1?'s':''):'Direct')+
    ' · '+Math.round(trip.d).toLocaleString('en')+' blocks\n'+names.join(' → ')+(changes>0?'\nRestart the route at each change.':'');
 let pts=trip.stops.map(i=>data.stations[i].build);
 for(let i of trip.lines)pts.push(...data.links[i].actual);
 let xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]);
 let x=Math.min(...xs),y=Math.min(...ys),u=Math.max(...xs),v=Math.max(...ys);
 cx=(x+u)/2;cy=(y+v)/2;
 zoom=Math.min(75,Math.max(1,Math.min((W-100)/Math.max(.001,(u-x)*.55),(H-145)/Math.max(.001,v-y))/Math.min(W/4.25,(H-50)/2.64)));
 draw();
}
$('from').onchange=$('to').onchange=()=>{resetTrip();draw()};
$('show').onclick=showTrip;
$('cross').onclick=()=>{$('from').value=stationId('Lugaži');$('to').value=stationId('Valga');showTrip()};
$('swap').onclick=()=>{let a=$('from').value;$('from').value=$('to').value;$('to').value=a;showTrip()};
$('clear').onclick=()=>{resetTrip();$('all').click()};
