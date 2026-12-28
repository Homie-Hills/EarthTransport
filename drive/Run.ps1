#Requires -Version 7
param([ValidatePattern('^Rail[A-Za-z0-9]+$')][string]$Profile='RailSteamA',
    [string[]]$Tests=@('Mettlach','Špičák','Hämerten'), [switch]$Player, [switch]$Check, [switch]$Terrain)
$ErrorActionPreference='Stop'
if($Check -and !$Player){throw 'Use -Check with -Player'}
if($Terrain -ne ($Profile -like 'RailTerrain*')){throw 'Use a separate RailTerrain lab for these runs'}
$root=Split-Path $PSScriptRoot
$lab="$root\..\VS-Lab\Lab.ps1"
$base='D:\VintageModding\EarthTransport\DriveLab'
if($Profile -like 'RailTerrainLocal*'){$base="$env:LOCALAPPDATA\EarthTransport\DriveLab"}
$folder="$base\VintageStoryLab\$Profile"
$session=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
if($session.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Check test world'}
$dir="$folder\$($session.world)"
if(!(Test-Path "$dir/DriveTest") -or (Test-Path "$dir/Saves/default.vcdbs-wal")){throw 'Check test save'}
$report="$dir/DriveTest/motion.json"
if($Terrain -and $Player -and !(Test-Path $report)){throw 'Check the prior drive before parking'}
if(((Test-Path "$dir/DriveTest/park.txt") -and !$Player) -or ((Test-Path "$dir/DriveTest/verify.txt") -and !$Check)){throw 'Use a fresh drive profile'}
if(Test-Path $report){Move-Item -LiteralPath $report -Destination "$dir/DriveTest/previous-$([guid]::NewGuid().ToString('N')).json"}
$Tests|Set-Content "$dir/DriveTest/run.txt"
if($Player){'park'|Set-Content "$dir/DriveTest/park.txt"}
if($Check){'verify'|Set-Content "$dir/DriveTest/verify.txt"}
$installed="$env:APPDATA\VintagestoryData\Mods"
if((Get-FileHash "$installed\earthtransport_0.11.0.zip").Hash -ne (Get-Content "$root/adaptive/results/layouts.json" -Raw|ConvertFrom-Json).zipSHA256){throw 'Patch mismatch'}
$mods=@(foreach($pin in (Get-Content "$root/versions.json" -Raw|ConvertFrom-Json)){
    $f="$installed\$($pin.File)"
    if((Get-FileHash -LiteralPath $f).Hash -ne $pin.Hash){throw 'Dependency mismatch'}
    $f
})
if($Terrain){
    $candidate="$root\worldpilot\.work\terrain\dist\earthtransport_0.11.1-terrain.zip"
    if($Profile -like 'RailTerrain*Auto*'){
        $version=& "$root/worldpilot/Version.ps1" $Profile
        $candidate="$root\worldpilot\.work\auto\dist\earthtransport_$version.zip"
    }
    if($Profile -like 'RailTerrainAutoRepair*' -and (Test-Path "$dir/DriveTest/source.sha256")){
        $old=(Get-Content "$root/worldpilot/results/europe-survey.json" -Raw|ConvertFrom-Json).candidate
        $new=(Get-Content "$root/worldpilot/results/europe-columns.json" -Raw|ConvertFrom-Json).candidate
        if($old -ne (Get-Content "$dir/DriveTest/source.sha256")){throw 'Unexpected source build'}
        $one=(Get-FileHash "$root/worldpilot/results/international-0.11.5-survey.json").Hash
        $two=(Get-FileHash "$root/worldpilot/results/international-0.11.7-columns.json").Hash
        if($one -ne $two){throw 'Different international layouts'}
        $new|Set-Content "$dir/DriveTest/terrain.sha256"
    }
    if((Get-FileHash $candidate).Hash -ne (Get-Content "$dir/DriveTest/terrain.sha256")){throw 'Terrain build differs from the generation build'}
    $mods+=$candidate
}else{$mods+="$installed\earthtransport_0.11.0.zip"}
if($Profile -like 'RailTerrain*AutoFit*' -or $Profile -like 'RailTerrain*AutoSurvey*'){$mods+="$PSScriptRoot\.work\AutoFitDrive"}
elseif($Profile -like 'RailTerrain*Auto*'){$mods+="$PSScriptRoot\.work\AutoDrive"}
elseif($Terrain){$mods+="$PSScriptRoot\.work\TerrainDrive"}
else{$mods+="$PSScriptRoot\.work\LVCheck"}
$env:LOCALAPPDATA=$base
$env:TEMP=$env:TMP=[IO.Directory]::CreateDirectory("$dir\Temp").FullName
$bridge=[Threading.Mutex]::new($false,'Local\EarthTransportScaleLabBridge')
$held=$false
try{
    try{$held=$bridge.WaitOne(120000)}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Timed out waiting for the VS-Lab bridge build'}
    & $lab start -Headless -Style preset-surviveandbuild -Profile $Profile -Mod $mods -NoWait|Out-Null
}finally{
    if($held){$bridge.ReleaseMutex()}
    $bridge.Dispose()
}
try{
    $session=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
    $minutes=if($Profile -like 'RailTerrain*Auto*'){30}else{14}
    $deadline=[datetime]::UtcNow.AddMinutes($minutes)
    while([datetime]::UtcNow -lt $deadline){
        Start-Sleep -Seconds 3
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Server stopped'}
        if(!(Test-Path $report)){continue}
        $stream=[IO.File]::Open($report,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        try{
            $reader=[IO.StreamReader]::new($stream)
            try{$r=$reader.ReadToEnd()|ConvertFrom-Json}finally{$reader.Dispose()}
        }finally{$stream.Dispose()}
        if($r.final){
            Copy-Item $report "$PSScriptRoot/results/$Profile-$($session.pid).json"
            $r.runs|Select-Object from,to,done,error,peak,travel
            if($r.error){throw $r.error}
            if(@($r.runs|Where-Object {$_.error -or !$_.done}).Count){throw 'One or more drives failed. See motion.json.'}
            return
        }
    }
    throw 'Drive timeout'
}finally{
    try{& $lab stop -Profile $Profile}
    catch{
        if(Get-Process -Id $session.pid -ErrorAction SilentlyContinue){Wait-Process -Id $session.pid -Timeout 150}
        if((Test-Path "$dir/Saves/default.vcdbs-wal") -or !(Test-Path $report)){throw}
    }
}
