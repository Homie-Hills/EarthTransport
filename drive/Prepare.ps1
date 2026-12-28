#Requires -Version 7
param([ValidatePattern('^Rail[A-Za-z0-9]+$')][string]$Profile='RailSteamA',[string]$Source='WestBore10')
$ErrorActionPreference='Stop'
$base='D:\VintageModding\EarthTransport'
$root=Split-Path $PSScriptRoot
$py="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe"
if($Source -eq 'RailSteamA'){
    $orig="$base\DriveLab\VintageStoryLab\$Source"
}elseif($Source -match '^RailTerrain[A-Za-z0-9]+$'){
    $orig="$base\DriveLab\VintageStoryLab\$Source"
    if($Source -like 'RailTerrainLocal*'){$orig="$env:LOCALAPPDATA\EarthTransport\DriveLab\VintageStoryLab\$Source"}
}elseif($Source -match '^WestTerrainLocal[A-Za-z0-9]+$'){
    $orig="$env:LOCALAPPDATA\EarthTransport\ScaleLab\VintageStoryLab\$Source"
}elseif($Source -match '^West[A-Za-z0-9]+$'){
    $orig="$base\ScaleLab\VintageStoryLab\$Source"
}else{throw 'Invalid source'}
$src=Get-Content "$orig/session.json" -Raw|ConvertFrom-Json
if($src.world -notmatch '^[a-f0-9]{32}$' -or (Get-Process -Id $src.pid -ErrorAction SilentlyContinue)){throw 'Expected a stopped source'}
$folder="$base\DriveLab\VintageStoryLab\$Profile"
if($Profile -like 'RailTerrainLocal*'){
    if((Get-PSDrive C).Free -lt 8GB){throw 'Insufficient local storage'}
    $folder="$env:LOCALAPPDATA\EarthTransport\DriveLab\VintageStoryLab\$Profile"
}
if(Test-Path $folder){throw 'Use a fresh profile'}
$sourceDir="$orig\$($src.world)"
$id=[guid]::NewGuid().ToString('N')
$dir="$folder\$id"
$cfg=Get-Content "$sourceDir/serverconfig.json" -Raw|ConvertFrom-Json
if($cfg.WorldConfig.WorldConfiguration.earthWorldSize -ne '10'){throw 'Wrong scale'}
New-Item -ItemType Directory -Path "$dir\Saves","$dir\ModData","$dir\DriveTest" -Force|Out-Null
if($Source -eq 'RailSteamA'){'require existing engines'|Set-Content "$dir/DriveTest/return.txt"}
if($Source -like 'WestTerrain*' -or $Source -like 'RailTerrain*'){
    if($Profile -notlike 'RailTerrain*'){throw 'Use a RailTerrain profile'}
    $version=& "$root/worldpilot/Version.ps1" $Source
    (Get-FileHash "$sourceDir/Mods/earthtransport_$version.zip").Hash|Set-Content "$dir/DriveTest/terrain.sha256"
    $null=New-Item -ItemType Directory -Path "$dir/DemandTest"
    Copy-Item -LiteralPath "$sourceDir/DemandTest/positions.json" -Destination "$dir/DemandTest/positions.json"
    if($Profile -like 'RailTerrainAutoRepair*' -and $Source -like 'WestTerrainAutoFinal*'){
        Copy-Item "$sourceDir/DemandTest/requests.txt" "$dir/DemandTest/requests.txt"
        Move-Item -LiteralPath "$dir/DriveTest/terrain.sha256" -Destination "$dir/DriveTest/source.sha256"
        $Source|Set-Content "$dir/DriveTest/source.txt"
    }
    if($Source -like 'RailTerrain*'){Copy-Item -LiteralPath "$sourceDir/DriveTest/motion.json" -Destination "$dir/DriveTest/motion.json"}
}
$cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
$cfg.WorldConfig.WorldName='Earth Transport - European Railways 1-10'
$cfg.Ip='127.0.0.1'
$cfg.Upnp=$cfg.AdvertiseServer=$false
$cfg.ModPaths=@('Mods',"$dir\Mods")
$cfg|ConvertTo-Json -Depth 50|Set-Content "$dir/serverconfig.json"
Copy-Item "$sourceDir/servermagicnumbers.json" "$dir/servermagicnumbers.json"
$save="$sourceDir\Saves\default.vcdbs"
$part="$dir\Saves\default.vcdbs.partial"
& $py -B "$root/complete/tests/stage_save.py" $save $part
if($LASTEXITCODE){throw 'Source check failed'}
Move-Item -LiteralPath $part -Destination "$dir\Saves\default.vcdbs"
Copy-Item "$sourceDir\ModData\earth" "$dir\ModData\earth" -Recurse
@{pid=2147483647;ticks='0';world=$id;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content "$folder/session.json"
Write-Output "Prepared $Profile"
