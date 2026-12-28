param([switch]$Resume,[ValidatePattern('^LatviaFull[a-zA-Z0-9]*$')][string]$Profile='LatviaFull',[string[]]$Only,[switch]$Trial)
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$lab="$project\..\..\VS-Lab\Lab.ps1"
$root="$env:LOCALAPPDATA\VintageStoryLab\$profile"
$meta="$root\session.json"
if(Test-Path $meta){
    $prev=Get-Content $meta -Raw|ConvertFrom-Json
    if(Get-Process -Id $prev.pid -ErrorAction SilentlyContinue){throw "LatviaFull still running"}
    if(!$Resume){throw 'Use -Resume to keep the test save'}
} elseif($Resume){throw 'No existing session'}
if($Trial -and $profile -eq 'LatviaFull'){throw 'Use a separate profile for layout experiments'}
& "$project\Build.ps1" -Full -Trial:$Trial -Baseline:(!$Trial)
if(!$Resume){
    $source="$env:LOCALAPPDATA\VintageStoryLab\EarthTransportLV4"
    $old=Get-Content "$source\session.json" -Raw|ConvertFrom-Json
    if(Get-Process -Id $old.pid -ErrorAction SilentlyContinue){throw 'Source server active'}
    $source=Join-Path $source $old.world
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$root\$slug"
    New-Item -ItemType Directory -Force -Path "$dir\Saves","$dir\ModData"|Out-Null
    if(Test-Path "$source\Saves\default.vcdbs-wal"){throw 'Uncheckpointed source'}
    if(!$Trial){Copy-Item -LiteralPath "$source\Saves\default.vcdbs" -Destination "$dir\Saves"}
    else {
        New-Item "$dir\trial" -ItemType File|Out-Null
        New-Item "$dir\FullCheck" -ItemType Directory|Out-Null
        Copy-Item -LiteralPath "$project\.work\adjusted.json" -Destination "$dir\FullCheck\catalog.json"
    }
    Copy-Item -LiteralPath "$source\ModData\earth" -Destination "$dir\ModData\earth" -Recurse
    Copy-Item -LiteralPath "$source\serverconfig.json" -Destination $dir
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content $meta
}
$session=Get-Content $meta -Raw|ConvertFrom-Json
$dir=Join-Path $root $session.world
if($Trial -ne (Test-Path "$dir\trial")){throw 'Profile layout mismatch'}
if($Trial -and ((Get-FileHash "$dir\FullCheck\catalog.json").Hash -ne (Get-FileHash "$project\.work\adjusted.json").Hash)){throw 'Saved layout differs from the build'}
if($Only){
    New-Item -ItemType Directory -Force -Path "$dir\FullCheck"|Out-Null
    $Only | Set-Content "$dir\FullCheck\only.txt"
}
$cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
$cfg.ModPaths=@("Mods","$dir\Mods")
$cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
$cfg|ConvertTo-Json -Depth 40|Set-Content "$dir\serverconfig.json"
$version=(Get-Content "$project\src\modinfo.json" -Raw|ConvertFrom-Json).version
$dist=if($Trial){"$project\.work\trial"}else{"$project\.work\baseline"}
$mods=@((Get-Content "$project\..\versions.json" -Raw | ConvertFrom-Json)|ForEach-Object {
    $path="$project\..\.work\mods\$($_.File)"
    if((Get-FileHash $path).Hash -ne $_.Hash){throw "Dependency mismatch $path"}
    $path
}) + "$dist\earthtransport_$version.zip","$project\.work\FullCheck"
& $lab start -Headless -Style preset-surviveandbuild -Profile $profile -Mod $mods -NoWait

