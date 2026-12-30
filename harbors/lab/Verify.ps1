#Requires -Version 7
# Require evidence from a fresh run, a clean restart and the saved block probe.
param([Parameter(Mandatory)][string]$DataPath,[string]$Prior,[string]$Output)
$ErrorActionPreference='Stop'
if(!$Prior){
    $reports=@(Get-ChildItem -LiteralPath $DataPath -Directory -Filter 'previous-reports-*')
    if($reports.Count -ne 1){throw 'Specify -Prior pointing at exactly one previous-reports directory.'}
    $Prior=$reports[0].FullName
}
function Read-ControlEvidence([string]$file){
    if(!(Test-Path -LiteralPath $file)){throw "Missing $file"}
    Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
}
$initial=Read-ControlEvidence "$Prior/result.json"
$replay=Read-ControlEvidence "$DataPath/DemandTest/result.json"
$ports=@(Read-ControlEvidence "$Prior/ports.json")
$observed=Read-ControlEvidence "$DataPath/HarborProbe/restored.json"
$restored=@($observed.docks)
$decks=@(Read-ControlEvidence "$DataPath/HarborProbe/saved.json")
$profile=Read-ControlEvidence "$DataPath/serverconfig.json"
$plans=Read-ControlEvidence "$DataPath/report/layout.json"
$initialPlan=Read-ControlEvidence "$DataPath/report-first/layout.json"
if($initialPlan.candidate -ne (Get-Content -LiteralPath "$Prior/patch-sha256.txt")){throw 'First-run fingerprint is for a different archive.'}
$patches=@(Get-ChildItem "$DataPath/Mods" -Filter 'earthtransport_*.zip' -File)
if($patches.Count -ne 1 -or $plans.candidate -ne (Get-FileHash $patches[0]).Hash){throw 'Candidate layout fingerprint is for a different archive.'}
if($profile.WorldConfig.WorldConfiguration.earthWorldSize -ne '10' -or $plans.seed -ne $profile.WorldConfig.Seed){throw 'Unexpected test geometry.'}
if($initialPlan.baseline -ne $plans.baseline -or $initialPlan.international -ne $plans.international){throw 'Layout tests used a different baseline.'}
if($ports.Count -lt 1 -or $restored.Count -ne $ports.Count -or $decks.Count -ne $ports.Count){throw 'Saved dock count changed.'}
foreach($p in $ports){
    $r=@($restored|Where-Object id -eq $p.id)
    $d=@($decks|Where-Object id -eq $p.id)
    if($d.Count -ne 1 -or $r.Count -ne 1){throw "Missing or duplicate dock $($p.id)"}
    if($observed.replies.($p.id) -notlike "*$($p.length) block pier* /earth tp *"){throw "Saved harbor lookup failed for $($p.id)"}
    foreach($field in 'id','x','y','z','dx','dz','length','source'){
        if($r[0].$field -ne $p.$field){throw "Changed $field for $($p.id)"}
    }
    if($p.Yard){
        if($d[0].facilityChecks -lt 1){throw "No facility checks at $($p.id)"}
        foreach($field in 'Width','Depth','Side','Front','Style','Stacks','Warehouse','Crane'){
            if($r[0].Yard.$field -ne $p.Yard.$field){throw "Changed yard $field at $($p.id)"}
        }
    }
    if($d[0].deckBlocks -ne $p.length*5 -or $d[0].mismatched -ne 0 -or $d[0].checks -lt $p.length*13){
        throw "Saved deck failed inspection for $($p.id)"
    }
}
$commands=@(
    '/etroute Mettlach > Besseringen (Saar) | Mettlach → Besseringen (Saar) · direct · 241 blocks',
    '/etroute Besseringen (Saar) > Mettlach | Besseringen (Saar) → Mettlach · direct · 241 blocks'
)
foreach($run in $initial,$replay){
    foreach($line in $commands){if($run.replies -notcontains $line){throw "Failed: $line"}}
    if(!($run.replies -match '^/etfind EVRA \| .*EVRA \(LV, large_airport, Placed\)')){throw 'Rīga airfield was not placed.'}
}
# Preserve the actual counts in the diagnostic file even if the rail check fails.
$railFailed=$initial.nodeCount -lt 1 -or $initial.nodeCount -ne $replay.checkedNodes -or $replay.missing -ne 0
if($replay.nodeCount -ne $initial.nodeCount){throw 'Rail graph node count changed after restart.'}
if(!($initial.replies -match '^/etbuild status \| 0 pending, 4 placed, 0 unsuccessful')){throw 'Initial demand requests failed.'}
function Get-LogCounts($path){
    $lines=Get-Content -LiteralPath $path
    $slow=@($lines|ForEach-Object {if($_ -match 'Server overloaded. A tick took (\d+)ms'){[int]$Matches[1]}})
    [ordered]@{
        errors=@($lines -match '\[(Error|Fatal)\]').Count
        lostReservations=@($lines -match 'could not restore shared reservation').Count
        slowTicks=$slow.Count
        slowestMs=($slow|Measure-Object -Maximum).Maximum
        actorWarnings=@($lines -match 'failed to complete initialisation').Count
    }
}
$logs=@{firstRun=Get-LogCounts "$Prior/server-main.log";restart=Get-LogCounts "$DataPath/Logs/server-main.log"}
foreach($run in $logs.Values){
    if($run.lostReservations -or $run.errors){throw 'Check test server log errors and reservation replay.'}
}
$summary=[ordered]@{
    serverLogs=$logs
    layout=$plans
    firstRunLabBuild=$initialPlan.candidate
    restoredUsingPlayerBuild=$plans.candidate
    harborReplies=$observed.replies
    controls=[ordered]@{
        beforeAndAfter=$commands+@($replay.replies -match '^/etfind EVRA ')
        initialNodes=$initial.nodeCount
        restoredNodes=$replay.nodeCount
        checkedAfterRestart=$replay.checkedNodes
        missing=$replay.missing
    }
    savedDocks=$decks
    totalDeckBlocks=($decks|Measure-Object deckBlocks -Sum).Sum
    totalFacilityChecks=($decks|ForEach-Object {[int]$_.facilityChecks}|Measure-Object -Sum).Sum
    totalBlockChecks=($decks|Measure-Object checks -Sum).Sum
} |ConvertTo-Json -Depth 7
if($Output){$summary|Set-Content -LiteralPath $Output}
if($railFailed){throw 'Rail node loss.'}
$summary
