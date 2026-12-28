$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$target="$env:LOCALAPPDATA\EarthTransport\BuildLV\Scale"
New-Item -ItemType Directory -Force -Path $target|Out-Null
$csc=dotnet --list-sdks | ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll" }
} | Select-Object -Last 1
$runtime=dotnet --list-runtimes |ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}
} | Select-Object -Last 1
$refs=Get-ChildItem $runtime -Filter 'System*.dll' | Where-Object Name -NotMatch '\.Native' | ForEach-Object { "/r:$($_.FullName)" }
dotnet $csc /nologo /optimize+ /nostdlib /target:exe "/out:$target\Scale.dll" $refs "$PSScriptRoot\Scale.cs" "$root\src\SpatialIndex.cs"
if($LASTEXITCODE){throw 'Index test failed to compile'}
'{"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.NETCore.App","version":"10.0.0"}}}' |Set-Content "$target\Scale.runtimeconfig.json"
$result=dotnet "$target\Scale.dll"
if($LASTEXITCODE){throw 'Index test failed'}
$result|Tee-Object "$root\results\scale.json"
