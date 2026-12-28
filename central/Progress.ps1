#Requires -Version 7.0
<#
.SYNOPSIS
Read CentralNetwork's latest dispatch without contacting or controlling VS-Lab.
.EXAMPLE
./central/Progress.ps1 -Failures 10
.EXAMPLE
./central/Progress.ps1 -Json
.EXAMPLE
./central/Progress.ps1 -Archive prior-20261227-091333-871
#>
param(
    [switch]$Json,
    [ValidateRange(0,50000)][int]$Failures=5,
    [ValidatePattern('^prior-\d{8}-\d{6}-\d{3}$')][string]$Archive
)
$ErrorActionPreference='Stop'
$root='D:\VintageModding\EarthTransport\CentralLab\VintageStoryLab\CentralNetwork'

function Read-SharedText([string]$Path) {
    # FullCheck atomically replaces snapshots while appending individual events.
    $stream=[IO.File]::Open($Path,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        $reader=[IO.StreamReader]::new($stream)
        return $reader.ReadToEnd()
    } finally { $stream.Dispose() }
}
function Read-Counters([string]$Path) {
    $values=@{}
    if (!(Test-Path -LiteralPath $Path)) { return $values }
    $doc=[Text.Json.JsonDocument]::Parse((Read-SharedText $Path))
    try {
        foreach ($prop in $doc.RootElement.EnumerateObject()) {
            if ($prop.Name -in 'at','total','decided','placed','active','QueuedJobs','nodes','final','error') {
                $values[$prop.Name]=ConvertFrom-Json -InputObject $prop.Value.GetRawText() -NoEnumerate
            }
        }
    } finally { $doc.Dispose() }
    return $values
}
function Get-Percent($Done,$Total) {
    if ($Total) { [math]::Round(100.0*$Done/$Total,2) }
}
function New-Scope([int]$Total) {
    [ordered]@{total=$Total;decided=0;placed=0;failed=0;remaining=$Total;percent=$null}
}

