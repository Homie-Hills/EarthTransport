#Requires -Version 7
# Compile the existing private rail demand probe and the saved-deck inspector.
param([string]$Patch,[string]$Game,[string]$Mods,[string]$Work,[switch]$Compare)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot\..\..").Path
$check=[IO.Directory]::CreateDirectory("$Work\LVCheck").FullName
$csc=dotnet --list-sdks|ForEach-Object {
    if($_ -match '^([0-9.]+) \[(.*)\]$'){Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll"}
}|Select-Object -Last 1
$runtime=dotnet --list-runtimes|ForEach-Object {
    if($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}
}|Select-Object -Last 1
$refs=@(Get-ChildItem $runtime -Filter 'System*.dll' |Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"})
$refs+='VintagestoryAPI.dll','VintagestoryLib.dll','Lib\Newtonsoft.Json.dll','Lib\protobuf-net.dll','Lib\0Harmony.dll'|ForEach-Object {"/r:$Game\$_"}
function Get-DiagnosticDll($file,$name,$dir) {
    $zip=[IO.Compression.ZipFile]::OpenRead($file)
    try{[IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry($name),"$dir\$name",$true)}
    finally{$zip.Dispose()}
}
$archives=@{
    'earth-2.2.1.zip'='EarthMap.dll'
    'rnrworldgen_0.42.0.zip'='rnrworldgen.dll'
    'rustandrailroads_3.2.0.zip'='rustandrailroads2.dll'
    'vpairfields_0.2.12.zip'='vpairfields.dll'
}
foreach($pair in $archives.GetEnumerator()){
    Get-DiagnosticDll "$Mods\$($pair.Key)" $pair.Value $Work
    $refs+="/r:$Work\$($pair.Value)"
}
$preview=[IO.Directory]::CreateDirectory("$Work\candidate").FullName
Get-DiagnosticDll $Patch 'EarthTransport.dll' $preview
$refs+="/r:$preview\EarthTransport.dll"
Copy-Item "$project\latvia\tests\modinfo.json" $check -Force
dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$check\LVCheck.dll" $refs "$project\west\tests\DemandProbe.cs" "$PSScriptRoot\SavedDeck.cs"
if($LASTEXITCODE){throw 'Control probe compilation failed'}
if(!$Compare){return}
$baseline=[IO.Directory]::CreateDirectory("$Work\baseline").FullName
$source="$project\worldpilot\dist\earthtransport_0.11.20-stops.zip"
Get-DiagnosticDll $source 'EarthTransport.dll' $baseline
dotnet $csc /nologo /nowarn:1701 /nostdlib /target:exe /optimize+ /deterministic "/out:$Work\Regression.dll" $refs "$project\worldpilot\Regression.cs"
if($LASTEXITCODE){throw 'Layout test compilation failed'}
Copy-Item "$Game\Vintagestory.runtimeconfig.json" "$Work\Regression.runtimeconfig.json" -Force
$layouts=foreach($folder in $baseline,$preview){
    $report=dotnet "$Work\Regression.dll" "$folder" "$Work" "$Game" "$Game\Lib"
    if($LASTEXITCODE -or !$report){throw 'Layout test failed'}
    $report+'|'+(Get-FileHash "$Work\international.json").Hash
}
if($layouts[0] -ne $layouts[1]){throw 'Transport layouts changed'}
@{baseline=(Get-FileHash $source).Hash;candidate=(Get-FileHash $Patch).Hash;seed=715191;scale=10;
  europe=($layouts[0].Split('|')[0]|ConvertFrom-Json);international=$layouts[0].Split('|')[1]} |
    ConvertTo-Json -Depth 5|Tee-Object "$Work\layout.json"
