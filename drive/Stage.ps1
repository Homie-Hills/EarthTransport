#Requires -Version 7
param([ValidatePattern('^Rail(Player|Terrain)[A-Za-z0-9]+$')][string]$Profile='RailPlayerB')
$ErrorActionPreference='Stop'
$game='D:\VintageModding\EarthTransport'
$path="$game\DriveLab\VintageStoryLab\$Profile"
$terrain=$Profile -like 'RailTerrain*'
$count=if($terrain){9}else{3}
$label=if($terrain){'Earth Transport · Terrain Trial 1:10'}else{'Earth Transport · European Railways 1:10'}
$slug=if($terrain){'Terrain-Trial-1-10'}else{'European-Railways-1-10'}
if($Profile -like 'RailTerrainLocal*'){$path="$env:LOCALAPPDATA\EarthTransport\DriveLab\VintageStoryLab\$Profile"}
$root=Split-Path $PSScriptRoot
$sess=Get-Content "$path/session.json" -Raw|ConvertFrom-Json
if($sess.world -notmatch '^[a-f0-9]{32}$' -or (Get-Process -Id $sess.pid -ErrorAction SilentlyContinue)){throw 'Stop the lab first'}
$dir="$path\$($sess.world)"
$record=Get-Content "$dir/DriveTest/motion.json" -Raw|ConvertFrom-Json
if(!$record.final -or $record.error -or $record.runs.Count -ne $count -or @($record.runs|Where-Object {$_.error -or !$_.done -or $_.brake -lt .9 -or [math]::Abs($_.speed) -gt .05 -or $_.world -ne $label}).Count){throw 'Verify parking trial'}
if(!(Test-Path "$dir/DriveTest/verify.txt")){throw 'Verify the parked engines after restarting first'}
$prior=Get-ChildItem "$dir/DriveTest/previous-*.json"|Sort-Object LastWriteTimeUtc -Descending|Select-Object -First 1
$park=Get-Content -LiteralPath $prior.FullName -Raw|ConvertFrom-Json
if(!$park.final -or $park.error -or $park.runs.Count -ne $count -or @($park.runs.id|Sort-Object -Unique).Count -ne $count){throw 'Invalid parking report'}
$spawn=@($park.runs|Where-Object spawn|ForEach-Object spawn)
if($spawn.Count -ne 1){throw 'Expected one safe spawn position'}
foreach($engine in $record.runs){
    if($engine.water -lt 290){throw 'Boiler refill did not persist'}
    $saved=@($park.runs|Where-Object {$_.id -eq $engine.id -and $_.from -eq $engine.from})
    if($saved.Count -ne 1 -or $saved[0].error -or $spawn[0] -ne $engine.defaultSpawn){throw 'Engine or spawn changed after restart'}
}
$dest="$game\$slug"
if(Test-Path $dest){throw 'Keep the existing player profile'}
$installed="$env:APPDATA\VintagestoryData\Mods"
$mods=@(Get-Content "$root/versions.json" -Raw |ConvertFrom-Json)+@([pscustomobject]@{File='earthtransport_0.11.0.zip';Hash=(Get-Content "$root/adaptive/results/layouts.json" -Raw|ConvertFrom-Json).zipSHA256})
if($terrain){
    $mods[-1]=[pscustomobject]@{File='earthtransport_0.11.1-terrain.zip';Hash=(Get-Content "$dir/DriveTest/terrain.sha256" -Raw).Trim()}
    if($mods[-1].Hash -ne (Get-Content "$root/worldpilot/results/europe-regression.json" -Raw|ConvertFrom-Json).candidate){throw 'Regression build mismatch'}
}
$py="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe"
$part="$game\$slug-$($sess.world).partial"
$hash=& $py -B "$root/complete/tests/stage_save.py" "$dir/Saves/default.vcdbs" $part
if($LASTEXITCODE -or $hash -notmatch '^[A-F0-9]{64}$'){throw 'Save did not pass staging checks'}
New-Item -ItemType Directory -Path "$dest\Saves","$dest\Mods","$dest\ModData" -Force|Out-Null
foreach($m in $mods){
    $file="$installed\$($m.File)"
    if($terrain -and $m.File -eq 'earthtransport_0.11.1-terrain.zip'){$file="$root/worldpilot/.work/terrain/dist/$($m.File)"}
    if((Get-FileHash -LiteralPath $file).Hash -ne $m.Hash){throw 'Installed mod changed'}
    Copy-Item -LiteralPath $file -Destination "$dest\Mods"
    if((Get-FileHash -LiteralPath "$dest\Mods\$($m.File)").Hash -ne $m.Hash){throw 'Copy mismatch'}
}
Copy-Item -LiteralPath "$dir\ModData\earth" -Destination "$dest\ModData\earth" -Recurse
Move-Item -LiteralPath $part -Destination "$dest\Saves\$slug.vcdbs"
if($terrain){$hash|Set-Content "$root/worldpilot/results/save.sha256"}
else{$hash|Set-Content "$PSScriptRoot/results/save.sha256"}
"Staged $dest"
