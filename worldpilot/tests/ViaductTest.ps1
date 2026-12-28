# Uses local runtime dependencies only. No server or game is started.
#Requires -Version 7
$ErrorActionPreference="Stop"
$pilot=(Resolve-Path "$PSScriptRoot\..").Path
$runtime="$pilot\.work\runtime"
$game="$env:APPDATA\Vintagestory"
$csc=dotnet --list-sdks |ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll" }
} |Select-Object -Last 1
$framework=dotnet --list-runtimes|ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App (10.0.[0-9]+) \[(.*)\]$'){Join-Path $Matches[2] $Matches[1]}
}|Select-Object -Last 1
$refs=Get-ChildItem $framework -Filter 'System*.dll' |Where-Object Name -NotMatch '\.Native'|ForEach-Object {"/r:$($_.FullName)"}
$scratch=[IO.Directory]::CreateTempSubdirectory("et-test-viaduct-")
$dll=Join-Path $scratch.FullName 'ViaductTest.dll'
try{
    dotnet $csc /nologo /nowarn:1701 /optimize+ /nostdlib /target:exe /define:WORLDPILOT "/out:$dll" $refs "/r:$runtime\rnrworldgen.dll" "/r:$game\VintagestoryAPI.dll" "/r:$game\Lib\0Harmony.dll" "$PSScriptRoot\ViaductTest.cs" "$pilot\Viaduct.cs" "$pilot\..\adaptive\Crossing.cs"
    if($LASTEXITCODE){throw 'Viaduct test compilation failed'}
    dotnet exec --runtimeconfig "$game\Vintagestory.runtimeconfig.json" $dll $runtime $game "$game\Lib"
    if($LASTEXITCODE){throw 'Viaduct test failed'}
}finally{
    if(Test-Path -LiteralPath $dll){Remove-Item -LiteralPath $dll}
    $scratch.Delete()
}
