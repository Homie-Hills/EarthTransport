#Requires -Version 7
# Exercise a copy of a stopped survey build without overwriting the failed save.
param([ValidatePattern('^RailTerrainAutoRepair[A-Za-z0-9]+$')][string]$Profile='RailTerrainAutoRepairH',
    [ValidatePattern('^WestTerrainAutoFinal[A-Za-z0-9]+$')][string]$Source='WestTerrainAutoFinalG',
    [switch]$Prepared,[switch]$AuditOnly)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
$report=Get-Content "$PSScriptRoot/results/$Source.json" -Raw|ConvertFrom-Json
if(!$AuditOnly){
    if(!$Prepared){& "$root/drive/Prepare.ps1" -Source $Source -Profile $Profile}
    $local=$env:LOCALAPPDATA
    $tmp=$env:TEMP
    $prior=$env:TMP
    try{
        & "$root/drive/Run.ps1" -Terrain -Profile $Profile -Tests @($report.nodeOffsets.from)
    }finally{
        $env:LOCALAPPDATA=$local
        $env:TEMP=$tmp
        $env:TMP=$prior
    }
}
& $py -B "$PSScriptRoot/regression.py" $Profile
if($LASTEXITCODE){throw "Recheck stored nodes and route availability"}
& $py -B "$PSScriptRoot/verify_drive.py" $Profile $Profile
if($LASTEXITCODE){throw "Check motion and runway evidence"}
