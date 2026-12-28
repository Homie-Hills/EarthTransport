param([switch]$Europe)
# Start the stopped lab preview once with exactly the release dependency list.
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$lab="$project\..\..\VS-Lab\Lab.ps1"
$local=$env:LOCALAPPDATA
$env:LOCALAPPDATA="$local\EarthTransport\BatchLab"
$profile=if($Europe){'EuropePilot'}else{'BalticComplete'}
$patch=if($Europe){"$project\..\europe\dist\earthtransport_0.8.0.zip"}else{"$project\dist\earthtransport_0.7.1.zip"}
$root="$env:LOCALAPPDATA\VintageStoryLab\$profile"
$old=Get-Content "$root\session.json" -Raw|ConvertFrom-Json
if($old.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $old.pid -ErrorAction SilentlyContinue)){throw 'Check profile'}
$dir=Join-Path $root $old.world
if(!(Test-Path "$dir\FullCheck\unplayed-lab-copy") -or (Test-Path "$dir\Saves\default.vcdbs-wal")){throw 'Check stopped data'}
$mods=@((Get-Content "$project\..\versions.json" -Raw | ConvertFrom-Json)|ForEach-Object {
    $file="$project\..\.work\mods\$($_.File)"
    if((Get-FileHash $file).Hash -ne $_.Hash){throw "Dependency mismatch $file"}
    $file
}) + $patch
& $lab start -Headless -Style preset-surviveandbuild -Profile $profile -Mod $mods -NoWait|Out-Null
try{
    & $lab ready -Profile $profile|Out-Null
    Start-Sleep -Seconds 6
    $log=Get-Content "$dir\Logs\server-main.log"
    if($log -match '\[Error\]|\[Fatal\]|Exception|\[LVFull\]'){throw 'Check startup log'}
    foreach($flag in 'Removed 14 structure groups','Lore dungeons off','Story locations off','Start queue 0.'){
        if(!($log -match ([regex]::Escape($flag)))){throw "Missing startup confirmation $flag"}
    }
    ($log|Where-Object {$_ -match '\[EarthTransport\] (Start queue|Regional plan)'})
}finally{
    & $lab stop -Profile $profile
    $env:LOCALAPPDATA=$local
}

