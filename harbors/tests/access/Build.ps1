# Run after building -Harbors. Use the exact preview assembly reference.
param([string]$Game="$env:APPDATA\Vintagestory")
$ErrorActionPreference="Stop"
$folder="$PSScriptRoot\.work"
$out=[IO.Directory]::CreateDirectory("$folder\probe").FullName
$zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path "$PSScriptRoot\..\..\.work\preview\dist\earthtransport_0.12.3.zip"))
try{[IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry("EarthTransport.dll"),"$folder\EarthTransport.dll",$true)}
finally{$zip.Dispose()}
$csc=dotnet --list-sdks|ForEach-Object {
    if($_ -match '^([0-9.]+) \[(.*)\]$'){Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll"}
}|Select-Object -Last 1
$runtime=dotnet --list-runtimes|ForEach-Object {
    if($_ -match '^Microsoft.NETCore.App (10\.0\.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}
}|Select-Object -Last 1
$refs=@(Get-ChildItem $runtime -Filter 'System*.dll' |Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"})
$refs+="/r:$Game\VintagestoryAPI.dll","/r:$Game\Lib\Newtonsoft.Json.dll","/r:$folder\EarthTransport.dll"
dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$out\RoadTest.dll" $refs "$PSScriptRoot\RoadTest.cs"
if($LASTEXITCODE){throw "Road test build failed"}
Copy-Item "$PSScriptRoot\modinfo.json" $out -Force
Compress-Archive -Path "$out\*" -DestinationPath "$folder\etharbortest_0.1.0.zip" -Force