$session=ConvertFrom-Json -InputObject (Read-SharedText "$root\session.json")
if ($session.world -notmatch '^[0-9a-f]{32}$') { throw 'Invalid lab world' }
$world="$root\$($session.world)"
$check="$world\FullCheck"
$dir=if ($Archive) { "$check\$Archive" } else { $check }
$process=Get-Process -Id $session.pid -ErrorAction SilentlyContinue
$running=!$Archive -and $process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -eq $session.ticks
if (!(Test-Path -LiteralPath "$dir\dispatch.json")) {
    if ($Json) { @{status='No dispatch';running=$running} | ConvertTo-Json }
    else { "No dispatch in $dir" }
    return
}
$dispatchText=Read-SharedText "$dir\dispatch.json"
$dispatch=ConvertFrom-Json -InputObject $dispatchText
$p=Read-Counters "$dir\progress.json"
$requested=@{}
$dependencies=@{}
$filtered=$dispatch.selected -gt 0
if ($filtered) {
    foreach ($id in (Read-SharedText "$dir\only.txt") -split '\s+') { if ($id) { $requested[$id]=$true } }
    if ($requested.Count -ne $dispatch.selected) { throw 'Selection changed. Run the command again.' }
}
# The index maps link dependencies by native key, not by catalogue index.
$hasIndex=Test-Path -LiteralPath "$check\index.json"
if ($hasIndex) {
    $stations=@{}
    $keys=@{}
    $index=[Text.Json.JsonDocument]::Parse((Read-SharedText "$check\index.json"))
    try {
        foreach ($row in $index.RootElement.EnumerateArray()) {
            $id=$row.GetProperty('id').GetString()
            if (!$filtered) { $requested[$id]=$true; continue }
            if ($id.StartsWith('S')) { $stations[$row.GetProperty('key').GetString()]=$id }
            if ($id.StartsWith('L') -and $requested[$id]) {
                $keys[$row.GetProperty('dep1').GetString()]=$true
                $keys[$row.GetProperty('dep2').GetString()]=$true
            }
        }
        foreach ($key in $keys.Keys) {
            $id=$stations[$key]
            if ($id -and !$requested[$id]) { $dependencies[$id]=$true }
        }
    } finally { $index.Dispose() }
}
$events=@()
if (Test-Path -LiteralPath "$dir\events.jsonl") {
    $raw=Read-SharedText "$dir\events.jsonl"
    # Ignore just the unfinished last line, never partially count one decision.
    $raw=$raw.Substring(0,$raw.LastIndexOf("`n")+1).Trim()
    if ($raw) { $events=ConvertFrom-Json -InputObject ('['+($raw -replace '\r?\n',',')+']') -NoEnumerate }
}
if ((Read-SharedText "$dir\dispatch.json") -ne $dispatchText) { throw 'Dispatch changed. Run the command again.' }
$now=[datetime]::UtcNow
$total=$requested.Count+$dependencies.Count
$startup=$null
$startupSource='unknown'
$log="$world\Logs\server-main.log"
$survey=$null
if(!$Archive -and $dispatch.mode -in 'Verify','Restore' -and (Test-Path -LiteralPath $log)){
    $matchesDisk=[regex]::Matches((Read-SharedText $log),'\[LVFull\] Checked (all )?(\d+) columns, (\d+) nodes, (\d+) missing')
    if($matchesDisk.Count){
        $last=$matchesDisk[-1].Groups
        $survey=[ordered]@{complete=$last[1].Success;columns=[int]$last[2].Value;nodes=[int]$last[3].Value;missing=[int]$last[4].Value}
    }
}
if (!$Archive -and $dispatch.mode -eq 'Generate' -and $events.Count -and (Test-Path -LiteralPath $log)) {
    $loaded=[regex]::Matches((Read-SharedText $log),'\[LVFull\] Loaded (\d+)/(\d+) existing decisions')
    if ($loaded.Count -and [int]$loaded[-1].Groups[2].Value -eq $total) {
        $startup=[int]$loaded[-1].Groups[1].Value
        $startupSource='server log'
    }
}
if ($null -eq $startup -and $events.Count -and $dispatch.mode -eq 'Generate') {
    # Older runs may have rotated their logs. Exclude the first burst conservatively.
    $startup=0
    $cutoff=([datetime]$events[0].at).AddSeconds(2)
    while ($startup -lt $events.Count -and [datetime]$events[$startup].at -lt $cutoff) { $startup++ }
    $startupSource='estimated from first burst'
}
$selected=New-Scope $requested.Count
$deps=New-Scope $dependencies.Count
$bad=[Collections.Generic.List[object]]::new()
$times=[Collections.Generic.List[datetime]]::new()
$seen=@{}
for ($n=0; $n -lt $events.Count; $n++) {
    $eventRow=$events[$n]
    $id=$eventRow.id
    if ($seen[$id]) { continue }
    $seen[$id]=$true
    if ($requested[$id]) { $scope=$selected; $label='selected' }
    elseif ($dependencies[$id]) { $scope=$deps; $label='dependency' }
    else { continue } # Verify can report the entire registry for a subset.
    $scope.decided++
    $scope.remaining--
    $at=([datetime]$eventRow.at).ToUniversalTime()
    if ($null -ne $startup -and $n -ge $startup) { $times.Add($at) }
    if ($eventRow.state -eq 'Placed') { $scope.placed++; continue }
    $scope.failed++
    $bad.Add([ordered]@{id=$id;scope=$label;state=$eventRow.state;at=$at;reason=$eventRow.reason})
}
foreach ($scope in $selected,$deps) { $scope.percent=Get-Percent $scope.decided $scope.total }
$done=$selected.decided+$deps.decided
$remaining=$total-$done
$free=[IO.DriveInfo]::new('D').AvailableFreeSpace / 1GB
$paused=Test-Path -LiteralPath "$dir\pause"
$phase=if ($p.error) { 'Probe error' } elseif ($p.final) { 'Final report' } elseif (!$running) { 'Stopped early' }
    elseif ($paused) { 'Paused' } elseif ($free -lt 12) { 'Disk reserve reached' }
    elseif ($survey -and !$survey.complete) { 'Inspecting saved track' }
    elseif (!$events.Count -and !$p.at) { 'Starting' } elseif ($dispatch.mode -ne 'Generate') { $dispatch.mode }
    elseif (!$remaining) { 'Finishing track connections' } else { 'Generating' }
