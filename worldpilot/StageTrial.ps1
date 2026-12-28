#Requires -Version 7
param(
    [ValidatePattern('^RailTerrain[A-Za-z0-9]+$')][string]$Source='RailTerrainLocalC',
    [ValidatePattern('^RailTerrain[A-Za-z0-9]+$')][string]$Profile='RailTerrainLocalParkC'
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$local=$env:LOCALAPPDATA
$temp=$env:TEMP
$tmp=$env:TMP
$py="$local/EarthTransport/BuildLV/env/Scripts/python.exe"
$summary=Get-Content "$PSScriptRoot/results/$Source.json" -Raw|ConvertFrom-Json
& $py -B "$PSScriptRoot/verify_drive.py" $summary.profile $Source
if($LASTEXITCODE){throw 'Source drives must pass before staging'}
if(Test-Path 'D:\VintageModding\EarthTransport\Terrain-Trial-1-10'){throw 'Existing player profile'}
& "$root/drive/Build.ps1" -Terrain
& "$root/drive/Prepare.ps1" -Profile $Profile -Source $Source
foreach($check in @($false,$true)){
    try{
        & "$root/drive/Run.ps1" -Profile $Profile -Tests $summary.motion.runs.from -Terrain -Player -Check:$check
    }finally{
        $env:LOCALAPPDATA=$local
        $env:TEMP=$temp
        $env:TMP=$tmp
    }
}
& "$root/drive/Stage.ps1" -Profile $Profile
