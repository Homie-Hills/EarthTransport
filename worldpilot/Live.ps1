#Requires -Version 7
param([ValidatePattern('^WestWorld[A-Za-z0-9]+$')][string]$Profile='WestWorldA',[switch]$Restart,[switch]$HongKongFirst)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$requests=@('Claymont > Marcus Hook','BW · C31 > Pilane','元朗 Yuen Long > HK · C9',"Hall's Creek > Rinadeena",'Progreso > 18 de Mayo','FBSK','SUMU','KDOV','YMHB','VHHH')
if($HongKongFirst){$requests=@('VHHH','元朗 Yuen Long > HK · C9')}
if($Restart){
    & "$root/adaptive/Smoke.ps1" -WorldPilot -Scale 10 -Profile $Profile -Restart
}else{
    & "$root/adaptive/Smoke.ps1" -WorldPilot -Scale 10 -Profile $Profile -Requests $requests
}
$python="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
& $python -B "$PSScriptRoot/report.py" $Profile
if($LASTEXITCODE){throw 'Pilot incomplete. Inspect results/live.json.'}
