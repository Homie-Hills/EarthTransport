#Requires -Version 7
param([switch]$MappedStops,[switch]$Fallback,[switch]$LimitsOnly,[switch]$Approach,[switch]$ClearPath,[switch]$Origin,[switch]$Spacing,[switch]$Yards,[switch]$Refinement,[switch]$Retry,[switch]$Relief,[switch]$Critical,[int]$Threads=2)
$ErrorActionPreference='Stop'
$pilot=(Resolve-Path "$PSScriptRoot/..").Path
$runtime="$pilot/.work/auto/runtime"
$game="$env:APPDATA/Vintagestory"
$version=if($MappedStops){'0.11.20-stops'}elseif($Fallback){'0.11.19-fallback'}elseif($Approach){'0.11.18-approach'}elseif($ClearPath){'0.11.17-clearpath'}elseif($Origin){'0.11.16-origin'}elseif($Spacing){'0.11.15-spacing'}elseif($Yards){'0.11.14-yards'}elseif($Refinement){'0.11.13-pass'}elseif($Relief){'0.11.11-relief'}elseif($Critical){'0.11.10-crossings'}else{'0.11.9-fit'}
$dir=[IO.Directory]::CreateDirectory("$pilot/.work/replay-$version").FullName
$zip=[IO.Compression.ZipFile]::OpenRead("$pilot/.work/auto/dist/earthtransport_$version.zip")
try{[IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry("EarthTransport.dll"),"$dir/EarthTransport.dll",$true)}
finally{$zip.Dispose()}
$csc=dotnet --list-sdks|ForEach-Object {if($_ -match '^([0-9.]+) \[(.*)\]$'){Join-Path $Matches[2] "$($Matches[1])/Roslyn/bincore/csc.dll"}}|Select-Object -Last 1
$framework=dotnet --list-runtimes|ForEach-Object {if($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}}|Select-Object -Last 1
$refs=Get-ChildItem $framework -Filter 'System*.dll'|Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"}
$dll="$dir/CutReplay.dll"
dotnet $csc /nologo /nowarn:1701,0649 /optimize+ /nostdlib /target:exe "/out:$dll" $refs "/r:$runtime/rnrworldgen.dll" "/r:$runtime/EarthMap.dll" "/r:$dir/EarthTransport.dll" "/r:$game/Lib/0Harmony.dll" "/r:$game/Lib/Newtonsoft.Json.dll" "$PSScriptRoot/CutReplay.cs"
if($LASTEXITCODE){throw 'Cut replay compilation failed'}
$name=if($Retry){"retry"}else{"heights"}
$out=if($Retry){"retry"}else{"plans"}
$saved=$env:ET_COMPARE_LIMITS
try{
$env:ET_COMPARE_LIMITS=if($LimitsOnly){'1'}else{'0'}
dotnet exec --runtimeconfig "$game/Vintagestory.runtimeconfig.json" $dll $dir $runtime $game "$game/Lib" "$pilot/.work/$name.ndjson" "$PSScriptRoot/params.json" "$dir/$out.ndjson" $Threads
if($LASTEXITCODE){throw "Replay failed"}
 }finally{$env:ET_COMPARE_LIMITS=$saved}
if(!$LimitsOnly -and !$Retry -and ([IO.File]::ReadLines("$dir/plans.ndjson")|Measure-Object).Count -ne 649){throw "Incomplete sweep"}
