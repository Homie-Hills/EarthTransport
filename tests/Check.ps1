param([switch]$Inactive,[switch]$Restore,[int]$Timeout=400)
$ErrorActionPreference='Stop'
$profile=if($Inactive){'EarthTransportOff'}else{'EarthTransportRiga'}
$root="$env:LOCALAPPDATA\VintageStoryLab\$profile"
$session=Get-Content "$root\session.json" -Raw | ConvertFrom-Json
$dir=Join-Path $root $session.world
$deadline=[datetime]::UtcNow.AddSeconds($Timeout)
do {
    $file=Get-Item "$dir\Logs\server-main.log" -ErrorAction SilentlyContinue
    if(!$file -or $file.LastWriteTimeUtc.Ticks -lt [long]$session.ticks){ Start-Sleep -Milliseconds 500; continue }
    $log=Get-Content $file.FullName -Raw
    if($log -match '\[(Error|Fatal)\]|\[PilotCheck\] FAIL'){ throw "Check failed. See $dir\Logs" }
    if($Inactive){
        if($log -match '\[EarthTransport\] Plan RIX'){throw 'Inactive profile unexpectedly enrolled'}
        if($log -match 'selected=False, enrolled=False' -and $log -match '\[rnrworldgen\] ready:'){
            'PASS. Native generators started with the pilot off.'
            return
        }
    } elseif($log -match '\[PilotCheck\] PASS') {
        if($Restore -and ($log -notmatch '\[EarthTransport\] Restored' -or $log -match '\[EarthTransport\] Queued')){throw 'Restore used the build queue'}
        if(!$Restore -and $log -notmatch 'Pilot complete'){Start-Sleep -Seconds 1;continue}
        Get-Content "$dir\Logs\server-main.log"|Where-Object {$_ -match '\[PilotCheck\]|\[EarthTransport\] (Plan|Pilot complete|Restored)'}
        return
    }
    if(!(Get-Process -Id $session.pid -ErrorAction SilentlyContinue)){throw 'Server exited'}
    Start-Sleep -Seconds 2
} while ([datetime]::UtcNow -lt $deadline)
throw 'Test timed out'

