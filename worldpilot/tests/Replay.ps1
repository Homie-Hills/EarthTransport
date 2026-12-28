param([switch]$Refinement,[switch]$Relief,[switch]$Critical,[string]$Filter='*',[string]$Profile='WestTerrainLocalAutoSurveyK')
$ErrorActionPreference='Stop'
$pilot=(Resolve-Path "$PSScriptRoot/..").Path
$runtime="$pilot/.work/auto/runtime"
$game="$env:APPDATA/Vintagestory"
$csc=dotnet --list-sdks|ForEach-Object {if($_ -match '^([0-9.]+) \[(.*)\]$'){Join-Path $Matches[2] "$($Matches[1])/Roslyn/bincore/csc.dll"}}|Select-Object -Last 1
$framework=dotnet --list-runtimes|ForEach-Object {if($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}}|Select-Object -Last 1
$refs=Get-ChildItem $framework -Filter 'System*.dll'|Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"}
$dll="$pilot/.work/Replay.dll"
$sources='tests/Replay.cs','../adaptive/Crossing.cs','../latvia/src/Guide.cs','Viaduct.cs','Fit.cs','BridgeFit.cs','TunnelFit.cs'|ForEach-Object {"$pilot/$_"}
if($Refinement){$Relief=$true;$refs+='/define:REFINEMENT'}
if($Relief){$Critical=$true;$refs+='/define:RELIEF';$sources+="$pilot/Relief.cs"}
if($Critical){$refs+='/define:CRITICAL'}
dotnet $csc /nologo /nowarn:1701,0649 /optimize+ /nostdlib /target:exe /define:WORLDPILOT /define:FIT /define:REPLAY /define:ADAPTIVE /define:MAPPED /define:CENTRAL "/out:$dll" $refs "/r:$runtime/rnrworldgen.dll" "/r:$game/VintagestoryAPI.dll" "/r:$game/Lib/0Harmony.dll" "/r:$game/Lib/Newtonsoft.Json.dll" $sources
if($LASTEXITCODE){throw 'Replay compilation failed'}
if($Profile -ne "RetryModel"){$files=(Get-ChildItem "$env:LOCALAPPDATA/EarthTransport/ScaleLab/VintageStoryLab/$Profile/*/FitFields/$Filter.json" -File).FullName}
if($Profile -eq "RetryModel"){$files=(Get-ChildItem "$pilot/.work/retry/$Filter.json").FullName}
if(!$files){throw "No captured fields"}
dotnet exec --runtimeconfig "$game/Vintagestory.runtimeconfig.json" $dll $runtime $game "$game/Lib" $files
if($LASTEXITCODE){throw "Replay failed"}
