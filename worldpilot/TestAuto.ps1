#Requires -Version 7
param([Parameter(Mandatory)][ValidatePattern('^WestTerrain(Local)?Auto[A-Za-z0-9]+$')][string]$Profile,
      [ValidateSet('controls','expansion','alternate','highlands','clearance','survey')][string]$Panel='controls',
      [switch]$DriveOnly,
      [switch]$SkipDrive,
      [string]$Drive)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
if(!$Drive){$Drive=$Profile -replace '^West','Rail'}
if($Drive -notmatch '^RailTerrain(Local)?Auto[A-Za-z0-9]+$'){throw 'Use an isolated drive profile'}
if((& "$PSScriptRoot/Version.ps1" $Profile) -ne (& "$PSScriptRoot/Version.ps1" $Drive)){
    throw 'Drive and construction profiles must select the same archive'
}
$samples=Get-Content "$PSScriptRoot/results/samples.json" -Raw|ConvertFrom-Json
$requests=$samples.$Panel
if($Panel -eq 'highlands'){
    $requests=@($samples.regions.EC.candidates[0].request,$samples.regions.EC.candidates[1].request,
        $samples.regions.LK.candidates[1].request,'Mettlach > Besseringen (Saar)',"Hall's Creek > Rinadeena")
}
if($Panel -eq 'clearance'){
    $requests=@('Matstapha Coal Terminal > SZ · C46','FDMS','VCBI','Katunayake > Katunayake South - EPZ',
                'IPZ - Katunayake South > Liyanagemulla')
}
if($Panel -eq 'survey'){
    $requests=@($samples.regions.EC.candidates[1].request,$samples.regions.EC.candidates[0].request,
        '元朗 Yuen Long > HK · C9','VHHH',"Hall's Creek > Rinadeena",'Mettlach > Besseringen (Saar)')
}
if(!$DriveOnly){
    if($Panel -eq 'alternate'){
        if($Profile -like 'WestTerrainLocal*'){throw 'Use a separate D profile for this test'}
        $folder="D:/VintageModding/EarthTransport/ScaleLab/VintageStoryLab/$Profile"
        if(Test-Path $folder){throw 'Choose a new second-seed trial'}
        & "$root/adaptive/Smoke.ps1" -Scale 10 -Profile $Profile -Terrain -Prepare
        $session=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
        $config="$folder/$($session.world)/serverconfig.json"
        $cfg=Get-Content $config -Raw|ConvertFrom-Json -AsHashtable
        $cfg.WorldConfig.Seed='825293'
        $cfg|ConvertTo-Json -Depth 50|Set-Content $config
    }
    & "$root/adaptive/Smoke.ps1" -Scale 10 -Profile $Profile -Terrain -Requests $requests
}
& $py -B "$PSScriptRoot/regression.py" $Profile
$construction=$LASTEXITCODE
$report=Get-Content "$PSScriptRoot/results/$Profile.json" -Raw|ConvertFrom-Json
$expectedSeed=if($Panel -eq 'alternate'){825293}else{715191}
if($report.seed -ne $expectedSeed){throw 'Wrong test seed'}
if(($report.requests -join "`n") -ne ($requests -join "`n")){throw 'Wrong panel'}
if($SkipDrive){if($construction){throw 'Construction failed'};return}
# Exercise every route that actually placed even if an unrelated runway was rejected.
if(!$report.finalBuild -or !$report.nodeOffsets.Count -or $report.serverErrors){throw 'Missing or invalid placement report'}
& "$root/drive/Prepare.ps1" -Profile $Drive -Source $Profile
$local=$env:LOCALAPPDATA
$tmp=$env:TEMP
$oldTmp=$env:TMP
try{
    & "$root/drive/Run.ps1" -Terrain -Profile $Drive -Tests @($report.nodeOffsets.from)
}finally{
    $env:LOCALAPPDATA=$local
    $env:TEMP=$tmp
    $env:TMP=$oldTmp
}
& $py -B "$PSScriptRoot/verify_drive.py" $Profile $Drive
if($LASTEXITCODE -or $construction){throw 'Inspect the construction and driving reports'}
