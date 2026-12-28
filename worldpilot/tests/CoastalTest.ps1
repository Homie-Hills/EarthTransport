#Requires -Version 7
# Isolated VP Airfields logic test. Optional measured grid uses the pilot ARP.
param([string]$Grid)
$ErrorActionPreference = "Stop"
$pilot = (Resolve-Path "$PSScriptRoot/..").Path
$runtime = @("$pilot/.work/auto/runtime", "$pilot/.work/terrain/runtime", "$pilot/.work/runtime") |
    Where-Object { Test-Path -LiteralPath "$_/vpairfields.dll" } | Select-Object -First 1
if (!$runtime) { throw 'Missing pinned VP Airfields runtime. Build the isolated pilot first.' }
$game = "$env:APPDATA/Vintagestory"
$csc = dotnet --list-sdks | ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])/Roslyn/bincore/csc.dll" }
} | Select-Object -Last 1
$framework = dotnet --list-runtimes | ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$') { Join-Path $Matches[2] $Matches[1] }
} | Select-Object -Last 1
$refs = Get-ChildItem $framework -Filter 'System*.dll' | Where-Object Name -NotMatch '\.Native' |
    ForEach-Object { "/r:$($_.FullName)" }
$inputs = @($runtime, $game, "$game/Lib")
if ($Grid) {
    $airport = Import-Csv "$env:LOCALAPPDATA/EarthTransport/BuildLV/airports.csv" |
        Where-Object ident -EQ 'VHHH' | Select-Object -First 1
    if (!$airport) { throw 'Missing airport reference for the measured grid.' }
    $x = [Math]::Round(1900670.5777777778 + [double]$airport.longitude_deg * 4007936 / 360)
    $z = [Math]::Round(1001984 - [double]$airport.latitude_deg * 1001936 / 90)
    $inputs += @($Grid, $x, $z)
}
$scratch = [IO.Directory]::CreateTempSubdirectory("coastal-")
$dll = Join-Path $scratch.FullName 'CoastalTest.dll'
try {
    dotnet $csc /nologo /nowarn:1701 /optimize+ /nostdlib /target:exe /define:WORLDPILOT "/out:$dll" $refs "/r:$runtime/vpairfields.dll" "/r:$game/Lib/0Harmony.dll" "$PSScriptRoot/CoastalTest.cs" "$pilot/Coastal.cs"
    if ($LASTEXITCODE) { throw 'Coastal test compilation failed' }
    dotnet exec --runtimeconfig "$game/Vintagestory.runtimeconfig.json" $dll $inputs
    if ($LASTEXITCODE) { throw 'Coastal tests failed' }
} finally {
    if (Test-Path -LiteralPath $dll) { Remove-Item -LiteralPath $dll }
    $scratch.Delete()
}
