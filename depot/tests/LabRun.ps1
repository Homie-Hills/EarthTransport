param([ValidateSet('Survey','Install','Drive','Verify','Audit')][string]$Mode='Audit')
$ErrorActionPreference='Stop'
$env:PYTHONUTF8=1
$project=Split-Path $PSScriptRoot
$latvia="$project\..\latvia"
$lab="$project\..\..\VS-Lab\Lab.ps1"
$labroot="$env:LOCALAPPDATA\VintageStoryLab"
$profile='BalticDepotB'
$root="$labroot\$profile"
$meta="$root\session.json"
$source="$labroot\BalticPrecision"
$old=Get-Content "$source\session.json" -Raw|ConvertFrom-Json
if($old.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $old.pid -ErrorAction SilentlyContinue)){throw 'Source not stopped'}
$from=Join-Path $source $old.world
if(!(Test-Path $meta)){
    if(Test-Path "$from\Saves\default.vcdbs-wal"){throw 'Source has pending writes'}
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$root\$slug"
    New-Item -ItemType Directory -Force -Path "$dir\Saves","$dir\ModData","$dir\FullCheck"|Out-Null
    Copy-Item -LiteralPath "$from\Saves\default.vcdbs" -Destination "$dir\Saves"
    Copy-Item -LiteralPath "$from\ModData\earth" -Destination "$dir\ModData\earth" -Recurse
    Copy-Item -LiteralPath "$from\serverconfig.json" -Destination $dir
    Copy-Item -LiteralPath "$from\FullCheck\graph.json","$from\FullCheck\fields.json","$from\FullCheck\catalog.json" -Destination "$dir\FullCheck"
    New-Item "$dir\FullCheck\unplayed-lab-copy" -ItemType File|Out-Null
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content $meta
}
$s=Get-Content $meta -Raw|ConvertFrom-Json
if($s.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $s.pid -ErrorAction SilentlyContinue)){throw 'Check lab status'}
$dir=Join-Path $root $s.world
$f="$dir\FullCheck"
if(!(Test-Path "$f\unplayed-lab-copy") -or (Test-Path "$dir\Saves\default.vcdbs-wal")){throw 'Check lab copy'}
$archive="$f\prior-$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -ItemType Directory -Path $archive|Out-Null
foreach($name in 'progress.json','verify','inspect','routes.json','blocks.json','depot.json','action.txt','live.json','runways.json'){
    if(Test-Path "$f\$name"){Move-Item -LiteralPath "$f\$name" -Destination $archive}
}
if($Mode -eq 'Verify'){
    if(!(Test-Path "$f\audit-positions.json")){throw 'Run the physical depot audit first'}
    Copy-Item -LiteralPath "$f\graph.json" -Destination $archive
    Copy-Item -LiteralPath "$f\audit-positions.json" -Destination "$f\graph.json" -Force
    New-Item -ItemType Directory -Force -Path "$f\audit"|Out-Null
    Copy-Item -LiteralPath "$from\FullCheck\audit\legs.json" -Destination "$f\audit\legs.json" -Force
    $flavor='FullCheck'
    $result='progress'
    New-Item "$f\inspect","$f\verify" -ItemType File|Out-Null
    & "$latvia\Build.ps1" -Depot -Full
}else{
    $flavor='DepotCheck'
    $result='depot'
    [IO.File]::WriteAllText("$f\action.txt",$Mode)
    & "$latvia\Build.ps1" -Depot -ProbeName DepotCheck
}
$cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
$cfg.ModPaths=@('Mods',"$dir\Mods")
$cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
$cfg|ConvertTo-Json -Depth 40|Set-Content "$dir\serverconfig.json"
$mods=@((Get-Content "$project\..\versions.json" -Raw | ConvertFrom-Json)|ForEach-Object {
    $path="$project\..\.work\mods\$($_.File)"
    if((Get-FileHash $path).Hash -ne $_.Hash){throw "Dependency mismatch"}
    $path
}) + "$project\dist\earthtransport_0.7.0.zip","$latvia\.work\$flavor"
& $lab start -Headless -Style preset-surviveandbuild -Profile $profile -Mod $mods -NoWait|Out-Null
try{
    $session=Get-Content $meta -Raw|ConvertFrom-Json
    $limit=[datetime]::UtcNow.AddMinutes(18)
    while([datetime]::UtcNow -lt $limit){
        Start-Sleep -Seconds 3
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Server exited'}
        if(!(Test-Path "$f\$result.json")){continue}
        $p=Get-Content "$f\$result.json" -Raw|ConvertFrom-Json
        if($p.error){throw $p.error}
        if(!$p.final){continue}
        if($Mode -eq 'Verify' -and !(Test-Path "$f\routes.json")){continue}
        Start-Sleep -Seconds 4
        if($Mode -eq 'Verify'){
            & "$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe" "$latvia\tests\analyze.py" $f
            if($LASTEXITCODE){throw 'Audit failed'}
        }else{Copy-Item "$f\$result.json" "$project\results\$Mode.json" -Force}
        "Completed $Mode"
        return
    }
    throw 'Timeout'
}finally{
    & $lab stop -Profile $profile
}
