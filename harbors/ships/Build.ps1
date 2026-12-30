param([string]$Game="$env:APPDATA\Vintagestory",[string]$Ships="$PSScriptRoot\.work\ships-0.1.7.zip")
$ErrorActionPreference='Stop'
$work="$PSScriptRoot\.work"
New-Item -ItemType Directory -Path $work -Force | Out-Null
$archive=[IO.Compression.ZipFile]::OpenRead((Resolve-Path $Ships).Path)
try {
    [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry("Ships.dll"),"$work\Ships.dll",$true)
} finally { $archive.Dispose() }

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
$refs += 'VintagestoryAPI.dll','VintagestoryLib.dll','Lib\Newtonsoft.Json.dll','Lib\protobuf-net.dll' | ForEach-Object { "/r:$Game\$_" }
dotnet $csc /nologo /nowarn:1701,0649 /nostdlib /target:library /optimize+ /deterministic "/out:$work\EtShipProbe.dll" "/r:$work\Ships.dll" $refs "$PSScriptRoot\ShipProbe.cs"
if ($LASTEXITCODE) { throw "Failed to compile ship probe" }
Compress-Archive -LiteralPath "$work\EtShipProbe.dll","$PSScriptRoot\modinfo.json" -DestinationPath "$work\etshipprobe_0.1.0.zip" -Force
