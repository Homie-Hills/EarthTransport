#Requires -Version 7
# Use a separate West... profile per scale. -Restart replays the original requests.
param(
    [Parameter(Mandatory)][ValidatePattern('^West[A-Za-z0-9]{1,36}$')][string]$Profile,
    [Parameter(Mandatory)][ValidateSet('5','10','25','50','100')][int]$Scale,
    [string[]]$Requests,
    [switch]$Restart,
    [switch]$Prepare,
    [switch]$WorldPilot,
    [switch]$Terrain
)
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$lab="$project\..\VS-Lab\Lab.ps1"
$base='D:\VintageModding\EarthTransport\ScaleLab'
if($Profile -like 'WestTerrainLocal*'){
    if(!$Terrain -or (Get-PSDrive C).Free -lt 10GB){throw 'Local terrain trial requires 10 GiB free on C'}
    $base="$env:LOCALAPPDATA\EarthTransport\ScaleLab"
}
$folder="$base\VintageStoryLab\$Profile"
$local=$env:LOCALAPPDATA
$oldTemp=$env:TEMP
$oldTmp=$env:TMP
$style='preset-surviveandbuild' # VS-Lab session marker. The saved server config selects Earth.

function Get-ScaleSessionProcess($Session){
    $proc=Get-Process -Id $Session.pid -ErrorAction SilentlyContinue
    if($proc -and $proc.StartTime.ToUniversalTime().Ticks.ToString() -eq $Session.ticks){$proc}
}

function Get-EarthScalePreset($Archive,[int]$Denominator){
    $zip=[IO.Compression.ZipFile]::OpenRead($Archive)
    try{
        $reader=[IO.StreamReader]::new($zip.GetEntry('worldconfig.json').Open())
        try{$config=$reader.ReadToEnd()|ConvertFrom-Json -AsHashtable}
        finally{$reader.Dispose()}
    }finally{$zip.Dispose()}
    # Earth 2.2.1 offers 5 in the selector but has no earth-5 play style.
    # Keep the 1:10 linear terrain and 1024 height for the larger world.
    $template=[math]::Max(10,$Denominator)
    $choices=@($config.playStyles|Where-Object { $_.worldConfig.earthWorldSize -eq "$template" })
    if($choices.Count -ne 1){throw "Missing unique Earth preset for 1:$template"}
    $preset=$choices[0]
    $preset.worldConfig.earthWorldSize="$Denominator"
    $preset.worldConfig.polarEquatorDistance=[string](10000000/$Denominator)
    $preset.worldConfig.earthSpawn='riga'
    $preset.worldConfig.earthGlo90Download='needed'
    # EarthMap.Core.SpawnSearch.SizeFor rounds north-south length to regions.
    # Cylinder World reserves 16,384 blocks of seam ocean at either end of X.
    $z=[int](512*[math]::Round(40075017.0/(1024*$Denominator)))
    $preset.worldConfig.worldWidth=[string](2*$z+32768)
    $preset.worldConfig.worldLength=[string]$z
    return $preset
}

