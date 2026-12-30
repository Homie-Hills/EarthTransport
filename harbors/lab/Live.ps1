#Requires -Version 7
# Dedicated VS-Lab profile. Only Earth map cache data is reused.
param(
    [Parameter(Mandatory)][ValidatePattern('^Dock[A-Za-z0-9]{1,30}$')][string]$Profile,
    [ValidateSet('start','stop','status','ready','call')][string]$Action='start',
    [string]$Ports,
    [string]$Seed='715191',
    [string]$Patch="$PSScriptRoot\..\.work\dist\earthtransport_0.12.3.zip",
    [switch]$ShipProbe,
    [string]$ExtraProbe,
    [switch]$Controls,
    [switch]$Restart,
    [string]$Request='state',
    [string]$Base='D:\VintageModding\EarthTransport\HarborLab',
    [string]$Game="$env:APPDATA\Vintagestory",
    [string]$Mods="$env:APPDATA\VintagestoryData\Mods",
    [string]$Cache
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot\..\..").Path
$original="$project\..\VS-Lab"
$folder="$Base\VintageStoryLab\$Profile"
$lab="$folder\tools\Lab.ps1"
$originalEnv=@{}
foreach($k in 'TEMP','TMP','LOCALAPPDATA','ET_HARBOR_LAB'){$originalEnv[$k]=[Environment]::GetEnvironmentVariable($k)}
try{
    if($Action -eq 'start' -and !$Restart){
        if(Test-Path $folder){throw 'Use an unused Dock profile or -Restart.'}
        if(([IO.DriveInfo]::new([IO.Path]::GetPathRoot($Base))).AvailableFreeSpace -lt 15GB){throw 'Need 15 GiB free.'}
        $exe="$Game\VintagestoryServer.exe"
        if((Get-Item $exe).VersionInfo.FileVersion -ne '1.22.8'){throw 'Expected game version 1.22.8'}
        $slug=[guid]::NewGuid().ToString('N')
        $dir="$folder\$slug"
        New-Item -ItemType Directory -Path "$folder\tools","$dir\ModData","$dir\Temp" | Out-Null
        foreach($tool in 'bridge','Lab.ps1','Scenario.ps1','Build.ps1'){
            Copy-Item -LiteralPath "$original\$tool" -Destination "$folder\tools" -Recurse
        }
        $env:TEMP=$env:TMP="$dir\Temp"
        $proc=Start-Process -FilePath $exe -WorkingDirectory $Game -ArgumentList ('--dataPath "'+$dir+'" --genconfig') -WindowStyle Hidden -Wait -PassThru
        if($proc.ExitCode){throw "Could not generate dedicated config ($($proc.ExitCode))."}
        $cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json -AsHashtable
        $cfg.Ip='127.0.0.1'
        $cfg.AdvertiseServer=$cfg.Upnp=$false
        $cfg.ModPaths=@('Mods',"$dir\Mods")
        $preset=Get-Content "$project\latvia\Latvia-WorldConfig.json" -Raw|ConvertFrom-Json -AsHashtable
        foreach($k in $preset.Keys){$cfg.WorldConfig[$k]=$preset[$k]}
        $cfg.WorldConfig.WorldName="Latvia harbors 1:10 $Profile"
        $cfg.WorldConfig.Seed=$Seed
        $cfg.MapSizeZ=2003968
        $cfg.MapSizeX=2*$cfg.MapSizeZ+32768
        $cfg.MapSizeY=$preset.MapSizeY
        $cfg.WorldConfig.WorldConfiguration.worldWidth=[string]$cfg.MapSizeX
        $cfg.WorldConfig.WorldConfiguration.worldLength=[string]$cfg.MapSizeZ
        $cfg | ConvertTo-Json -Depth 50 | Set-Content "$dir\serverconfig.json"
        @{MaxWorldgenThreads=1;CompressedChunkTTL=120000;UncompressedChunkTTL=30000}|ConvertTo-Json|Set-Content "$dir\servermagicnumbers.json"
        if($Cache){Copy-Item -LiteralPath $Cache -Destination "$dir\ModData\earth" -Recurse}
        @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content "$folder\session.json"
    }
    $session=Get-Content "$folder\session.json" -Raw|ConvertFrom-Json
    if($session.world -notmatch '^[a-f0-9]{32}$'){throw 'Unknown world.'}
    $dir="$folder\$($session.world)"
    $env:LOCALAPPDATA=$Base
    $env:TEMP=$env:TMP="$dir\Temp"
    $proc=Get-Process -Id $session.pid -ErrorAction SilentlyContinue
    $active=$proc -and $proc.ProcessName -eq 'VintagestoryServer' -and
        $proc.StartTime.ToUniversalTime().Ticks.ToString() -eq $session.ticks
    if($Action -ne 'start'){
        try{& $lab $Action -Profile $Profile -Request $Request -Timeout 60}
        catch{
            # VS-Lab normally waits 20 s. A large map can take longer to flush.
            if($Action -ne 'stop' -or !$active -or !$proc.WaitForExit(150000) -or
                (Test-Path "$dir\Saves\default.vcdbs-wal")){throw}
        }
        return
    }
    if($active){throw 'Stop the dedicated lab server before staging a restart.'}
    $cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
    if($cfg.WorldConfig.SaveFileLocation -ne "$dir\Saves\default.vcdbs" -or
        $cfg.WorldConfig.WorldConfiguration.earthWorldSize -ne '10' -or
        !$cfg.WorldConfig.WorldConfiguration.earthTransportLatvia -or $cfg.Ip -ne '127.0.0.1'){throw 'Not an isolated harbor profile.'}
    $packs=@(foreach($pin in (Get-Content "$project\versions.json" -Raw|ConvertFrom-Json)){
        $archive="$Mods\$($pin.File)"
        if((Get-FileHash $archive).Hash -ne $pin.Hash){throw "Mismatch $archive"}
        $archive
    })
    $ships="$PSScriptRoot\..\ships\.work"
    $packs+=$Patch, "$ships\ships-0.1.7.zip", "$ships\sea-0.6.4.zip"
    if($ShipProbe){$packs+="$ships\etshipprobe_0.1.0.zip"}
    if($ExtraProbe){$packs+=$ExtraProbe}
    foreach($p in $packs){if(!(Test-Path -LiteralPath $p)){throw "Missing $p"}}
    if($Controls){
        & "$PSScriptRoot\BuildChecks.ps1" -Patch $Patch -Game $Game -Mods $Mods -Work "$dir\checks"
        $packs+="$dir\checks\LVCheck"
        [void][IO.Directory]::CreateDirectory("$dir\DemandTest")
        'Mettlach > Besseringen (Saar)','EVRA' | Set-Content "$dir\DemandTest\requests.txt"
    }
    if($Restart){
        if(!(Test-Path "$dir\Saves\default.vcdbs") -or (Test-Path "$dir\Saves\default.vcdbs-wal")){
            throw 'Only a cleanly stopped harbor save can be restarted.'
        }
        $capture=[IO.Directory]::CreateDirectory("$dir\previous-reports-$([Guid]::NewGuid().ToString('N'))")
        Copy-Item -LiteralPath "$dir\Logs\server-main.log" -Destination $capture.FullName
        $prior=Get-ChildItem -LiteralPath "$dir\Mods" -File -Filter 'earthtransport_*.zip'
        (Get-FileHash -LiteralPath $prior.FullName).Hash | Set-Content "$($capture.FullName)\patch-sha256.txt"
        foreach($report in 'DemandTest\result.json','HarborProbe\ports.json','HarborProbe\ships.json','HarborProbe\saved.json','HarborProbe\restored.json'){
            if(Test-Path "$dir\$report"){Move-Item -LiteralPath "$dir\$report" -Destination $capture.FullName}
        }
    }
    $env:ET_HARBOR_LAB=$Ports
    & $lab start -Game $Game -Profile $Profile -Headless -Style preset-surviveandbuild -Mod $packs -NoWait
}finally{
    foreach($k in $originalEnv.Keys){[Environment]::SetEnvironmentVariable($k,$originalEnv[$k])}
}
