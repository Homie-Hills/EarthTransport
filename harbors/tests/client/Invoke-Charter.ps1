#Requires -Version 7
# Disposable single-player VS Lab only. Successful trials leave the new ship moored.
param(
    [Parameter(Mandatory)][string]$Profile,
    [Parameter(Mandatory)]$Dock,
    [string]$LabDirectory="$PSScriptRoot/../../.work/harborcam",
    [ValidateRange(0,9)][int]$Slot=0,
    [ValidateRange(5,180)][int]$Timeout=60
)
$ErrorActionPreference='Stop'
$lab=(Resolve-Path -LiteralPath "$LabDirectory/Lab.ps1").Path
if(!$lab.StartsWith([IO.Path]::GetFullPath("$PSScriptRoot/../../.work/"),[StringComparison]::OrdinalIgnoreCase) -or
   !(Test-Path -LiteralPath "$LabDirectory/bridge/Charter.cs")){throw 'Stage the private bridge before starting the client.'}
function Invoke-ClientLab($Body,$Side='client'){
    & $lab call $Body -Side $Side -Profile $Profile -Timeout $Timeout -Raw
}
function Wait-Observation([string]$Description,[scriptblock]$Condition){
    $deadline=[datetime]::UtcNow.AddSeconds($Timeout)
    do {
        Start-Sleep -Milliseconds 200
        if(& $Condition){return}
    }while([datetime]::UtcNow -lt $deadline)
    throw "Timed out waiting for $Description."
}
function Set-TestMode($Mode){
    [void](Invoke-ClientLab @{op='chat';text="/gamemode $Mode"})
    Wait-Observation $Mode { (Invoke-ClientLab state).mode -eq $Mode -and (Invoke-ClientLab state server).mode -eq $Mode }
}
function Get-Caravels($Side){
    (Invoke-ClientLab @{op='entities';code='ships:caravel';radius=28} $Side) | ForEach-Object {
        foreach($e in $_){if($e.alive){$e}}
    }
}
function Get-ShipOffset($Entity){
    [Math]::Sqrt([Math]::Pow($Entity.x-$shipX,2)+[Math]::Pow($Entity.z-$shipZ,2))
}
function Test-AtMarker($State){
    [Math]::Abs($State.player.x-$x) -lt .1 -and [Math]::Abs($State.player.z-$z) -lt .1 -and
    [Math]::Abs($State.player.y-$y) -lt .1
}
$dx=[int]$Dock.dx
$dz=[int]$Dock.dz
if($dx*$dx+$dz*$dz -ne 1 -or $Dock.length -lt 30){throw 'Expected a surveyed cardinal berth.'}
$x=$Dock.x+.5-12*$dx+$dz
$z=$Dock.z+.5-12*$dz-$dx
$y=$Dock.y+1
$shipX=$x-7.3*$dz
$shipZ=$z+7.3*$dx
$charter='ships:shipdeed-caravel'
$start=Invoke-ClientLab state
if(!$start.ready -or $start.paused -or $start.cursor -or $start.inputs.Count){throw 'Need a ready, unpaused lab with empty cursor and no held input.'}
Set-TestMode spectator
try {
    [void](Invoke-ClientLab @{op='teleport';x=$x;y=$y;z=$z} server)
    Wait-Observation 'player and birch marker' {
        if(!(Test-AtMarker (Invoke-ClientLab state)) -or !(Test-AtMarker (Invoke-ClientLab state server))){return $false}
        foreach($side in 'server','client'){
            try{$code=(Invoke-ClientLab @{op='block';x=$x;y=$Dock.y;z=$z} $side).code}
            catch{if($_.Exception.Message -match 'not loaded|unloaded'){return $false};throw}
            if($code -notlike 'game:planks-birch-*'){return $false}
        }
        return $true
    }
    Set-TestMode survival
    [void](Invoke-ClientLab @{op='select';slot=$Slot})
    Wait-Observation 'selected slot' { (Invoke-ClientLab state).selected -eq $Slot -and (Invoke-ClientLab state server).selected -eq $Slot }
    $held=(Invoke-ClientLab state server).held
    if($held -and $held.code -ne $charter){throw "Lab slot $Slot occupied. Choose an empty slot."}
    if(!$held){[void](Invoke-ClientLab @{op='give';code=$charter;slot=$Slot} server)}
    Wait-Observation 'charter replication' {
        foreach($side in 'server','client'){
            $state=Invoke-ClientLab state $side
            if($state.cursor){throw 'Cursor occupied before interaction.'}
            if($state.held.code -ne $charter -or $state.held.count -ne 1){return $false}
        }
        return $true
    }
    [void](Invoke-ClientLab @{op='look';yaw=[Math]::Atan2(-$dz,$dx);pitch=4.10})
    Wait-Observation 'server heading' {
        $state=Invoke-ClientLab state server
        (Test-AtMarker $state) -and ($dx*[Math]::Cos($state.player.yaw)-$dz*[Math]::Sin($state.player.yaw)) -gt .99999
    }
    $before=@(Get-Caravels server)
    if($before | Where-Object {(Get-ShipOffset $_) -lt 6}){throw "Occupied berth $($Dock.id)"}
    [void](Invoke-ClientLab charter)
    Start-Sleep -Milliseconds 2450
    Wait-Observation 'released input and consumed charter' {
        foreach($side in 'server','client'){
            $state=Invoke-ClientLab state $side
            if($state.cursor){throw 'Cursor picked up an item during the trial.'}
            if($state.held -or $state.inputs -contains 'charter'){return $false}
        }
        return $true
    }
    $new=@(Get-Caravels server | Where-Object {$before.id -notcontains $_.id})
    if($new.Count -ne 1){throw "Expected exactly one new server caravel, found $($new.Count)."}
    $offset=Get-ShipOffset $new[0]
    if($offset -gt .25){throw "Caravel missed berth by $offset blocks."}
    Wait-Observation 'same caravel on the client' { @(Get-Caravels client).id -contains $new[0].id }
    [pscustomobject]@{id=$Dock.id;status='passed';input='InWorldMouseButton.Right';holdMs=2200;
        marker=$true;consumed=$true;emptyCursor=$true;newServerShip=$true;replicated=$true;
        offset=[Math]::Round($offset,4)}
}finally{
    [void](Invoke-ClientLab release)
    Set-TestMode spectator
}
