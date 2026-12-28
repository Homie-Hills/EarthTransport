#Requires -Version 7
# Publish only a stopped and post-restart checked, small border demonstration.
param([Parameter(Mandatory)][ValidatePattern('^Central(Cross[A-Z]|Final)$')][string]$Profile)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8=1
$root=Split-Path $PSScriptRoot
$game='D:\VintageModding\EarthTransport'
$folder="$game\CentralLab\VintageStoryLab\$Profile"
if($Profile -eq 'CentralFinal'){$folder="$env:LOCALAPPDATA\EarthTransport\BatchLab\VintageStoryLab\CentralFinal"}
$session=Get-Content "$folder\session.json" -Raw|ConvertFrom-Json
if($session.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Check lab session'}
$dir=Join-Path $folder $session.world
$f="$dir\FullCheck"
if(!(Test-Path "$f\unplayed-lab-copy") -or (Get-FileHash "$f\catalog.json").Hash -ne (Get-FileHash "$PSScriptRoot\data\network.json").Hash){throw 'Wrong lab catalogue'}
$name=if($Profile -eq 'CentralFinal'){'Central-Borders-0.9.0'}else{'Central-0.9.0'}
$dest="$game\$name"
if(Test-Path $dest){throw 'Existing profile must be preserved'}
$py="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe"
& $py -B "$PSScriptRoot\analyze.py" $f
if($LASTEXITCODE){throw 'Server check failed'}
$report=Get-Content "$f\audit\central.json" -Raw|ConvertFrom-Json
$groups=(Get-Content "$PSScriptRoot\data\groups.json" -Raw|ConvertFrom-Json).groups
if(!$report.restart -or (Compare-Object $groups.Borders $report.links.id) -or
    $report.directionalPasses -ne 2*$groups.Borders.Count -or $report.runways.sites -lt 4){throw 'Incomplete border checks'}
$ids=Get-Content "$f\only.txt"
foreach($id in $groups.Pilot){if($id -like 'A*' -and $id -notin $ids){throw "Unchecked $id"}}
$files=@(foreach($pin in (Get-Content "$root\versions.json" -Raw|ConvertFrom-Json)){
    $path="$dir\Mods\$($pin.File)"
    if((Get-FileHash -LiteralPath $path).Hash -ne $pin.Hash){throw "Dependency mismatch $path"}
    $path
})
$zip="earthtransport_0.9.0.zip"
function Get-ContentHashes([string]$Path){
    $archive=[IO.Compression.ZipFile]::OpenRead($Path)
    try{
        foreach($entry in $archive.Entries|Sort-Object FullName){
            $stream=$entry.Open()
            try{$entry.FullName+' '+(Get-FileHash -InputStream $stream).Hash}finally{$stream.Dispose()}
        }
    }finally{$archive.Dispose()}
}
if(Compare-Object (Get-ContentHashes "$dir\Mods\$zip") (Get-ContentHashes "$PSScriptRoot\dist\$zip")){throw 'Different play patch'}
$part="$game\$name.vcdbs.partial"
$sha=& $py -B "$root\complete\tests\stage_save.py" "$dir\Saves\default.vcdbs" $part
if($LASTEXITCODE -or $sha -notmatch '^[A-F0-9]{64}$'){throw 'Save check failed'}
New-Item -ItemType Directory -Path $dest -ErrorAction Stop|Out-Null
New-Item -ItemType Directory -Path "$dest\Mods","$dest\Saves","$dest\ModData"|Out-Null
Copy-Item -LiteralPath ($files+"$PSScriptRoot\dist\$zip") -Destination "$dest\Mods"
Copy-Item -LiteralPath "$dir\ModData\earth" -Destination "$dest\ModData\earth" -Recurse
if((Resolve-Path -LiteralPath $part).Path -ne "$game\$name.vcdbs.partial" -or
   (Resolve-Path -LiteralPath "$dest\Saves").Path -ne "$game\$name\Saves"){throw 'Unexpected save path'}
Move-Item -LiteralPath $part -Destination "$dest\Saves\Central.vcdbs"
$sha|Set-Content "$PSScriptRoot\results\save.sha256"
Copy-Item -LiteralPath "$f\audit\central.json" -Destination "$PSScriptRoot\results\borders.json"
"Local demo staged at $dest, SHA256 $sha"
