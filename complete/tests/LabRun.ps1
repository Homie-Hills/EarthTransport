param([ValidateSet('Generate','Verify','Restore','Audit','Fields','Retire','Install','Drive')][string]$Mode='Audit',[switch]$Europe,[switch]$Trial)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8=1
$project=Split-Path $PSScriptRoot
$latvia="$project\..\latvia"
$lab="$project\..\..\VS-Lab\Lab.ps1"
$userlocal=$env:LOCALAPPDATA
$labroot=if($Trial){"D:\VintageModding\EarthTransport\VintageStoryLab"}else{"$userlocal\EarthTransport\BatchLab\VintageStoryLab"}
$profile=if($Trial){'BalticAlignment'}else{'BalticComplete'}
$root="$labroot\$profile"
$meta="$root\session.json"
$source="$userlocal\VintageStoryLab\BalticDepotB"
$patch="$project\..\depot\dist\earthtransport_0.7.0.zip"
$build=@{Depot=$true}
if($Mode -ne 'Retire' -and ($Mode -ne 'Generate' -or (Test-Path "$root\retired"))){
    $patch="$project\dist\earthtransport_0.7.1.zip"
    $build=@{Mapped=$true}
}
if($Trial){
    $project="$project\tests\trial"
    New-Item -ItemType Directory -Force -Path "$project\results"|Out-Null
}
if($Europe){
    $source=$root
    $profile='EuropePilot'
    $root="$labroot\$profile"
    $meta="$root\session.json"
    $project="$project\..\europe"
    $patch="$project\dist\earthtransport_0.8.0.zip"
    $build=@{Europe=$true}
}
$old=Get-Content "$source\session.json" -Raw|ConvertFrom-Json
if($old.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $old.pid -ErrorAction SilentlyContinue)){throw 'Source not stopped'}
$from=Join-Path $source $old.world
$fromSave="$from\Saves\default.vcdbs"
if(Test-Path "$from\FullCheck\ssd-lab"){
    $fromSave="$userlocal\EarthTransport\BalticBatch\$($old.world)\default.vcdbs"
}
if(!(Test-Path $meta)){
    if(Test-Path "$fromSave-wal"){throw 'Source has pending writes'}
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$root\$slug"
    New-Item -ItemType Directory -Force -Path "$dir\Saves","$dir\ModData","$dir\FullCheck"|Out-Null
    New-Item "$dir\FullCheck\large-batch" -ItemType File|Out-Null
    Copy-Item -LiteralPath $fromSave -Destination "$dir\Saves"
    Copy-Item -LiteralPath "$from\ModData\earth" -Destination "$dir\ModData\earth" -Recurse
    Copy-Item -LiteralPath "$from\serverconfig.json" -Destination $dir
    Copy-Item -LiteralPath "$from\FullCheck\graph.json","$from\FullCheck\fields.json" -Destination "$dir\FullCheck"
    $catalog=if($Europe){"$project\data\network.json"}else{"$from\FullCheck\catalog.json"}
    Copy-Item -LiteralPath $catalog -Destination "$dir\FullCheck\catalog.json"
    New-Item "$dir\FullCheck\unplayed-lab-copy" -ItemType File|Out-Null
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content $meta
}
$s=Get-Content $meta -Raw|ConvertFrom-Json
if($s.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $s.pid -ErrorAction SilentlyContinue)){throw 'Check lab status'}
$dir=Join-Path $root $s.world
$f="$dir\FullCheck"
$db="$dir\Saves\default.vcdbs"
$ssd=Test-Path "$f\ssd-lab"
if($ssd){$db="$userlocal\EarthTransport\BalticBatch\$($s.world)\default.vcdbs"}
if(!(Test-Path "$f\unplayed-lab-copy") -or !(Test-Path $db) -or (Test-Path "$db-wal")){throw 'Check lab copy'}
if(Test-Path "$dir\servermagicnumbers.json"){
    $limits=Get-Content "$dir\servermagicnumbers.json" -Raw|ConvertFrom-Json
    $limits.RequestChunkColumnsQueueSize=8192
    $limits|ConvertTo-Json -Depth 10|Set-Content "$dir\servermagicnumbers.json"
}
$archive="$f\prior-$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -ItemType Directory -Path $archive|Out-Null
foreach($name in 'progress.json','verify','inspect','routes.json','blocks.json','depot.json','action.txt','live.json','runways.json','restore','rejoin','add-border','apply-surveys','events.jsonl'){
    if($Mode -notin 'Generate','Restore','Verify' -and $name -in 'progress.json','routes.json','blocks.json','live.json','runways.json','events.jsonl'){continue}
    if(Test-Path "$f\$name"){Move-Item -LiteralPath "$f\$name" -Destination $archive}
}
if($Mode -in 'Generate','Restore','Verify'){
    if($build.Mapped -and !$Trial){
        Copy-Item -LiteralPath "$f\catalog.json" -Destination $archive
        Copy-Item -LiteralPath "$project\data\network.json" -Destination "$f\catalog.json" -Force
        New-Item "$f\apply-surveys" -ItemType File|Out-Null
    }
    Copy-Item -LiteralPath "$f\graph.json" -Destination $archive
    if((Test-Path "$f\audit-positions.json") -and (Get-Item "$f\audit-positions.json").LastWriteTime -gt (Get-Item "$f\graph.json").LastWriteTime){
        Copy-Item -LiteralPath "$f\audit-positions.json" -Destination "$f\graph.json" -Force
    }
    New-Item -ItemType Directory -Force -Path "$f\audit"|Out-Null
    $flavor='FullCheck'
    $result='progress'
    if($Mode -eq 'Generate'){New-Item "$f\add-border","$f\rejoin" -ItemType File|Out-Null}
    else{New-Item "$f\inspect","$f\$($Mode.ToLowerInvariant())" -ItemType File|Out-Null}
    if($Mode -eq 'Verify'){
        $plan=Get-Content "$f\catalog.json" -Raw|ConvertFrom-Json
        $progress=Get-Content "$archive\progress.json" -Raw|ConvertFrom-Json
        $records=@{}
        foreach($a in $progress.airports){$records[$a.Key]=$a}
        $axes=@{}
        if(Test-Path "$f\fields.json"){
            foreach($row in (Get-Content "$f\fields.json" -Raw|ConvertFrom-Json).sites){
                if($row.state -eq 'Placed'){$axes[[int]$row.i]=$row.AxisX}
            }
        }
        $sites=for($i=0;$i -lt $plan.airports.Count;$i++){
            $a=$plan.airports[$i]
            $rec=$records[$a.cell -join ',']
            if($rec.state -eq 'Placed'){
                $axis=if($axes.ContainsKey($i)){$axes[$i]}else{$a.axis}
                @{i=$i;state='Placed';AxisX=$axis;length=$rec.Length;x=$rec.X;y=$rec.Y;z=$rec.Z}
            }
        }
        @{sites=@($sites);placed=@($sites).Count}|ConvertTo-Json -Depth 5|Set-Content "$f\fields.json"
    }
    & "$latvia\Build.ps1" @build -Full
}elseif($Mode -eq 'Fields'){
    $flavor='Fields'
    $result='fields'
    & "$userlocal\EarthTransport\BuildLV\env\Scripts\python.exe" "$PSScriptRoot\options.py" $f
    if($LASTEXITCODE){throw 'Airfield candidates failed'}
    if(Test-Path "$f\fields.json"){Move-Item -LiteralPath "$f\fields.json" -Destination $archive}
    & "$latvia\Build.ps1" @build -ProbeName Fields
}else{
    $flavor='DepotCheck'
    $result='depot'
    [IO.File]::WriteAllText("$f\action.txt",$Mode)
    & "$latvia\Build.ps1" @build -ProbeName DepotCheck
}
$cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
$cfg.ModPaths=@('Mods',"$dir\Mods")
$cfg.WorldConfig.SaveFileLocation=$db
$cfg|ConvertTo-Json -Depth 40|Set-Content "$dir\serverconfig.json"
$mods=@((Get-Content "$latvia\..\versions.json" -Raw | ConvertFrom-Json)|ForEach-Object {
    $path="$latvia\..\.work\mods\$($_.File)"
    if((Get-FileHash $path).Hash -ne $_.Hash){throw "Dependency mismatch"}
    $path
}) + $patch,"$latvia\.work\$flavor"
$env:LOCALAPPDATA=Split-Path $labroot
& $lab start -Headless -Style preset-surviveandbuild -Profile $profile -Mod $mods -NoWait|Out-Null
try{
    $session=Get-Content $meta -Raw|ConvertFrom-Json
    $limit=[datetime]::UtcNow.AddHours(9)
    while([datetime]::UtcNow -lt $limit){
        Start-Sleep -Seconds 3
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Server exited'}
        if($ssd -and (Get-PSDrive C).Free -lt 7GB){throw 'Temporary space limit reached, continue on D'}
        if(!(Test-Path "$f\$result.json")){continue}
        $stream=[IO.File]::Open("$f\$result.json",'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        try{$reader=[IO.StreamReader]::new($stream);$raw=$reader.ReadToEnd()}finally{$stream.Dispose()}
        $p=$raw|ConvertFrom-Json
        if($p.error){throw $p.error}
        if(!$p.final){continue}
        if($Mode -eq 'Verify' -and !(Test-Path "$f\routes.json")){continue}
        Start-Sleep -Seconds 4
        if($Mode -in 'Generate','Restore','Verify'){
            & "$userlocal\EarthTransport\BuildLV\env\Scripts\python.exe" "$latvia\tests\analyze.py" $f
            if($LASTEXITCODE){throw 'Audit failed'}
        }else{Copy-Item "$f\$result.json" "$project\results\$Mode.json" -Force}
        if($Mode -eq 'Retire' -and $p.results.Count -eq 4 -and !($p.results|Where-Object failure)){
            New-Item -ItemType File -Path "$root\retired" -Force|Out-Null
        }
        "Completed $Mode"
        return
    }
    throw 'Timeout'
}finally{
    & $lab stop -Profile $profile
    $env:LOCALAPPDATA=$userlocal
}
