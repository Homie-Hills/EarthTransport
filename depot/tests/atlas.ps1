param([string]$Chrome='C:\Program Files\Google\Chrome\Application\chrome.exe')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$temp=Join-Path $env:LOCALAPPDATA 'EarthTransport\BuildLV\depot'
New-Item $temp -ItemType Directory -Force|Out-Null
$test=@'
function verify(condition){if(!condition)throw Error('Atlas check failed')}
choose(stations[byName('Tartu')],false);verify($('detail').textContent.includes('No local track'));
choose(stations[byName('Krustpils')],false);verify($('detail').textContent.includes('Clearance untested'));
verify(links.filter(t=>t.tested).length===545);
verify($('depot').options.length===5);
for(const name of ['Alūksne','Liepāja','Skulte','Saurieši']){
 $('depot').value=name;$('depot').onchange();
 verify(chosen.name===name&&zoom>100&&$('detail').textContent.includes('coal stage'));
}
$('all').click();
$('q').value='Rokiskis';$('q').oninput();verify($('results').innerText.includes('Rokiškis'));
$('results').firstChild.click();verify($('cmd').textContent.startsWith('/earth tp '));
$('q').value='EYVI';$('q').oninput();$('results').firstChild.click();verify(chosen.code==='EYVI');
$('clear').click();$('go').click();const len=route.length;verify(len>10);
$('swap').click();verify(route.length===len);
$('to').value=byName('Gavys');$('go').click();verify(route.length===0);
for(const country of ['LV','LT','EE','all'])$(country).click();
$('from').value=byName('Rīga Centrālā');$('to').value=byName('Tartu');$('go').click();
$('depot').value='Skulte';$('depot').onchange();
document.title='Atlas checks passed';
'@
$path=Join-Path $temp 'check.html'
$dom=Join-Path $temp 'test.log'
$png=Join-Path $temp 'trip.png'
(Get-Content "$root\Baltics.html" -Raw).Replace('</script>',"$test</script>")|Set-Content $path
$p=Start-Process -FilePath $Chrome -WindowStyle Hidden -PassThru -RedirectStandardOutput $dom -ArgumentList @('--headless','--disable-gpu','--no-first-run','--dump-dom',('--user-data-dir="'+$temp+'\headless"'),('--screenshot="'+$png+'"'),'--window-size=1170,780',([uri]::new($path).AbsoluteUri))
if(!$p.WaitForExit(15000) -or !(Select-String -Path $dom -Pattern '<title>Atlas checks passed</title>' -Quiet)){throw 'Atlas tests failed'}
'Atlas checks passed'
