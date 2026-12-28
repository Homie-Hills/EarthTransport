#Requires -Version 7.0
[CmdletBinding(DefaultParameterSetName='Run')]
param(
    [Parameter(Mandatory,ParameterSetName='Prepare')][switch]$PrepareOnly,
    [Parameter(Mandatory,ParameterSetName='Status')][switch]$Status,
    [Parameter(Mandatory,ParameterSetName='Run')][ValidateSet('Generate','Restore','Verify')][string]$Mode,
    [Parameter(ParameterSetName='Run')][string[]]$Only,
    [Parameter(ParameterSetName='Run')][string]$Group,
    [Parameter(ParameterSetName='Run')][string]$GroupsFile,
    [Parameter(ParameterSetName='Run')][ValidateRange(1,336)][int]$TimeoutHours=24
)
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$local=$env:LOCALAPPDATA
$labLocal='D:\VintageModding\EarthTransport\CentralLab'
$profile='CentralNetwork'
$root="$labLocal\VintageStoryLab\$profile"
$meta="$root\session.json"
$style='preset-surviveandbuild'
$lab="$project\..\VS-Lab\Lab.ps1"

function Read-LabJson([string]$Path) {
    $stream=[IO.File]::Open($Path,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        $reader=[IO.StreamReader]::new($stream)
        ConvertFrom-Json -InputObject $reader.ReadToEnd() -AsHashtable
    } finally { $stream.Dispose() }
}
function Write-LabJson([string]$Path,$Data) {
    [IO.File]::WriteAllText("$Path.tmp",(ConvertTo-Json -InputObject $Data -Depth 60 -Compress))
    [IO.File]::Move("$Path.tmp",$Path,$true)
}
function Get-LabSession([string]$Path) {
    $session=Read-LabJson $Path
    if ($session.world -notmatch '^[0-9a-f]{32}$' -or $session.mode -ne 'server' -or
        $session.style -ne $style -or $session.pair) { throw "Unexpected lab session in $Path" }
    return $session
}
function Test-LabRunning($Session) {
    $proc=Get-Process -Id $Session.pid -ErrorAction SilentlyContinue
    return ($null -ne $proc -and $proc.StartTime.ToUniversalTime().Ticks.ToString() -eq $Session.ticks)
}
function Assert-LabSave([string]$Dir) {
    $db="$Dir\Saves\default.vcdbs"
    foreach ($entry in $Dir,"$Dir\Saves","$Dir\FullCheck","$Dir\ModData","$Dir\ModData\earth",$db) {
        if ((Get-Item -LiteralPath $entry).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Unexpected redirect in lab path $entry"
        }
    }
    if (!(Test-Path -LiteralPath "$Dir\FullCheck\unplayed-lab-copy" -PathType Leaf) -or
        !(Test-Path -LiteralPath "$Dir\FullCheck\large-batch" -PathType Leaf) -or
        (Test-Path -LiteralPath "$db-wal") -or (Test-Path -LiteralPath "$db-journal")) {
        throw "Expected a stopped unplayed lab copy with no pending writes at $Dir"
    }
}
function Initialize-CentralCopy {
    $pilot="$local\EarthTransport\BatchLab\VintageStoryLab\EuropePilot"
    $source=Get-LabSession "$pilot\session.json"
    if (Test-LabRunning $source) { throw 'Stop EuropePilot before copying' }
    $from="$pilot\$($source.world)"
    Assert-LabSave $from
    $cfg=Read-LabJson "$from\serverconfig.json"
    $sourceDb="$from\Saves\default.vcdbs"
    $expected=(Get-Content -LiteralPath "$project\europe\results\save.sha256" -Raw).Trim()
    if ($cfg.WorldConfig.SaveFileLocation -ne $sourceDb -or $cfg.WorldConfig.PlayStyle -ne 'earth-10' -or
        $expected -notmatch '^[0-9A-F]{64}$' -or
        (Read-LabJson "$from\FullCheck\lookup.json").revision -ne (Read-LabJson "$project\europe\results\review.json").revision) {
        throw 'The configured EuropePilot world does not match the verified pilot'
    }
    $slug=[guid]::NewGuid().ToString('N')
    $dest="$root\$slug"
    $bytes=(Get-Item -LiteralPath $sourceDb).Length
    if ((Get-PSDrive D).Free -lt ($bytes + 3GB)) { throw 'Insufficient space on D: for the pilot copy' }
    New-Item -ItemType Directory -Path $dest | Out-Null
    New-Item -ItemType Directory -Path "$dest\Saves","$dest\ModData","$dest\FullCheck" | Out-Null
    $db="$dest\Saves\default.vcdbs"
    Write-Output "Copying $bytes bytes from stopped EuropePilot to $dest"
    # Prevent a writer opening the source save during the copy. The published
    # checkpoint is a hash of the stopped lab database, before player use.
    $inputDb=[IO.File]::Open($sourceDb,'Open','Read','Read')
    try {
        $outputDb=[IO.File]::Open($db,'CreateNew','Write','None')
        try { $inputDb.CopyTo($outputDb,4MB) } finally { $outputDb.Dispose() }
        Copy-Item -LiteralPath "$from\ModData\earth" -Destination "$dest\ModData\earth" -Recurse
        Copy-Item -LiteralPath "$from\FullCheck\graph.json","$from\FullCheck\fields.json" -Destination "$dest\FullCheck"
        Copy-Item -LiteralPath "$from\servermagicnumbers.json" -Destination $dest
        Assert-LabSave $from
    } finally { $inputDb.Dispose() }
    Write-Output "Checking the D: copy against the EuropePilot release hash"
    if ((Get-FileHash -LiteralPath $db -Algorithm SHA256).Hash -ne $expected) { throw 'Pilot copy checksum mismatch' }
    $cfg.Ip='127.0.0.1'
    $cfg.Upnp=$false
    $cfg.AdvertiseServer=$false
    $cfg.ModPaths=@('Mods',"$dest\Mods")
    $cfg.WorldConfig.SaveFileLocation=$db
    Write-LabJson "$dest\serverconfig.json" $cfg
    Write-LabJson "$dest\FullCheck\origin.json" @{profile='EuropePilot';world=$source.world;sha256=$expected;bytes=$bytes}
    New-Item -ItemType File -Path "$dest\FullCheck\large-batch","$dest\FullCheck\unplayed-lab-copy" | Out-Null
    Assert-LabSave $dest
    # Lab.ps1 reuses a matching server session and selects a new loopback port.
    Write-LabJson $meta @{world=$slug;mode='server';style=$style;pid=2147483647;ticks='0';port=0;pair='';dual=$false}
}

