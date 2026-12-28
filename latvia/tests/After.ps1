# Work only on a stopped lab instance. Preserve the first pass and verify again after saving.
param([ValidateSet("LatviaFull","LatviaFullF")][string]$Profile="LatviaFull",
    [ValidateSet("repair","rejoin","verify","restore")][string]$Mode="verify",
    [string]$Python="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe",[switch]$Inspect)
$ErrorActionPreference="Stop"
$env:PYTHONUTF8=1
$project=Split-Path $PSScriptRoot
$lab="$project\..\..\VS-Lab\Lab.ps1"
$root="$env:LOCALAPPDATA\VintageStoryLab\$Profile"
$meta=Get-Content "$root\session.json" -Raw|ConvertFrom-Json
if($meta.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $meta.pid -ErrorAction SilentlyContinue)){throw "Expected a stopped lab world"}
$dir=Join-Path $root $meta.world
$base="$dir\FullCheck"
if(!(Test-Path "$base/progress.json") -or (Test-Path "$dir/Saves/default.vcdbs-wal")){throw 'Missing result or pending database writes'}
$trial=Test-Path "$dir/trial"
if($trial -and ((Get-FileHash "$base/catalog.json").Hash -ne (Get-FileHash "$project/.work/adjusted.json").Hash)){throw 'Different trial catalogue'}
$tag=Get-Date -Format 'yyyyMMdd-HHmmss'
$archive="$base/before-$Mode-$tag"
New-Item -ItemType Directory -Path $archive|Out-Null
Copy-Item -Path "$base/*.json","$base/events.jsonl","$base/audit" -Destination $archive -Recurse
Get-Content "$dir/Logs/server-main.log"|Where-Object {$_ -match '\[LVFull\]|\[EarthTransport\]|\[Error\]|\[Fatal\]'} |Set-Content "$archive/generation.log"
foreach($name in 'verify','only.txt','retry.txt','rejoin','progress.json','routes.json','inspect','blocks.json','restore'){
    if(Test-Path "$base/$name"){Move-Item -LiteralPath "$base/$name" -Destination "$archive/input-$name"}
}
if($Inspect -or $Mode -eq 'restore'){New-Item "$base/inspect" -ItemType File|Out-Null}
if($Mode -eq 'restore'){
    New-Item "$base/restore" -ItemType File|Out-Null
}elseif($Mode -eq 'repair'){
    $wanted=@(Import-Csv "$archive/audit/sites.csv"|Where-Object status -eq 'Skipped'|ForEach-Object id)
    $wanted+=@(Import-Csv "$archive/audit/sections.csv"|Where-Object {$_.status -in 'Failed','Skipped','Blocked'}|ForEach-Object id)
    $wanted|Set-Content "$base/retry.txt"
    New-Item "$base/rejoin" -ItemType File|Out-Null
    "Retry candidates $($wanted.Count)"
}elseif($Mode -eq 'rejoin'){
    New-Item "$base/rejoin" -ItemType File|Out-Null
}else{
    New-Item "$base/verify" -ItemType File|Out-Null
}
& "$PSScriptRoot/Full.ps1" -Profile $Profile -Resume -Trial:$trial
try{
    $session=Get-Content "$root/session.json" -Raw|ConvertFrom-Json
    $limit=[datetime]::UtcNow.AddMinutes(90)
    while([datetime]::UtcNow -lt $limit){
        Start-Sleep -Seconds 8
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw "Server exited"}
        if(!(Test-Path "$base/progress.json")){continue}
        $p=Get-Content "$base/progress.json" -Raw|ConvertFrom-Json
        if(!$p.final){continue}
        if($Mode -eq 'verify' -and !(Test-Path "$base/routes.json")){continue}
        if(!(Get-Content "$dir/Logs/server-main.log" -Tail 400|Where-Object {$_ -match '\[LVFull\] (Generation finished|Verification complete)'})){continue}
        Start-Sleep -Seconds 4
        & $Python "$PSScriptRoot/analyze.py" $base
        if($LASTEXITCODE){throw 'Audit failed'}
        $page=if($trial){"Network-revised.html"}else{"Network-test.html"}
        & $Python "$PSScriptRoot/view.py" $base "$base/audit" "$project/$page"
        if($LASTEXITCODE){throw 'Viewer failed'}
        return
    }
    throw 'Time limit for this lab pass'
}finally{
    & $lab stop -Profile $profile
}
