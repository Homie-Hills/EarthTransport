$ErrorActionPreference="Stop"
$target=(Resolve-Path "$PSScriptRoot\..\.work").Path
$game="$env:APPDATA\Vintagestory"
$csc=dotnet --list-sdks |ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll" }
} |Select-Object -Last 1
$runtime=dotnet --list-runtimes|ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}
}|Select-Object -Last 1
$refs=Get-ChildItem $runtime -Filter 'System*.dll' |Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"}
$refs+='EarthMap','rnrworldgen','vpairfields'|ForEach-Object{"/r:$target\$_.dll"}
dotnet $csc /nologo /nowarn:1701 /optimize+ /nostdlib /target:exe "/out:$target\Crossings.dll" $refs "/r:$game\Lib\0Harmony.dll" "$PSScriptRoot\Crossings.cs" "$PSScriptRoot\..\Crossing.cs"
if($LASTEXITCODE){throw 'Compilation failed'}
Copy-Item "$game\Vintagestory.runtimeconfig.json" "$target\Crossings.runtimeconfig.json" -Force
dotnet "$target\Crossings.dll" "$target" "$target\central-stage" "$game" "$game\Lib"
if($LASTEXITCODE){throw 'Scale inspection failed'}