function Get-WorkSelection($Plan) {
    if ($GroupsFile -and !$Group) { throw '-GroupsFile also needs -Group' }
    if ($Only -and $Group) { throw 'Select either -Group or -Only' }
    if ($Mode -eq 'Restore' -and ($Group -or $Only)) { throw 'Restore inspects the whole saved graph' }
    $requested=$Only
    if ($Group) {
        $file=if ($GroupsFile) { (Resolve-Path -LiteralPath $GroupsFile).Path } else { "$PSScriptRoot\data\groups.json" }
        $groups=Read-LabJson $file
        if ($groups.revision -and $groups.revision -ne $Plan.revision) { throw 'Group file targets another network' }
        if ($groups.groups) { $groups=$groups.groups }
        $requested=$groups[$Group]
        if (!$requested) { throw "Missing or empty group '$Group'" }
    }
    $limits=@{S=$Plan.stations.Count;L=$Plan.links.Count;A=$Plan.airports.Count}
    $seen=[Collections.Generic.HashSet[string]]::new()
    foreach ($item in $requested) {
        foreach ($id in ($item -split ',')) {
            $key=$id.Trim().ToUpperInvariant()
            if ($key -notmatch '^([SLA])(0|[1-9][0-9]*)$' -or [int]$Matches[2] -ge $limits[$Matches[1]]) {
                throw "Invalid work ID '$id' for this catalogue"
            }
            if ($seen.Add($key)) { $key }
        }
    }
}
function Update-Runways($Plan,[string]$CheckDir) {
    # Use native surveyed axes when the previous run selected alternate airfields.
    if (!(Test-Path "$CheckDir\progress.json")) { return }
    $records=@{}
    foreach ($row in (Read-LabJson "$CheckDir\progress.json").airports) { $records[$row.Key]=$row }
    $fields=Read-LabJson "$CheckDir\fields.json"
    $sites=@{}
    foreach ($row in $fields.sites) { if ($row.state -eq 'Placed') { $sites[[int]$row.i]=$row } }
    for ($i=0; $i -lt $Plan.airports.Count; $i++) {
        $air=$Plan.airports[$i]
        $rec=$records[$air.cell -join ',']
        if (!$rec) { continue }
        if ($rec.state -ne 'Placed') { $sites.Remove($i); continue }
        $axis=if ($sites.ContainsKey($i)) { $sites[$i].AxisX } else { $air.axis }
        $sites[$i]=@{i=$i;state='Placed';AxisX=$axis;length=$rec.Length;x=$rec.X;y=$rec.Y;z=$rec.Z}
    }
    Write-LabJson "$CheckDir\fields.json" @{sites=@($sites.Values | Sort-Object i);placed=$sites.Count}
}
function Read-CentralProgress([string]$Path) {
    # Read just the counters. Never hold an exclusive handle over an atomic report update.
    $stream=[IO.File]::Open($Path,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        $json=[Text.Json.JsonDocument]::Parse($stream)
        $report=[ordered]@{}
        foreach ($property in $json.RootElement.EnumerateObject()) {
            if ($property.Name -in 'at','final','decided','total','placed','QueuedJobs','nodes','active','error') {
                $report[$property.Name]=ConvertFrom-Json -InputObject $property.Value.GetRawText() -NoEnumerate
            }
        }
        return $report
    } finally { if ($json) { $json.Dispose() }; $stream.Dispose() }
}
function Wait-CentralRun($Session,[string]$CheckDir) {
    $limit=[datetime]::UtcNow.AddHours($TimeoutHours)
    $previous=[datetime]::MinValue
    while ([datetime]::UtcNow -lt $limit) {
        Start-Sleep -Seconds 4
        if (!(Test-LabRunning $Session)) { throw 'CentralNetwork server exited. Check server-main.log.' }
        if ((Get-PSDrive D).Free -lt 12GB) { throw 'D: reached the 12 GB free-space reserve' }
        $file=Get-Item -LiteralPath "$CheckDir\progress.json" -ErrorAction SilentlyContinue
        if (!$file) { continue }
        if ($file.LastWriteTimeUtc -ne $previous) {
            $previous=$file.LastWriteTimeUtc
            $p=Read-CentralProgress $file.FullName
            if ($p.error) { throw $p.error }
            Write-Output "$($p.at) $Mode decided $($p.decided)/$($p.total), placed $($p.placed), queued $($p.QueuedJobs), nodes $($p.nodes)"
        }
        if (!$p.final) { continue }
        # FullCheck publishes the final graph immediately AFTER its final progress report.
        $graph=Get-Item -LiteralPath "$CheckDir\graph.json" -ErrorAction SilentlyContinue
        if (!$graph -or $graph.LastWriteTimeUtc -lt $previous -or (Test-Path "$CheckDir\graph.json.tmp")) { continue }
        if ($Mode -eq 'Verify' -and !(Test-Path "$CheckDir\routes.json")) { continue }
        return
    }
    throw "Timeout after $TimeoutHours hours"
}

