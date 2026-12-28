#Requires -Version 7
param([switch]$Highlands,[switch]$RetrySurvey,[switch]$Refinement,[switch]$Yards,[switch]$Spacing,[switch]$Origin,[switch]$ClearPath,[switch]$Fallback,[switch]$MappedStops)
if($MappedStops){$Fallback=$true}
if($Fallback){$ClearPath=$true}
if($ClearPath){$Origin=$true}
if($Origin){$Spacing=$true}
if($Spacing){$Yards=$true}
if($Yards){$Refinement=$true}
if($Refinement){$RetrySurvey=$true}
# Compile in a private temp directory with the pinned mod dependencies.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$runtime="$root/.work/runtime"
$game="$env:APPDATA/Vintagestory"
$tfm=(Get-Content "$game/Vintagestory.runtimeconfig.json" -Raw|ConvertFrom-Json).runtimeOptions.tfm.Substring(3)
$sdk=dotnet --list-sdks | ForEach-Object {
    if($_ -match '^([0-9.]+) \[(.*)\]$'){Join-Path $Matches[2] "$($Matches[1])/Roslyn/bincore/csc.dll"}
} | Select-Object -Last 1
$framework=dotnet --list-runtimes | ForEach-Object {
    if($_ -match '^Microsoft.NETCore.App ([0-9.]+) \[(.*)\]$' -and $Matches[1].StartsWith("$tfm.")){
        Join-Path $Matches[2] $Matches[1]
    }
} | Select-Object -Last 1
$refs=@(Get-ChildItem $framework -Filter 'System*.dll'|Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"})
$refs+="/r:$runtime/rnrworldgen.dll","/r:$runtime/EarthMap.dll","/r:$game/VintagestoryAPI.dll","/r:$game/Lib/0Harmony.dll"
$src=@("$PSScriptRoot/MountainTest.cs","$root/Mountain.cs","$root/Viaduct.cs","$root/../adaptive/Crossing.cs")
$defines=@('/define:WORLDPILOT')
if($MappedStops){$defines+='/define:MAPPEDSTOPS'}
if($Fallback){$defines+='/define:FALLBACK'}
if($ClearPath){$defines+='/define:CLEARPATH'}
if($Origin){$defines+='/define:ORIGIN';$src+="$root/Vegetation.cs","$PSScriptRoot/VegetationTest.cs"}
if($Spacing){$defines+='/define:SPACING'}
if($Yards){$defines+='/define:YARDS'}
if($Refinement){$defines+=@('/define:CRITICAL','/define:REFINEMENT')}
if($RetrySurvey){$defines+='/define:RETRYSURVEY'}
if($Highlands -or $RetrySurvey){
    $defines+='/define:AUTOMATIC'
    $src+="$PSScriptRoot/HighlandsTest.cs","$root/Highlands.cs"
}
$scratch=[IO.Directory]::CreateTempSubdirectory('et-mountain-')
$dll=Join-Path $scratch.FullName MountainTest.dll
try{
    dotnet $sdk /nologo /nostdlib /nowarn:1701 /optimize+ /target:exe $defines "/out:$dll" $refs $src
    if($LASTEXITCODE){throw 'Mountain check compilation failed'}
    dotnet exec --runtimeconfig "$game/Vintagestory.runtimeconfig.json" $dll $runtime $game "$game/Lib"
    if($LASTEXITCODE){throw 'Mountain check failed'}
}finally{
    if(Test-Path -LiteralPath $dll){Remove-Item -LiteralPath $dll}
    $scratch.Delete()
}
