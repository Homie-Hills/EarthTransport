#Requires -Version 7
param([Parameter(Mandatory)][ValidatePattern('^WestTerrainLocalAutoFitScan[A-Za-z0-9]+$')][string]$Profile)
$ErrorActionPreference='Stop'
$folder="$env:LOCALAPPDATA/EarthTransport/ScaleLab/VintageStoryLab/$Profile"
if(Test-Path -LiteralPath $folder){throw 'Use a new survey profile.'}
& "$PSScriptRoot/SurveyBuild.ps1" -Cuts
$ids=(Get-Content "$PSScriptRoot/results/fit-connectivity.json" -Raw|ConvertFrom-Json).internationalCutEdgesWithSpans.index
& "$PSScriptRoot/../adaptive/Smoke.ps1" -Scale 10 -Terrain -Profile $Profile -Requests $ids
$s=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
$d="$folder/$($s.world)/DemandTest"
if((Get-Content "$d/result.json" -Raw|ConvertFrom-Json).replies[0] -ne 'Scanned 649 surfaces'){throw 'Incomplete scan'}
Copy-Item -LiteralPath "$d/heights.ndjson" -Destination "$PSScriptRoot/.work/heights.ndjson"