$rate=$null
$eta=$null
$minutes=$null
# Recent decisions per elapsed minute, including idle time since the last event.
# A completion rate is meaningful only during generation, before final rejoining.
if ($phase -eq 'Generating' -and $times.Count -ge 4) {
    $start=$now.AddMinutes(-30)
    $first=$times.BinarySearch($start)
    if ($first -lt 0) { $first=-bnot $first }
    $sample=$times.Count-$first
    if ($first -eq 0) { $start=$times[0]; $sample-- }
    $span=($now-$start).TotalMinutes
    if ($sample -ge 3 -and $span -ge 0.25) {
        $rate=$sample/$span
        $minutes=[math]::Ceiling($remaining/$rate)
        $eta=$now.AddMinutes($minutes)
        $rate=[math]::Round($rate,3)
    }
}
$auditPath=if ($Archive) { "$dir\central.json" } else { "$dir\audit\central.json" }
$audit=$null
if ($p.final -and (Test-Path -LiteralPath $auditPath)) {
    $a=ConvertFrom-Json -InputObject (Read-SharedText $auditPath)
    $audit=[ordered]@{directionalPasses=$a.directionalPasses;directionalTests=$a.directionalTests;
        failures=$a.failures.Count;brokenGeometry=$a.brokenGeometry.Count;missingBlocks=$a.missingBlocks;asymmetricEdges=$a.asymmetricEdges}
}
$alignment=$null
if(Test-Path -LiteralPath "$dir\alignment.jsonl"){
    $lines=Read-SharedText "$dir\alignment.jsonl"
    $lines=$lines.Substring(0,$lines.LastIndexOf("`n")+1).Trim()
    if($lines){
        $links=ConvertFrom-Json -InputObject ('['+($lines -replace '\r?\n',',')+']') -NoEnumerate
        $worst=$links|Sort-Object maximum -Descending|Select-Object -First 1
        $broken=@($links|Where-Object {!$_.connected})
        $alignment=[ordered]@{sections=$links.Count;broken=$broken.Count;maximum=$worst.maximum;
            worstId=$worst.id;from=$worst.from;to=$worst.to;brokenIds=@($broken.id|Where-Object {$_})}
    }
}
$result=[ordered]@{
    alignment=$alignment;survey=$survey;jobs=$dispatch.jobs;terrainWorkers=$dispatch.terrainWorkers
    mode=$dispatch.mode;group=$dispatch.group;phase=$phase;running=$running;started=$dispatch.started
    reportAt=$p.at;lastEvent=if ($events.Count) {$events[-1].at};final=[bool]$p.final;error=$p.error
    selected=$selected;dependencies=$deps;decided=$done;total=$total;percent=(Get-Percent $done $total)
    placed=$selected.placed+$deps.placed;failed=$bad.Count;remaining=$remaining;queued=$p.QueuedJobs
    active=@($p.active | ForEach-Object { if ($_.id -and !$seen[$_.id]) { $_.id } });nodes=$p.nodes
    loadedAtStart=$startup;startupSource=$startupSource;newDecisions=$times.Count
    decisionsPerMinute=$rate;remainingMinutes=$minutes;decisionEtaUtc=$eta
    diskFreeGiB=[math]::Round($free,1);reserveGiB=12;aboveReserveGiB=[math]::Round($free-12,1)
    latestFailures=@($bad | Select-Object -Last $Failures);audit=$audit;folder=$dir
}
if ($Json) { ConvertTo-Json -InputObject $result -Depth 6; return }
$title=if ($dispatch.group) { $dispatch.group } elseif ($filtered) { 'selection' } else { 'all' }
"$($dispatch.mode) / $title · $phase · server running $running"
if ($dispatch.jobs -and $dispatch.mode -eq 'Generate') {
    "Up to $($dispatch.jobs) concurrent placements · terrain workers $($dispatch.terrainWorkers)"
}
if ($survey) { "Disk check · $($survey.columns) chunk columns · $($survey.nodes) nodes · $($survey.missing) missing" }
if ($hasIndex -and ($dispatch.mode -eq 'Generate' -or $events.Count)) {
    "$done/$total decisions ($($result.percent)%) · $($result.placed) placed · $($result.failed) failed or skipped · $remaining remaining"
    "Selected $($selected.decided)/$($selected.total) ($($selected.placed) placed) · dependencies $($deps.decided)/$($deps.total) ($($deps.placed) placed)"
}
if ($p.at) {
    $active=if ($result.active.Count) { $result.active -join ', ' } else { 'none' }
    "Report $(([datetime]$p.at).ToLocalTime().ToString('yyyy-MM-dd HH:mm:ss')) · queued $($p.QueuedJobs) · active $active · nodes $($p.nodes)"
}
if ($null -ne $startup) { "Loaded at startup $startup ($startupSource) · new decisions $($times.Count)" }
if ($eta) { "$rate decisions/min · estimated end of decisions $($eta.ToLocalTime().ToString('yyyy-MM-dd HH:mm')) local · about $minutes min" }
elseif ($phase -eq 'Generating') { 'Waiting for enough recent decisions to estimate time remaining.' }
"D: $($result.diskFreeGiB) GiB free · $($result.aboveReserveGiB) GiB above the 12 GiB reserve"
if ($p.error) { "Probe error · $(($p.error -split '\r?\n')[0])" }
if ($alignment) {
    "At placement · $($alignment.sections) sections · $($alignment.broken) incomplete · largest offset $($alignment.maximum) blocks on $($alignment.worstId) ($($alignment.from) to $($alignment.to))"
}
foreach ($item in $result.latestFailures) { "$($item.id) ($($item.scope)) $($item.state) · $($item.reason)" }
if ($audit) { "Audit · $($audit.directionalPasses)/$($audit.directionalTests) directions · $($audit.failures) failures · $($audit.brokenGeometry) broken sections · $($audit.asymmetricEdges) asymmetric edges" }
