#Requires -Version 7
param([Parameter(Mandatory)][ValidatePattern('^West[A-Za-z0-9]+$')][string]$Profile,
      [string[]]$Requests,[switch]$Restart,[switch]$Prepare)
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$lab="$project\..\VS-Lab\Lab.ps1"
$local=$env:LOCALAPPDATA
$base="D:\VintageModding\EarthTransport\WestLab"
$folder="$base\VintageStoryLab\$Profile"
if((Get-PSDrive D).Free -lt 15GB){throw 'Need drive space for a test world'}
if(!(Test-Path $folder)){
    if($Restart){throw 'Missing test world'}
    $b="$local\EarthTransport\BatchLab\VintageStoryLab\EuropePilot"
    $source=Join-Path $b (Get-Content "$b/session.json" -Raw|ConvertFrom-Json).world
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$folder\$slug"
    New-Item -Path "$dir\DemandTest","$dir\Saves","$dir\ModData" -ItemType Directory -Force|Out-Null
    $cfg=Get-Content "$source\serverconfig.json" -Raw|ConvertFrom-Json
    $cfg.ModPaths=@('Mods',"$dir\Mods")
    $cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
    $cfg.WorldConfig.WorldName="Transport on demand trial"
    $cfg.Ip='127.0.0.1'
    $cfg.Upnp=$cfg.AdvertiseServer=$false
    $cfg|ConvertTo-Json -Depth 50|Set-Content "$dir\serverconfig.json"
    Copy-Item -LiteralPath "$source\ModData\earth" -Destination "$dir\ModData" -Recurse
    $magic=Get-Content "$source\servermagicnumbers.json" -Raw|ConvertFrom-Json
    $magic.CompressedChunkTTL=120000
    $magic.UncompressedChunkTTL=30000
    $magic.MaxWorldgenThreads=1
    $magic|ConvertTo-Json -Depth 15|Set-Content "$dir\servermagicnumbers.json"
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content "$folder\session.json"
}
$session=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
if($session.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Check session'}
$dir=Join-Path $folder $session.world
if($Prepare){return}
if(!(Test-Path "$dir/DemandTest") -or (Test-Path "$dir/Saves/default.vcdbs-wal")){throw 'Check test save'}
$report="$dir/DemandTest/result.json"
if($Restart){
    if(!(Test-Path $report)){throw 'Check prior run'}
    Move-Item -LiteralPath $report -Destination "$dir/DemandTest/prior-$([guid]::NewGuid().ToString('N')).json"
}else{
    if(!$Requests -or (Test-Path "$dir/Saves/default.vcdbs")){throw 'Use a fresh lab and pass a selection'}
    $Requests|Set-Content "$dir/DemandTest/requests.txt"
}
$mods=@(foreach($pin in (Get-Content "$project/versions.json" -Raw|ConvertFrom-Json)){
    $file="$project\.work\mods\$($pin.File)"
    if((Get-FileHash -LiteralPath $file).Hash -ne $pin.Hash){throw 'Dependency mismatch'}
    $file
}) + "$PSScriptRoot\dist\earthtransport_0.10.0.zip","$PSScriptRoot\.work\LVCheck"
$env:LOCALAPPDATA=$base
$oldTemp=$env:TEMP
$oldTmp=$env:TMP
try{
    New-Item -ItemType Directory -Path "$base\Temp" -Force|Out-Null
    $env:TEMP=$env:TMP="$base\Temp"
    & $lab start -Headless -Style preset-surviveandbuild -Profile $Profile -Mod $mods -NoWait |Out-Null
    $session=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
    $deadline=[datetime]::UtcNow.AddMinutes(15)
    while([datetime]::UtcNow -lt $deadline){
        Start-Sleep -Seconds 4
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Test server stopped'}
        if((Get-PSDrive D).Free -lt 12GB){throw 'Insufficient space'}
        if(Test-Path $report){
            (Get-Content $report -Raw |ConvertFrom-Json).replies
            return
        }
    }
    throw 'Demand test timeout'
}finally{
    try{& $lab stop -Profile $Profile}
    catch{
        if(Get-Process -Id $session.pid -ErrorAction SilentlyContinue){
            Wait-Process -Id $session.pid -Timeout 150
        }
        if((Test-Path "$dir/Saves/default.vcdbs-wal") -or !(Test-Path $report)){throw}
    }finally{$env:LOCALAPPDATA=$local;$env:TEMP=$oldTemp;$env:TMP=$oldTmp}
}

