param([switch]$Europe,[string]$Chrome='C:\Program Files\Google\Chrome\Application\chrome.exe')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$edition=if($Europe){'europe'}else{'complete'}
$file=if($Europe){"$root\..\europe\Europe.html"}else{"$root\Baltics.html"}
$temp=Join-Path $env:LOCALAPPDATA "EarthTransport\BuildLV\full-atlas\$edition"
New-Item $temp -ItemType Directory -Force|Out-Null
$test=@'
try{
 function verify(condition,label){if(!condition)throw Error(label)}
 verify(window.name===innerWidth+','+innerHeight,'wrong test viewport');
 function visible([x,y]){
  return x>0&&x<W&&y>document.querySelector('nav').getBoundingClientRect().bottom&&y<document.querySelector('footer').getBoundingClientRect().top
 }
 function layout(){
  verify(document.documentElement.scrollWidth<=innerWidth&&sidebar.scrollWidth<=sidebar.clientWidth,'horizontal overflow');
  verify(document.querySelector('nav').getBoundingClientRect().left>=can.getBoundingClientRect().left,'navigation clipped');
  verify(W>250&&H>200,'map area');
  if(!$('card').hidden){
   const bounds=sidebar.getBoundingClientRect(),name=$('name').getBoundingClientRect();
   verify(name.top>=bounds.top&&name.bottom<=bounds.bottom,'selection scrolled off screen');
  }
 }
 function search(query){
  $('q').value=query;$('q').oninput();
  const result=$('results').querySelector('button');
  verify(result,'missing '+query);result.click();
  const coords=chosen.build.slice().reverse().map(v=>v.toFixed(6)).join(' ');
  verify($('cmd').textContent==='/earth tp '+coords,'teleport '+query);
 }
 function selectDepot(name){$('depot').value=name;$('depot').onchange()}
 const pilot=!!land.PL;
 verify(pilot===__EUROPE__,'wrong atlas');
 verify(links.length===(pilot?1254:1205)&&links.every(t=>t.tested&&t.actual.length>=2),'section checks');
 verify(sites.every(t=>t.placed)&&data.airports.length===(pilot?162:160),'placement');
 verify($('from').options.length===(pilot?546:519),'named stations');
 verify(sites.every(t=>visible(project(t.build))),'overview clipping');
 layout();
 verify(candidates.length===(pilot?9:8)&&$('depot').options.length===candidates.length+1,'depot inventory');
 verify(yards.length>=4&&candidates.some(t=>!t.yard),'depot counts');
 verify(yards.some(t=>t.evidence.basis==='mapped')&&yards.some(t=>t.evidence.basis==='inferred'),'working depot evidence');
 verify(yards.some(t=>t.yard.Table)&&yards.some(t=>!t.yard.Table),'working depot types');
 for(const t of candidates){
  selectDepot(t.name);
  const e=t.evidence,detail=$('detail').textContent;
  verify(chosen===t&&!$('card').hidden&&detail.toLowerCase().includes(e.basis),t.name+' evidence');
  verify(detail.includes(e.basis==='mapped'?e.reference.ref:e.branches+' branching nodes'),t.name+' origin');
  if(t.yard){
   verify(e.status==='ready'&&$('status').textContent.includes('Ready')&&zoom>80,t.name+' readiness');
   verify(detail.includes('water tower and coal stage are for gameplay only'),t.name+' supplies');
   verify([t.build,...t.yard.nodes].every(p=>visible(project(p))),t.name+' diagram clipped');
   verify(detail.includes(t.yard.Table?'crank':'switch stands'),t.name+' controls');
  }else{
   verify(e.status.startsWith('skipped: ')&&detail.includes(e.status)&&$('status').textContent.includes('Skipped'),t.name+' skip reason');
   verify(!detail.includes('coal stage'),t.name+' missing supplies');
  }
  layout();
 }
 $('all').click();
 search('Rokiskis');verify(chosen.name==='Rokiškis','Lithuanian spelling');
 search('EYVI');verify(chosen.code==='EYVI','airport');
 $('clear').click();$('go').click();const len=route.length;verify(len>10,'international route');
 verify($('trip').textContent.includes('Lab directions'),'saved lab journey');
 $('swap').click();verify(route.length===len,'reverse route');
 $('to').value=byName('Gavys');$('go').click();verify(!route.length&&$('trip').textContent.includes('separate'),'disconnected route');
 for(const k of Object.keys(land)){
  $(k).click();
  verify(sites.filter(t=>t.country===k).every(t=>visible(project(t.build))),k+' clipping');
 }
 $('all').click();
 if(pilot){
  search('Bialystok');verify(chosen.name==='Białystok','Polish spelling');
  search('Suwalki');verify(chosen.name==='Suwałki','Polish diacritics');
  search('EPBK');verify(chosen.country==='PL','Polish airfield');
  $('PL').click();$('from').value=byName('Vilnius');$('to').value=byName('Białystok');$('go').click();
  const distance=route.length;
  verify(distance>40&&route.every(r=>links[r.i].tested),'Polish cross-border route');
  $('swap').click();verify(route.length===distance,'return from Poland');
 }else selectDepot(innerWidth>825?'Kalns':'Kybartai');
 layout();
 document.title='Atlas checks passed';
}catch(error){document.title='Atlas failed '+error.message}
parent.postMessage(document.title,'*');
'@
$path=Join-Path $temp 'viewport.html'
$test=$test.Replace('__EUROPE__',$Europe.IsPresent.ToString().ToLowerInvariant())
(Get-Content $file -Raw -Encoding utf8).Replace('</script>',"$test</script>")|Set-Content "$temp\check.html" -Encoding utf8
foreach($size in '1170,780','390,844','320,640','667,375'){
    # Chrome enforces a minimum outer width even when the screenshot is narrower.
    $width,$height=$size.Split(',')
    @"
<!doctype html><meta charset="utf-8"><title>Waiting for atlas</title>
<style>body{margin:0}iframe{border:0;display:block}</style>
<script>onmessage=e=>document.title=e.data</script>
<iframe name="$size" src="check.html" width="$width" height="$height"></iframe>
"@ | Set-Content $path -Encoding utf8
    $dom=Join-Path $temp 'test.log'
    $png=Join-Path $temp "atlas-$size.png"
    $argsList=@('--headless','--disable-gpu','--no-first-run','--disable-background-networking','--dump-dom',
        ('--user-data-dir="'+$temp+'\headless"'),('--screenshot="'+$png+'"'),"--window-size=$size",([uri]::new($path).AbsoluteUri))
    $p=Start-Process -FilePath $Chrome -WindowStyle Hidden -PassThru -RedirectStandardOutput $dom -ArgumentList $argsList
    if(!$p.WaitForExit(30000)){ $p.Kill();throw "Atlas timed out at $size" }
    $p.WaitForExit()
    $title=[regex]::Match((Get-Content -Raw $dom),'<title>(.*?)</title>').Groups[1].Value
    if($p.ExitCode -ne 0 -or $title -ne 'Atlas checks passed'){throw "Atlas tests failed at $size ($title)"}
    "$edition $size $title"
}
