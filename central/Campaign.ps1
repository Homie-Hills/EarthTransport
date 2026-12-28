#Requires -Version 7
# Drive one CentralNetwork copy. Never start a second simultaneous writer.
param([switch]$AfterApproaches)
$ErrorActionPreference='Stop'
$lab='D:\VintageModding\EarthTransport\CentralLab\VintageStoryLab\CentralNetwork'
$run="$PSScriptRoot\Run.ps1"
$session=Get-Content "$lab\session.json" -Raw | ConvertFrom-Json
if ($session.world -notmatch '^[a-f0-9]{32}$') {throw 'Invalid lab'}
$dir="$lab\$($session.world)\FullCheck"
$results="$PSScriptRoot\results"
if(!(Test-Path "$dir\unplayed-lab-copy") -or !(Test-Path "$dir\origin.json")){throw 'Not a continuation lab'}
$revision=(Get-Content "$PSScriptRoot\data\groups.json" -Raw|ConvertFrom-Json).revision
$lock=[IO.File]::Open("$lab\campaign.lock",'OpenOrCreate','ReadWrite','None')
function Save-CentralReview([string]$Label) {
    $review=Get-Content "$dir\audit\central.json" -Raw|ConvertFrom-Json
    if($review.revision -ne $revision){throw 'Unexpected review'}
    Copy-Item -LiteralPath "$dir\audit\central.json" -Destination "$results\$Label.json"
    Write-Host "$Label · $($review.placed) placed · $($review.failures.Count) failures · $($review.brokenGeometry.Count) geometry failures · $($review.directionalPasses)/$($review.directionalTests) directions"
}
function Invoke-CentralPhase([string]$Stage,[string]$Label) {
    if(Test-Path "$lab\stop-after-stage"){throw 'Stopped at stage boundary'}
    if((Get-Content "$lab\session.json" -Raw|ConvertFrom-Json).world -ne $session.world){throw 'Lab session changed'}
    $params=@{Mode=$Stage; TimeoutHours=168}
    if($Stage -ne 'Restore'){$params.Group='Extension'}
    try { & $run @params }
    catch {
        # A rejected site remains a finding. Continue through the disk and routing
        # audit only when the runner has completed the stage and written a report.
        if($_.Exception.Message -notlike 'Central analysis failed.*' -or !(Test-Path "$dir\audit\central.json")){throw}
        Write-Warning $_.Exception.Message
    }
    Save-CentralReview $Label
}
try {
    if($AfterApproaches){
        $previous=Get-Content "$dir\dispatch.json" -Raw|ConvertFrom-Json
        if($previous.mode -ne 'Verify' -or $previous.group -ne 'Approaches' -or $previous.revision -ne $revision){throw 'Expected the first Approaches verification'}
        $deadline=[datetime]::UtcNow.AddHours(24)
        do {
            if(Test-Path "$lab\stop-after-stage"){throw 'Cancelled queued work'}
            if([datetime]::UtcNow -gt $deadline){throw 'Approaches timeout'}
            try {$f=[IO.File]::Open("$lab\controller.lock",'Open','Read','None');$f.Dispose();break}
            catch [IO.IOException] { Start-Sleep -Seconds 15 }
        }while($true)
        $last=Get-Content "$dir\audit\central.json" -Raw|ConvertFrom-Json
        if(!$last.restart -or $last.directionalTests -ne 28 -or $null -eq $last.missingBlocks){throw 'Incomplete approach audit'}
        Save-CentralReview 'approaches'
        if($last.brokenGeometry.Count -or $last.asymmetricEdges -or $last.directionalPasses -ne 28){
            throw 'Inspect approach routing before expanding'
        }
    }
    Invoke-CentralPhase 'Generate' 'extension-build'
    Invoke-CentralPhase 'Verify' 'extension-restart'
    $last=Get-Content "$results\extension-restart.json" -Raw|ConvertFrom-Json
    if($last.missingBlocks -gt 0 -or $last.brokenGeometry.Count){
        Invoke-CentralPhase 'Restore' 'repair'
        Invoke-CentralPhase 'Verify' 'extension-recheck'
        $last=Get-Content "$results\extension-recheck.json" -Raw|ConvertFrom-Json
    }
    if($last.failures.Count -or $last.brokenGeometry.Count -or $last.asymmetricEdges -or
        $last.directionalPasses -ne 11398 -or $last.missingBlocks -ne 0){throw 'Review issues before staging a complete world'}
    'All extension checks passed'
}finally{$lock.Dispose()}
