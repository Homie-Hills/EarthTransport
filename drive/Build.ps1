param([string]$Game="$env:APPDATA/Vintagestory",[switch]$Terrain,[switch]$Automatic,[switch]$FitProbe)
if($FitProbe){$Automatic=$true}
if($Automatic){$Terrain=$true}
$ErrorActionPreference="Stop"
$lib="$PSScriptRoot/../adaptive/.work"
$out="$PSScriptRoot/.work/LVCheck"
$sources=@("$PSScriptRoot/Steam.cs")
if($Terrain){
    $lib="$PSScriptRoot/../worldpilot/.work/terrain/runtime"
    $out="$PSScriptRoot/.work/TerrainDrive"
    if($Automatic){$lib="$PSScriptRoot/../worldpilot/.work/auto/runtime";$out="$PSScriptRoot/.work/AutoDrive"}
    if($FitProbe){
        $out="$PSScriptRoot/.work/AutoFitDrive"
        $sources+='/define:FITPROBE',"$PSScriptRoot/../worldpilot/SpanProbe.cs"
    }
    $sources+="$PSScriptRoot/../west/tests/DemandProbe.cs","$PSScriptRoot/../worldpilot/Runways.cs"
}
New-Item -ItemType Directory -Force -Path $out|Out-Null
$tfm = (Get-Content "$Game\Vintagestory.runtimeconfig.json" -Raw | ConvertFrom-Json).runtimeOptions.tfm
$runtime = dotnet --list-runtimes | ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App ([0-9.]+) \[(.*)\]$' -and $Matches[1].StartsWith($tfm.Substring(3)+'.')) {
        Join-Path $Matches[2] $Matches[1]
    }
} | Select-Object -Last 1
$csc = dotnet --list-sdks | ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll" }
} | Select-Object -Last 1
if (!$csc -or !$runtime) { throw "Need .NET SDK and $tfm runtime" }
$refs = @(Get-ChildItem $runtime -Filter 'System*.dll' | Where-Object Name -NotMatch '\.Native' | ForEach-Object { "/r:$($_.FullName)" })
$refs += 'VintagestoryAPI.dll','VintagestoryLib.dll','Lib\Newtonsoft.Json.dll','Lib\protobuf-net.dll','Lib\0Harmony.dll' | ForEach-Object { "/r:$Game\$_" }

$refs+="EarthMap","rustandrailroads2","rnrworldgen","vpairfields","central-stage/EarthTransport"|ForEach-Object {"/r:$lib/$_.dll"}
Copy-Item "$PSScriptRoot/../latvia/tests/modinfo.json" "$out/modinfo.json" -Force
dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$out/LVCheck.dll" $refs $sources
if($LASTEXITCODE){throw "Failed to compile trial"}
