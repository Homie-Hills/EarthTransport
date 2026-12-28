param([switch]$Test,[string]$Game = "$env:APPDATA\Vintagestory", [string]$Mods = "$PSScriptRoot\.work\mods")
$ErrorActionPreference = 'Stop'
$work = "$PSScriptRoot\.work"
$dist = "$PSScriptRoot\dist"
$out = "$work\stage"
New-Item -ItemType Directory -Force -Path $out,$dist | Out-Null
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
foreach ($pair in @{'earth-2.2.1.zip'='EarthMap.dll'; 'rnrworldgen_0.42.0.zip'='rnrworldgen.dll'; 'vpairfields_0.2.12.zip'='vpairfields.dll'}.GetEnumerator()) {
    $archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path "$Mods\$($pair.Key)").Path)
    try {
        $dll = "$work\$($pair.Value)"
        [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry($pair.Value),$dll,$true)
        $refs += "/r:$dll"
    } finally { $archive.Dispose() }
}
$src = "$PSScriptRoot\src"
$files = (Get-ChildItem $src -Filter '*.cs').FullName
dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$out\EarthTransport.dll" $refs $files
if ($LASTEXITCODE) { throw 'Build failed' }
Copy-Item "$src\*.json" $out -Force
Copy-Item "$src\assets" -Destination $out -Recurse -Force
$version = (Get-Content "$src\modinfo.json" -Raw | ConvertFrom-Json).version
$zip = "$dist\earthtransport_$version.zip"
Compress-Archive -LiteralPath "$out\EarthTransport.dll","$out\modinfo.json","$out\worldconfig.json","$out\assets" -DestinationPath $zip -Force
Write-Output "Built $zip"


if($Test){
    $probe="$work\pilotcheck"
    New-Item -ItemType Directory -Force -Path $probe|Out-Null
    Copy-Item "$PSScriptRoot\tests\modinfo.json" $probe -Force
    $archive=[IO.Compression.ZipFile]::OpenRead((Resolve-Path "$Mods\rustandrailroads_3.2.0.zip").Path)
    try {
        [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry("rustandrailroads2.dll"),"$work\rustandrailroads2.dll",$true)
    } finally { $archive.Dispose() }
    dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$probe\PilotCheck.dll" $refs "/r:$work\rustandrailroads2.dll" "$PSScriptRoot\tests\PilotCheck.cs"
    if ($LASTEXITCODE) { throw 'Test probe compilation failed' }
}
