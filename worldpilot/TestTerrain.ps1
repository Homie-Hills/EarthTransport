#Requires -Version 7
param([ValidatePattern('^WestTerrain[A-Za-z0-9]+$')][string]$Profile='WestTerrainLocalC',
      [ValidatePattern('^RailTerrain[A-Za-z0-9]+$')][string]$Drive='RailTerrainLocalC',
      [switch]$DriveOnly)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
$local=$env:LOCALAPPDATA
$tmp=$env:TEMP
$oldTmp=$env:TMP
if(!$DriveOnly){
    $requests=@('元朗 Yuen Long > HK · C9','VHHH',"Hall's Creek > Rinadeena",'Mettlach > Besseringen (Saar)','Hojsova Stráž-Brčálník > Špičák','Hämerten > Schönhausen (Elbe)','Bartnica > Świerki Dolne','Claymont > Marcus Hook','BW · C31 > Pilane','Progreso > 18 de Mayo','FBSK','SUMU','KDOV','YMHB')
    & "$root/adaptive/Smoke.ps1" -Scale 10 -Profile $Profile -Terrain -Requests $requests
}
& $py -B "$PSScriptRoot/regression.py" $Profile
if($LASTEXITCODE){throw 'Inspect construction report'}
& "$root/drive/Build.ps1" -Terrain
& "$root/drive/Prepare.ps1" -Profile $Drive -Source $Profile
try{
    $stations=@('元朗 Yuen Long',"Hall's Creek",'Mettlach','Špičák','Hämerten','Bartnica','Claymont','Pilane','Progreso')
    & "$root/drive/Run.ps1" -Terrain -Profile $Drive -Tests $stations
}finally{
    $env:LOCALAPPDATA=$local
    $env:TEMP=$tmp
    $env:TMP=$oldTmp
}
& $py -B "$PSScriptRoot/verify_drive.py" $Profile $Drive
if($LASTEXITCODE){throw 'Inspect drive report'}
