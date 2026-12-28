# Create an isolated, local-only game profile from a stopped validated lab.
param([switch]$Europe,[switch]$SeparateAtlas)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8=1
$root=Split-Path (Split-Path $PSScriptRoot)
$py="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe"
$lab="$env:LOCALAPPDATA\EarthTransport\BatchLab\VintageStoryLab"
$game="D:\VintageModding\EarthTransport"
function Read-StoppedWorld([string]$Folder){
    $s=Get-Content "$Folder\session.json" -Raw|ConvertFrom-Json
    if($s.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $s.pid -ErrorAction SilentlyContinue)){throw 'Check profile'}
    $dir=Join-Path $Folder $s.world
    if((Test-Path "$dir\Saves\default.vcdbs-wal") -or !(Test-Path "$dir\FullCheck\unplayed-lab-copy")){throw 'Check save'}
    return $dir
}
if($Europe){
    $project="$root\europe"
    $old=Read-StoppedWorld "$lab\BalticComplete"
    $new=Read-StoppedWorld "$lab\EuropePilot"
    $version="0.8.0"
    $name="Europe"
}else{
    $project="$root\complete"
    $old=Read-StoppedWorld "$env:LOCALAPPDATA\VintageStoryLab\BalticPrecision"
    $new=Read-StoppedWorld "$lab\BalticComplete"
    $version="0.7.1"
    $name="Baltics"
}
$dest="$game\$name-$version"
if(Test-Path $dest){throw 'Profile already exists'}
& $py -B "$PSScriptRoot\review.py" "$old\FullCheck" "$new\FullCheck"
if($LASTEXITCODE){throw 'Review failed'}
if(!$SeparateAtlas){
    & $py -B "$root\depot\map.py" "$new\FullCheck" $project
    if($LASTEXITCODE){throw 'Atlas export failed'}
    & "$PSScriptRoot\atlas.ps1" -Europe:$Europe
}
& "$PSScriptRoot\CheckLaunch.ps1" -Europe:$Europe
if(Test-Path "$new\Saves\default.vcdbs-wal"){throw 'Save is still open'}
$partial=Join-Path $game "$name-$version.vcdbs.partial"
$sha=& $py -B "$PSScriptRoot\stage_save.py" "$new\Saves\default.vcdbs" $partial
if($LASTEXITCODE -or $sha -notmatch '^[A-F0-9]{64}$'){throw 'Save check failed'}
if(Test-Path $dest){throw 'Profile already exists'}
New-Item -ItemType Directory -Path "$dest\Mods","$dest\Saves","$dest\ModData" -Force|Out-Null
foreach($m in (Get-Content "$root\versions.json" -Raw|ConvertFrom-Json)){
    $path="$root\.work\mods\$($m.File)"
    if((Get-FileHash -LiteralPath $path).Hash -ne $m.Hash){throw 'Dependency mismatch'}
    Copy-Item -LiteralPath $path -Destination "$dest\Mods"
}
Copy-Item -LiteralPath "$project\dist\earthtransport_$version.zip" -Destination "$dest\Mods"
Copy-Item -LiteralPath "$new\ModData\earth" -Destination "$dest\ModData\earth" -Recurse
if((Resolve-Path -LiteralPath $partial).Path -ne "$game\$name-$version.vcdbs.partial" -or
   (Resolve-Path -LiteralPath "$dest\Saves").Path -ne "$game\$name-$version\Saves"){throw 'Unexpected save path'}
Move-Item -LiteralPath $partial -Destination "$dest\Saves\$name.vcdbs"
$sha|Set-Content "$project\results\save.sha256"
"Save copy matched SHA256 $sha"
