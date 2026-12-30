#Requires -Version 7
param([string]$LabDirectory="$PSScriptRoot/../../.work/harborcam")
$ErrorActionPreference='Stop'
$work=[IO.Path]::GetFullPath("$PSScriptRoot/../../.work") + [IO.Path]::DirectorySeparatorChar
$lab=(Resolve-Path -LiteralPath $LabDirectory).Path
if(!$lab.StartsWith($work,[StringComparison]::OrdinalIgnoreCase) -or
   !(Test-Path -LiteralPath "$lab/Lab.ps1") -or
   (Get-Item -LiteralPath "$lab/bridge").LinkType){
    throw 'Supply an isolated VS Lab copy inside harbors/.work.'
}
$file="$lab/bridge/Client.cs"
$src=Get-Content -LiteralPath $file -Raw
$entry='case "charter": return UseCharter();'
if(!$src.Contains($entry)){
    if([regex]::Matches($src,'case "slot":').Count -ne 1){throw 'Unrecognized bridge source'}
    $src=$src.Replace('case "slot":',"$entry`n            case `"slot`":")
    Set-Content -LiteralPath $file -Value $src -NoNewline -Encoding utf8
}
Copy-Item -LiteralPath "$PSScriptRoot/Charter.cs.in" -Destination "$lab/bridge/Charter.cs" -Force
