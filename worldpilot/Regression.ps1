param([switch]$Automatic,[switch]$Highlands,[switch]$Clearance,[switch]$RetrySurvey,[switch]$Rejoin,[switch]$Survey,[switch]$Fit,[switch]$Critical,[switch]$Relief,[switch]$Capture,[switch]$Refinement,[switch]$Yards,[switch]$Spacing,[switch]$Origin,[switch]$ClearPath,[switch]$Approach,[switch]$Fallback,[switch]$MappedStops)
if($MappedStops){$Fallback=$true}
if($Fallback){$Approach=$true}
if($Approach){$ClearPath=$true}
if($ClearPath){$Origin=$true}
if($Origin){$Spacing=$true}
if($Spacing){$Yards=$true}
if($Yards){$Refinement=$true}
if($Capture -or $Refinement){$Relief=$true}
if($Relief){$Critical=$true}
if($Critical){$Fit=$true}
if($Survey -or $Fit){$Rejoin=$true}
if($Rejoin){$RetrySurvey=$true}
if($RetrySurvey){$Clearance=$true}
if($Clearance){$Highlands=$true}
if($Highlands){$Automatic=$true}
$variant=if($Automatic){'auto'}else{'terrain'}
$version=if($Automatic){'0.11.2-auto'}else{'0.11.1-terrain'}
$report=if($Automatic){'europe-auto'}else{'europe-regression'}
if($Highlands){$report='europe-highlands';$version='0.11.3-highlands'}
if($Clearance){$report='europe-clearance';$version='0.11.4-clearance'}
if($RetrySurvey){$report='europe-survey';$version='0.11.5-survey'}
if($Rejoin){$report='europe-columns';$version='0.11.7-columns'}
if($Survey){$report='europe-sampling';$version='0.11.8-sampling'}
if($Fit){$report='europe-fit';$version='0.11.9-fit'}
if($Critical){$report='europe-crossings';$version='0.11.10-crossings'}
if($Relief){$report='europe-relief';$version='0.11.11-relief'}
if($Capture){$report='europe-capture';$version='0.11.12-capture'}
if($Refinement){$report='europe-pass';$version='0.11.13-pass'}
if($Yards){$report='europe-yards';$version='0.11.14-yards'}
if($Spacing){$report='europe-spacing';$version='0.11.15-spacing'}
if($Origin){$report='europe-origin';$version='0.11.16-origin'}
if($ClearPath){$report='europe-clearpath';$version='0.11.17-clearpath'}
if($Approach){$report='europe-approach';$version='0.11.18-approach'}
if($Fallback){$report='europe-fallback';$version='0.11.19-fallback'}
if($MappedStops){$report='europe-stops';$version='0.11.20-stops'}
$ErrorActionPreference="Stop"
$target=(Resolve-Path "$PSScriptRoot/.work/$variant/runtime").Path
$game="$env:APPDATA\Vintagestory"
$csc=dotnet --list-sdks |ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll" }
} |Select-Object -Last 1
$runtime=dotnet --list-runtimes|ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}
}|Select-Object -Last 1
$refs=Get-ChildItem $runtime -Filter 'System*.dll' |Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"}
$refs+='EarthMap','rnrworldgen','vpairfields','central-stage\EarthTransport'|ForEach-Object{"/r:$target\$_.dll"}
dotnet $csc /nologo /nowarn:1701 /optimize+ /nostdlib /target:exe "/out:$target\Regression.dll" $refs "$PSScriptRoot\Regression.cs"
if($LASTEXITCODE){throw 'Compilation failed'}
Copy-Item "$game\Vintagestory.runtimeconfig.json" "$target\Regression.runtimeconfig.json" -Force
$baseline="$env:APPDATA/VintagestoryData/Mods/earthtransport_0.11.0.zip"
$candidate="$PSScriptRoot/.work/$variant/dist/earthtransport_$version.zip"
$expected=(Get-Content "$PSScriptRoot/../adaptive/results/layouts.json" -Raw|ConvertFrom-Json).zipSHA256
if((Get-FileHash $baseline).Hash -ne $expected){throw 'Check installed release'}
function Read-PlanFingerprint($file, $name){
    $dir=[IO.Directory]::CreateDirectory("$target/$name").FullName
    $zip=[IO.Compression.ZipFile]::OpenRead($file)
    try{[IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry("EarthTransport.dll"),"$dir/EarthTransport.dll",$true)}
    finally{$zip.Dispose()}
    $output=dotnet "$target/Regression.dll" "$dir" "$target" "$game" "$game/Lib"
    if($LASTEXITCODE){throw "Failed plan audit $name"}
    return $output
}
$before=Read-PlanFingerprint $baseline 'installed'
$after=Read-PlanFingerprint $candidate 'preview'
if(!$before -or $before -ne $after){throw "Check fingerprints $before / $after"}
if($Automatic){
    Copy-Item "$target/international.json" "$PSScriptRoot/results/international-$version.json" -Force
}
@{installed=$expected;candidate=(Get-FileHash $candidate).Hash;seed=715191;scale=10;match=($before|ConvertFrom-Json)}|ConvertTo-Json -Depth 4|Set-Content "$PSScriptRoot/results/$report.json"
$before