if ($Status) {
    if (!(Test-Path -LiteralPath $meta)) { Write-Output 'No prepared CentralNetwork session yet'; return }
    $session=Get-LabSession $meta
    $check="$root\$($session.world)\FullCheck"
    $snapshot=[ordered]@{world=$session.world;running=(Test-LabRunning $session);port=$session.port;folder=$check}
    if (Test-Path "$check\dispatch.json") { $snapshot.dispatch=Read-LabJson "$check\dispatch.json" }
    if (Test-Path "$check\progress.json") { $snapshot.progress=Read-CentralProgress "$check\progress.json" }
    ConvertTo-Json -InputObject $snapshot -Depth 6
    return
}
New-Item -ItemType Directory -Path $root -Force | Out-Null
$lock=[IO.File]::Open("$root\controller.lock",'OpenOrCreate','ReadWrite','None')
try {
    if (!(Test-Path -LiteralPath $meta)) {
        if (!$PrepareOnly) { throw 'Run -PrepareOnly first' }
        Initialize-CentralCopy
    }
    $session=Get-LabSession $meta
    if (Test-LabRunning $session) { throw 'CentralNetwork is already running' }
    $dir="$root\$($session.world)"
    $check="$dir\FullCheck"
    Assert-LabSave $dir
    $origin=Read-LabJson "$check\origin.json"
    if ($origin.profile -ne 'EuropePilot' -or $origin.world -eq $session.world) { throw 'Unexpected lab origin' }
    if ($PrepareOnly) { Write-Output "Prepared CentralNetwork at $dir"; return }
    if ((Get-PSDrive D).Free -lt 12GB) { throw 'Need at least 12 GB free on D:' }
    $cfg=Read-LabJson "$dir\serverconfig.json"
    if ($cfg.WorldConfig.SaveFileLocation -ne "$dir\Saves\default.vcdbs" -or
        ($cfg.ModPaths -join '|') -ne "Mods|$dir\Mods" -or $cfg.Ip -ne '127.0.0.1' -or
        $cfg.Upnp -or $cfg.AdvertiseServer) { throw 'Unexpected CentralNetwork configuration' }
    $catalog="$PSScriptRoot\data\network.json"
    $plan=Read-LabJson $catalog
    if (!$plan.revision -or !$plan.links.Count) { throw 'Missing Central network or revision' }
    $ids=@(Get-WorkSelection $plan)
    if (($PSBoundParameters.ContainsKey('Only') -or $PSBoundParameters.ContainsKey('Group')) -and !$ids.Count) {
        throw 'Empty selection. Omit both -Only and -Group for the full network.'
    }
    if ($Mode -eq 'Verify' -and $ids.Count -and !($ids -match '^L')) {
        Write-Warning 'No sections selected. No directional route searches will run.'
    }
    if (Test-Path "$check\catalog.json") {
        if ((Get-FileHash "$check\catalog.json").Hash -ne (Get-FileHash $catalog).Hash) {
            throw 'This session already uses another network. Restore its matching catalogue.'
        }
    } elseif ($Mode -ne 'Generate') { throw 'Start with Generate to migrate the unplayed copy' }
    $py="$local\EarthTransport\BuildLV\env\Scripts\python.exe"
    $analyzer="$PSScriptRoot\analyze.py"
    foreach ($path in $py,$analyzer,$lab) { if (!(Test-Path -LiteralPath $path)) { throw "Missing $path" } }
    $mods=@(foreach ($pin in (Get-Content "$project\versions.json" -Raw | ConvertFrom-Json)) {
        $path="$project\.work\mods\$($pin.File)"
        if ((Get-FileHash -LiteralPath $path).Hash -ne $pin.Hash) { throw "Dependency mismatch $path" }
        $path
    })
    & "$project\latvia\Build.ps1" -Central -Full
    $mods+="$PSScriptRoot\dist\earthtransport_0.9.0.zip","$project\latvia\.work\FullCheck"
    if (!(Test-Path "$check\catalog.json")) { Copy-Item -LiteralPath $catalog -Destination "$check\catalog.json" }
    $archive="$check\prior-$(Get-Date -Format yyyyMMdd-HHmmss-fff)"
    New-Item -ItemType Directory -Path $archive | Out-Null
    New-Item -ItemType Directory -Path "$check\audit" -Force | Out-Null
    Copy-Item -LiteralPath "$check\graph.json","$check\fields.json" -Destination $archive
    if ($Mode -eq 'Verify') { Update-Runways $plan $check }
    if (Test-Path -LiteralPath "$check\audit\central.json") {
        Move-Item -LiteralPath "$check\audit\central.json" -Destination $archive
    }
    foreach ($name in 'dispatch.json','progress.json','only.txt','verify','inspect','restore','rejoin','add-border','alignment.jsonl','first.txt',
        'apply-surveys','routes.json','route-lines.json','blocks.json','events.jsonl','live.json','runways.json','schedule.json') {
        if (Test-Path -LiteralPath "$check\$name") { Move-Item -LiteralPath "$check\$name" -Destination $archive }
    }
    if ($ids.Count) { [IO.File]::WriteAllLines("$check\only.txt",[string[]]$ids) }
    if ($Mode -eq 'Generate') {
        New-Item -ItemType File -Path "$check\add-border","$check\rejoin" | Out-Null
        if($Group -eq 'Extension' -and !$GroupsFile){
            $selections=(Read-LabJson "$PSScriptRoot\data\groups.json").groups
            [IO.File]::WriteAllLines("$check\first.txt",[string[]]($selections.Pilot+$selections.International))
        }
    } else {
        New-Item -ItemType File -Path "$check\inspect","$check\$($Mode.ToLowerInvariant())" | Out-Null
    }
    # Only this unplayed continuation lab uses the batch probe. Keep VS in
    # reduced-thread mode. Parallel terrain passes failed a fresh-world trial.
    $jobs=3
    New-Item -ItemType File -Force -Path "$check\batch-tuning" | Out-Null
    [IO.File]::WriteAllText("$check\rail-jobs.txt",[string]$jobs)
    Write-LabJson "$check\dispatch.json" @{mode=$Mode;group=$Group;selected=$ids.Count;revision=$plan.revision;started=[datetime]::UtcNow;jobs=$jobs;terrainWorkers=1}
    $plan=$null
    $savedTemp=$env:TEMP
    $savedTmp=$env:TMP
    $savedUtf8=$env:PYTHONUTF8
    New-Item -ItemType Directory -Path "$labLocal\Temp" -Force | Out-Null
    try {
        $env:LOCALAPPDATA=$labLocal
        $env:TEMP=$env:TMP="$labLocal\Temp"
        $env:PYTHONUTF8='1'
        try {
            & $lab start -Headless -Style $style -Profile $profile -Mod $mods -NoWait | Out-Null
            $launched=Get-LabSession $meta
            if ($launched.world -ne $session.world -or !$launched.port) { throw 'VS-Lab launched a different session' }
            Wait-CentralRun $launched $check
        } finally {
            try { & $lab stop -Profile $profile }
            catch {
                if (!$launched) { throw }
                if (Test-LabRunning $launched) { Wait-Process -Id $launched.pid -Timeout 150 }
            }
        }
        Assert-LabSave $dir
        & $py -B $analyzer $check
        if ($LASTEXITCODE) { throw "Central analysis failed. See $check" }
        Write-Output "Completed $Mode. Reports in $check"
    } finally {
        $env:LOCALAPPDATA=$local
        $env:TEMP=$savedTemp
        $env:TMP=$savedTmp
        $env:PYTHONUTF8=$savedUtf8
    }
} finally { $lock.Dispose() }
