# Small fresh-world checks independent of the large continuation save.
param([Parameter(Mandatory)][ValidatePattern('^Central[A-Za-z0-9]+$')][string]$Profile,
    [string[]]$Only,[switch]$Verify,[switch]$Restore,[switch]$OnD,
    [ValidateRange(1,6)][int]$Threads=1,[ValidateRange(1,6)][int]$Jobs=3,[switch]$Tuned)
$ErrorActionPreference='Stop'
if($Profile -eq 'CentralNetwork'){throw 'Use Run.ps1 for the continuation lab'}
if($Verify -and $Restore){throw 'Do a separate verification after restoring'}
$root=Split-Path $PSScriptRoot
$lab="$root\..\VS-Lab\Lab.ps1"
$base="$env:LOCALAPPDATA\EarthTransport\BatchLab"
$b="$base\VintageStoryLab\EuropePilot"
$source=Join-Path $b (Get-Content "$b/session.json" -Raw|ConvertFrom-Json).world
if($OnD){$base='D:\VintageModding\EarthTransport\CentralLab'}
$folder="$base\VintageStoryLab\$Profile"
if(!$Verify -and !$Restore){
    if(Test-Path $folder){throw 'Use a new trial name'}
    if(!$Only){throw 'Select a small batch of sites or links'}
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$folder\$slug"
    New-Item -Path "$dir\FullCheck","$dir\Saves","$dir\ModData" -ItemType Directory -Force|Out-Null
    $cfg=Get-Content "$source\serverconfig.json" -Raw|ConvertFrom-Json
    $cfg.ModPaths=@('Mods',"$dir\Mods")
    $cfg.WorldConfig.SaveFileLocation="$dir\Saves\default.vcdbs"
    $cfg.WorldConfig.WorldName="Central trial"
    $cfg|ConvertTo-Json -Depth 50|Set-Content "$dir\serverconfig.json"
    Copy-Item -LiteralPath "$source\ModData\earth" -Destination "$dir\ModData" -Recurse
    $magic=Get-Content "$source\servermagicnumbers.json" -Raw|ConvertFrom-Json
    $magic.CompressedChunkTTL=120000
    $magic.UncompressedChunkTTL=30000
    $magic.ServerAutoSave=90
    $magic.MaxWorldgenThreads=$Threads
    $Jobs|Set-Content "$dir\FullCheck\rail-jobs.txt"
    $magic|ConvertTo-Json -Depth 15|Set-Content "$dir\servermagicnumbers.json"
    Copy-Item -LiteralPath "$PSScriptRoot\data\network.json" -Destination "$dir\FullCheck\catalog.json"
    $Only|Set-Content "$dir\FullCheck\only.txt"
    New-Item -Path "$dir\FullCheck\unplayed-lab-copy","$dir\FullCheck\large-batch","$dir\FullCheck\rejoin" -ItemType File|Out-Null
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content "$folder\session.json"
}else{
    $session=Get-Content "$folder\session.json" -Raw|ConvertFrom-Json
    if($session.world -notmatch '^[0-9a-f]{32}$' -or (Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Check lab'}
    $dir=Join-Path $folder $session.world
    if((Get-FileHash "$dir\FullCheck\catalog.json").Hash -ne (Get-FileHash "$PSScriptRoot\data\network.json").Hash){throw 'Wrong catalog'}
    if((Test-Path "$dir\Saves\default.vcdbs-wal") -or !(Test-Path "$dir\FullCheck\unplayed-lab-copy")){throw 'Check save'}
    $archive="$dir\FullCheck\prior-"+[guid]::NewGuid().ToString("N")
    New-Item -ItemType Directory -Path $archive|Out-Null
    if($Verify){
        $catalog=Get-Content "$dir\FullCheck\catalog.json" -Raw|ConvertFrom-Json
        $air=@{}
        foreach($r in (Get-Content "$dir\FullCheck\progress.json" -Raw|ConvertFrom-Json).airports){
            if($r.state -eq 'Placed'){$air[$r.Key]=$r}
        }
        $sites=@(for($i=0;$i -lt $catalog.airports.Count;$i++){
            $site=$catalog.airports[$i]
            $r=$air[($site.cell -join ',')]
            if($r){@{i=$i;state='Placed';AxisX=$site.axis;length=$r.Length;x=$r.X;y=$r.Y;z=$r.Z}}
        })
        @{sites=$sites;placed=$sites.Count}|ConvertTo-Json -Depth 5|Set-Content "$dir\FullCheck\fields.json"
    }
    Copy-Item -LiteralPath "$dir\FullCheck\graph.json" -Destination $archive
    foreach($file in 'verify','restore','inspect','routes.json','route-lines.json','progress.json','blocks.json'){
        if(Test-Path -LiteralPath "$dir\FullCheck\$file"){Move-Item -LiteralPath "$dir\FullCheck\$file" -Destination $archive}
    }
    $phase=if($Verify){'verify'}else{'restore'}
    New-Item -Path "$dir\FullCheck\$phase","$dir\FullCheck\inspect" -ItemType File|Out-Null
}
if($Tuned){New-Item -Path "$dir\FullCheck\batch-tuning" -ItemType File -Force|Out-Null}
& "$root\latvia\Build.ps1" -Full -Central
$mods=@((Get-Content "$root\versions.json" -Raw|ConvertFrom-Json)|ForEach-Object {
    $path="$root\.work\mods\$($_.File)"
    if((Get-FileHash $path).Hash -ne $_.Hash){throw "Dependency mismatch"}
    $path
}) + "$PSScriptRoot\dist\earthtransport_0.9.0.zip","$root\latvia\.work\FullCheck"
$local=$env:LOCALAPPDATA
$env:LOCALAPPDATA=$base
try{
$normal=(Get-Content "$dir\servermagicnumbers.json" -Raw|ConvertFrom-Json).MaxWorldgenThreads -gt 1
& $lab start -Headless -NormalServerThreads:$normal -Style preset-surviveandbuild -Profile $Profile -Mod $mods -NoWait|Out-Null
try{
    $session=Get-Content "$folder\session.json" -Raw|ConvertFrom-Json
    $end=[DateTime]::UtcNow.AddMinutes(60)
    while([DateTime]::UtcNow -lt $end){
        Start-Sleep -Seconds 5
        if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Server exited'}
        if((Get-PSDrive $base[0]).Free -lt 12GB){throw 'Insufficient space'}
        if(!(Test-Path "$dir\FullCheck\progress.json")){continue}
        try{$p=Get-Content "$dir\FullCheck\progress.json" -Raw|ConvertFrom-Json}catch [System.IO.IOException]{continue}
        if($p.error){throw $p.error}
        if(!$p.final){continue}
        Start-Sleep -Seconds 5
        "$($p.placed) of $($p.total) reported placed"
        return
    }
    throw 'Timeout'
}finally{
    try { & $lab stop -Profile $Profile }
    catch { if(Get-Process -Id $session.pid -ErrorAction SilentlyContinue){Wait-Process -Id $session.pid -Timeout 90} }
}
}finally{$env:LOCALAPPDATA=$local}