if($Prepare -and $Restart){throw 'Choose either -Prepare or -Restart'}
if(!$Prepare -and !$Restart -and (!$Requests -or ($Requests|Where-Object { [string]::IsNullOrWhiteSpace($_) -or $_ -match '[\r\n]' }))){
    throw 'Pass at least one nonempty single-line -Requests entry for a fresh trial'
}
if((Get-PSDrive D).Free -lt 15GB){throw 'Need 15 GiB free on D for a scale trial'}
$pins=Get-Content "$project/versions.json" -Raw|ConvertFrom-Json
$mods=@(foreach($pin in $pins){
    $file="$project\.work\mods\$($pin.File)"
    if((Get-FileHash -LiteralPath $file).Hash -ne $pin.Hash){throw "Dependency mismatch for $($pin.Id)"}
    $file
})
$earth=$pins|Where-Object Id -eq 'earth'
$preset=Get-EarthScalePreset "$project\.work\mods\$($earth.File)" $Scale
$x=[int]$preset.worldConfig.worldWidth
$y=[int]$preset.worldConfig.earthWorldHeight
$z=[int]$preset.worldConfig.worldLength
if($Terrain){
    if($Scale -ne 10 -or $Profile -notlike 'WestTerrain*' -or $WorldPilot){throw 'Use an isolated WestTerrain profile at 1:10'}
    $mods+="$project\worldpilot\.work\terrain\dist\earthtransport_0.11.1-terrain.zip","$project\worldpilot\.work\terrain\runtime\LVCheck"
    if($Profile -like 'WestTerrain*Auto*'){
        $version=& "$project/worldpilot/Version.ps1" $Profile
        $mods[-2]="$project\worldpilot\.work\auto\dist\earthtransport_$version.zip"
        $mods[-1]="$project\worldpilot\.work\auto\runtime\LVCheck"
    }
    if($Profile -like 'WestTerrainLocalAutoFitScan*'){$mods[-1]="$project\worldpilot\.work\auto\CutSurvey"}
    if($Profile -like 'WestTerrainLocalSurvey*'){$mods[-1]="$project\worldpilot\.work\terrain\SurveyProbe"}
}elseif($WorldPilot){
    if($Scale -ne 10 -or $Profile -notlike 'WestWorld*'){throw 'Use a separate WestWorld profile at 1:10'}
    $mods+="$project\worldpilot\.work\dist\earthtransport_0.11.0-pilot.zip","$project\worldpilot\.work\runtime\LVCheck"
}else{
    if($Profile -like 'WestWorld*' -or $Profile -like 'WestTerrain*'){throw 'Reserved test profile'}
    $mods+="$PSScriptRoot\dist\earthtransport_0.11.0.zip","$PSScriptRoot\.work\LVCheck"
}
if(!$Prepare){
    foreach($mod in $mods){if(!(Test-Path -LiteralPath $mod)){throw "Missing staged mod $mod"}}
}
[void][IO.Directory]::CreateDirectory($base)
$lock=[IO.File]::Open("$base\$Profile.lock",'OpenOrCreate','ReadWrite','None')
try{
    if(!(Test-Path -LiteralPath $folder)){
        if($Restart){throw 'Missing scale trial world'}
        $pilot="$local\EarthTransport\BatchLab\VintageStoryLab\EuropePilot"
        $prior=Get-Content "$pilot\session.json" -Raw|ConvertFrom-Json
        if($prior.world -notmatch '^[0-9a-f]{32}$' -or (Get-ScaleSessionProcess $prior)){
            throw 'The EuropePilot cache must come from a stopped lab profile'
        }
        $source=Join-Path $pilot $prior.world
        $slug=[guid]::NewGuid().ToString('N')
        $dir="$folder\$slug"
        $cfg=Get-Content "$source\serverconfig.json" -Raw|ConvertFrom-Json -AsHashtable
        $cfg.ModPaths=@('Mods',"$dir\Mods")
        $cfg.Ip='127.0.0.1'
        $cfg.Upnp=$cfg.AdvertiseServer=$false
        $cfg.MapSizeX=$x
        $cfg.MapSizeY=$cfg.WorldConfig.MapSizeY=$y
        $cfg.MapSizeZ=$z
        $cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
        $cfg.WorldConfig.WorldName="Earth Transport 1:$Scale demand trial"
        $cfg.WorldConfig.PlayStyle=$preset.code
        $cfg.WorldConfig.PlayStyleLangCode=$preset.langCode
        $cfg.WorldConfig.WorldType=$preset.worldType
        # Preserve the pilot's transport, RnR and airfield options.
        foreach($key in $preset.worldConfig.Keys){
            $cfg.WorldConfig.WorldConfiguration[$key]=$preset.worldConfig[$key]
        }
        $magic=Get-Content "$source\servermagicnumbers.json" -Raw|ConvertFrom-Json
        $magic.CompressedChunkTTL=120000
        $magic.UncompressedChunkTTL=30000
        $magic.MaxWorldgenThreads=1
        New-Item -Path "$dir\DemandTest","$dir\Saves","$dir\ModData" -ItemType Directory -Force|Out-Null
        $cfg|ConvertTo-Json -Depth 50|Set-Content "$dir\serverconfig.json"
        $magic|ConvertTo-Json -Depth 15|Set-Content "$dir\servermagicnumbers.json"
        Copy-Item -LiteralPath "$source\ModData\earth" -Destination "$dir\ModData" -Recurse
        @{pid=2147483647;ticks='0';world=$slug;mode='server';style=$style}|ConvertTo-Json|Set-Content "$folder\session.json"
    }
    $session=Get-Content "$folder\session.json" -Raw|ConvertFrom-Json
    if($session.world -notmatch '^[0-9a-f]{32}$' -or $session.mode -ne 'server' -or
       $session.style -ne $style -or (Get-ScaleSessionProcess $session)){throw 'Check scale lab session'}
    $dir=Join-Path $folder $session.world
    $cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
    $save="$dir\Saves\default.vcdbs"
    if($cfg.WorldConfig.SaveFileLocation -ne $save -or $cfg.WorldConfig.PlayStyle -ne $preset.code -or
       $cfg.WorldConfig.WorldConfiguration.earthWorldSize -ne "$Scale" -or
       $cfg.MapSizeX -ne $x -or $cfg.MapSizeY -ne $y -or $cfg.MapSizeZ -ne $z -or
       $cfg.WorldConfig.MapSizeY -ne $y -or $cfg.WorldConfig.WorldConfiguration.earthWorldHeight -ne $y){
        throw "Profile geometry differs from 1:$Scale. Use a separate West profile for each scale."
    }
    if(!(Test-Path "$dir\DemandTest") -or (Test-Path "$save-wal")){throw 'Check scale test save'}
    Write-Host "$Profile 1:$Scale ($($preset.code)) $x x $y x $z blocks"
    if($Prepare){return}
    $report="$dir\DemandTest\result.json"
    $selection="$dir\DemandTest\requests.txt"
    if($Restart){
        if(!(Test-Path $save) -or !(Test-Path $report) -or !(Test-Path $selection)){throw 'Check prior scale trial'}
        Move-Item -LiteralPath $report -Destination "$dir\DemandTest\prior-$([guid]::NewGuid().ToString('N')).json"
    }else{
        if((Test-Path $save) -or (Test-Path $report)){throw 'Use a fresh profile or -Restart'}
        $Requests|Set-Content $selection
    }
    $env:LOCALAPPDATA=$base
    $env:TEMP=$env:TMP=[IO.Directory]::CreateDirectory("$dir\Temp").FullName
    # Lab.ps1 rebuilds a shared bridge on every start. Serialize that step only.
    $bridge=[Threading.Mutex]::new($false,'Local\EarthTransportScaleLabBridge')
    $held=$false
    try{
        try{$held=$bridge.WaitOne(120000)}catch [Threading.AbandonedMutexException]{$held=$true}
        if(!$held){throw 'Timed out waiting for the VS-Lab bridge build'}
        & $lab start -Headless -Style $style -Profile $Profile -Mod $mods -NoWait |Out-Null
    }finally{
        if($held){$bridge.ReleaseMutex()}
        $bridge.Dispose()
    }
    try{
        $session=Get-Content "$folder\session.json" -Raw|ConvertFrom-Json
        if($session.world -ne (Split-Path $dir -Leaf)){throw 'Unexpected scale lab world'}
        $deadline=[datetime]::UtcNow.AddMinutes(15)
        while([datetime]::UtcNow -lt $deadline){
            Start-Sleep -Seconds 4
            if(!(Get-ScaleSessionProcess $session)){throw 'Test server stopped'}
            if((Get-PSDrive D).Free -lt 12GB){throw 'Insufficient space on D'}
            if(Test-Path $report){
                (Get-Content $report -Raw|ConvertFrom-Json).replies
                return
            }
        }
        throw 'Scale demand test timeout'
    }finally{
        try{& $lab stop -Profile $Profile}
        catch{
            if(Get-ScaleSessionProcess $session){Wait-Process -Id $session.pid -Timeout 150}
            if((Test-Path "$save-wal") -or !(Test-Path $report)){throw}
        }
    }
}finally{
    $env:LOCALAPPDATA=$local
    $env:TEMP=$oldTemp
    $env:TMP=$oldTmp
    $lock.Dispose()
}
