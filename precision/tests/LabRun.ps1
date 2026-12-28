param([ValidateSet('Pilot','Generate','Verify','Restore','Smoke','Motion')][string]$Mode='Verify',
      [string]$Python="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe")
$ErrorActionPreference='Stop'
$env:PYTHONUTF8=1
$project=Split-Path $PSScriptRoot
$latvia="$project\..\latvia"
$lab="$project\..\..\VS-Lab\Lab.ps1"
$labroot="$env:LOCALAPPDATA\VintageStoryLab"
$profile=if($Mode -eq 'Smoke'){'PrecisionFreshC'}elseif($Mode -eq 'Motion'){'PrecisionMotionC'}else{'BalticPrecision'}
$root="$labroot\$profile"
$meta="$root\session.json"
if(!(Test-Path $meta)){
    $source=if($Mode -eq 'Motion'){'PrecisionFreshC'}else{'RegionalProof'}
    if($Mode -notin 'Generate','Pilot','Smoke','Motion'){throw 'First initialize the unplayed experiment'}
    $old=Get-Content "$labroot\$source\session.json" -Raw|ConvertFrom-Json
    if($old.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $old.pid -ErrorAction SilentlyContinue)){throw 'Source not stopped'}
    $from=Join-Path "$labroot\$source" $old.world
    if(Test-Path "$from\Saves\default.vcdbs-wal"){throw 'Source has pending writes'}
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$root\$slug"
    New-Item -ItemType Directory -Force -Path "$dir\Saves","$dir\ModData","$dir\FullCheck"|Out-Null
    if($Mode -ne 'Smoke'){Copy-Item -LiteralPath "$from\Saves\default.vcdbs" -Destination "$dir\Saves"}
    Copy-Item -LiteralPath "$from\ModData\earth" -Destination "$dir\ModData\earth" -Recurse
    Copy-Item -LiteralPath "$from\serverconfig.json" -Destination $dir
    New-Item "$dir\FullCheck\unplayed-lab-copy" -ItemType File|Out-Null
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content $meta
}
$s=Get-Content $meta -Raw|ConvertFrom-Json
if($s.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $s.pid -ErrorAction SilentlyContinue)){throw 'Check lab status'}
$dir=Join-Path $root $s.world
$f="$dir\FullCheck"
if(!(Test-Path "$f\unplayed-lab-copy") -or (Test-Path "$dir\Saves\default.vcdbs-wal")){throw 'Check lab copy'}
if($Mode -eq 'Verify'){
    $plan=Get-Content "$f\catalog.json" -Raw|ConvertFrom-Json
    $progress=Get-Content "$f\progress.json" -Raw|ConvertFrom-Json
    $records=@{}
    foreach($a in $progress.airports){$records[$a.Key]=$a}
    $sites=for($i=0;$i -lt $plan.airports.Count;$i++){
        $a=$plan.airports[$i]
        $rec=$records[$a.cell -join ',']
        if($rec.state -eq 'Placed'){
            @{i=$i;state='Placed';AxisX=$a.axis;length=$rec.Length;x=$rec.X;y=$rec.Y;z=$rec.Z}
        }
    }
    @{sites=@($sites);placed=@($sites).Count}|ConvertTo-Json -Depth 5|Set-Content "$f\fields.json"
}
$archive="$f\prior-$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -ItemType Directory -Path $archive|Out-Null
foreach($name in 'progress.json','verify','inspect','restore','only.txt','rejoin','routes.json','blocks.json','motion.json','add-border','lookup.json'){
    if(Test-Path "$f\$name"){Move-Item -LiteralPath "$f\$name" -Destination $archive}
}
if(Test-Path "$f\graph.json"){Copy-Item -LiteralPath "$f\graph.json","$f\catalog.json","$f\index.json" -Destination $archive}
$flavor='FullCheck'
$result='progress'
if($Mode -in 'Pilot','Smoke'){
    & $Python "$PSScriptRoot\scope.py" $f $Mode
    if($LASTEXITCODE){throw 'Missing test targets'}
}
if($Mode -in 'Verify','Restore'){
    New-Item "$f\inspect" -ItemType File|Out-Null
    New-Item "$f\$($Mode.ToLowerInvariant())" -ItemType File|Out-Null
}
if($Mode -in 'Generate','Pilot'){New-Item "$f\rejoin","$f\add-border" -ItemType File|Out-Null}
$zip="$project\dist\earthtransport_0.6.0.zip"
$catalog="$project\data\network.json"
if($Mode -eq 'Motion'){
    New-Item "$f\turmantas" -ItemType File -Force|Out-Null
    $flavor='Motion'
    $result='motion'
    & "$latvia\Build.ps1" -Precision -ProbeName Motion
}else{& "$latvia\Build.ps1" -Precision -Full}
Copy-Item -LiteralPath $catalog -Destination "$f\catalog.json" -Force
$cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
$cfg.ModPaths=@('Mods',"$dir\Mods")
$cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
$cfg|ConvertTo-Json -Depth 40|Set-Content "$dir\serverconfig.json"
$mods=@((Get-Content "$project\..\versions.json" -Raw | ConvertFrom-Json)|ForEach-Object {
    $path="$project\..\.work\mods\$($_.File)"
    if((Get-FileHash $path).Hash -ne $_.Hash){throw "Dependency mismatch $path"}
    $path
}) + $zip,"$latvia\.work\$flavor"
& $lab start -Headless -Style preset-surviveandbuild -Profile $profile -Mod $mods -NoWait
try{
    $session=Get-Content $meta -Raw|ConvertFrom-Json
    $limit=[datetime]::UtcNow.AddHours(6)
    while([datetime]::UtcNow -lt $limit){
        Start-Sleep -Seconds 6
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw "Server exited"}
        if(!(Test-Path "$f\$result.json")){continue}
        $p=Get-Content "$f\$result.json" -Raw|ConvertFrom-Json
        if($p.error){throw $p.error}
        if(!$p.final){continue}
        if($Mode -eq 'Verify' -and !(Test-Path "$f\routes.json")){continue}
        Start-Sleep -Seconds 5
        if($Mode -in 'Pilot','Generate','Verify','Restore'){
            & $Python "$latvia\tests\analyze.py" $f
            if($LASTEXITCODE){throw 'Audit failed'}
        }
        "Completed $Mode, placed $($p.placed)"
        return
    }
    throw 'Time limit for lab pass'
}finally{
    & $lab stop -Profile $profile
}



