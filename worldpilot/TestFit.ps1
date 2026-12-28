#Requires -Version 7
param([ValidateSet('survey','crossings','controls','alternate','cut','cutcontrol','grades','decks','relief','approaches','shortruns','collect','passes','valleys','coast','yard','shore','terminals')][string]$Panel,
      [Parameter(Mandatory)][ValidatePattern('^WestTerrainLocalAuto(Fit|Survey)[A-Za-z0-9]+$')][string]$Profile,
      [switch]$WithReferences,[switch]$DriveOnly,[switch]$SkipDrive,[ValidatePattern('^RailTerrainLocalAuto(Fit|Survey)[A-Za-z0-9]+$')][string]$Drive)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
if(!$Drive){$Drive=$Profile -replace '^West','Rail'}
if((& "$PSScriptRoot/Version.ps1" $Drive) -ne (& "$PSScriptRoot/Version.ps1" $Profile)){throw 'Use matching versions'}
function Read-FitRequests([string]$Name){
    (Get-Content "$PSScriptRoot/results/$Name.json" -Raw|ConvertFrom-Json).requests|Where-Object {$_ -like '* > *'}
}
$requests=switch($Panel){
    'terminals' { @(Read-FitRequests WestTerrainLocalAutoFitM)[8,9,10] }
    'shore' { @(Read-FitRequests WestTerrainLocalAutoFitM)[9,10] }
    'survey' { @("Phuzamoya > SZ · C15","EC · C84 > EC · C85","Ախթալա > AM · C31","Selja > TN · C472","PA · C19 > Estación de Pasajeros de Corozal","Weherahena > Kekanadura","Balana > Kadugannawa","US-RI · C6 > Providence","EC · C79 > Hoja Blanca","元朗 Yuen Long > HK · C9") }
    {$_ -in 'cut','grades','decks','relief','approaches','shortruns','collect','passes','valleys','coast','yard'} {
        $catalog=(Get-Content "$PSScriptRoot/results/fit-connectivity.json" -Raw|ConvertFrom-Json).internationalCutEdgesWithSpans
        $edges=switch($Panel){
            'yard' {26035}
            'cut' {25221,24591,24997,26188,26147,26152,26336,26176,25718,24808}
            'grades' {25867,25889,25928,25931,25971,26175,26185,26186,26391,26452}
            'passes' {26152,24420,25889,26452,26035,26188,25035,24808,25954}
            'valleys' {25867,25928,25931,25971,26175,26185,26186,26391,25057}
            'coast' {25045,26374,24505,25819,24268,25056,25657,25221,24591,24997,26147,26336,26176,25718}
            'collect' {26152,24420,25889,26452}
            'approaches' {25867,25928,25931,25971,26175,26185,26186,26391,25057}
            'shortruns' {25221,24591,24997,26147,26336,26176,25718}
            'relief' {26152,25889,26452,26188,25035,24808,24420}
            'decks' {24420,25045,26035,26374,24505,25954,25819,24268,25056,25657}
        }
        foreach($edge in $edges){
            $item=@($catalog|Where-Object index -eq $edge)
            if($item.Count -ne 1){throw "Invalid cut edge $edge"}
            $item[0].stations -join ' > '
        }
        if($Panel -eq 'valleys'){
            @("Mettlach > Besseringen (Saar)","Hojsova Stráž-Brčálník > Špičák","Hämerten > Schönhausen (Elbe)","Bartnica > Świerki Dolne")
        }
    }
    'cutcontrol' {
        Read-FitRequests WestTerrainLocalAutoFitL
        @("Mettlach > Besseringen (Saar)","Hojsova Stráž-Brčálník > Špičák","Hämerten > Schönhausen (Elbe)","Bartnica > Świerki Dolne")
    }
    'crossings' {Read-FitRequests WestTerrainLocalAutoSurveyK}
    'controls' {
        Read-FitRequests WestTerrainAutoA|Where-Object {$_ -notlike '*Yuen Long*'}
        Read-FitRequests WestTerrainAutoHighClearF
    }
    'alternate' {Read-FitRequests WestTerrainAutoHighD}
}
if($WithReferences){
    $l=@(Read-FitRequests WestTerrainLocalAutoFitL)
    $m=@(Read-FitRequests WestTerrainLocalAutoFitM)
    $requests+=switch($Panel){
        'alternate' {
            $catalog=(Get-Content "$PSScriptRoot/results/fit-connectivity.json" -Raw|ConvertFrom-Json).internationalCutEdgesWithSpans
            foreach($edge in 26152,26035,26188,25035){
                $item=@($catalog|Where-Object index -eq $edge)
                if($item.Count -ne 1){throw "Invalid cut edge $edge"}
                $item[0].stations -join ' > '
            }
        }
        'passes' { $l[0,1,3,4,5,7,8,9] }
        'valleys' { $l[6];$m[5,6,7] }
        'coast' { $m[0,8,9,10] }
        default {throw 'Choose passes, valleys, coast or alternate with references'}
    }
    if(@($requests|Sort-Object -Unique).Count -ne $requests.Count){throw 'Duplicate requests'}
}
if(!$DriveOnly){
    if($Panel -eq 'alternate'){
        $folder="$env:LOCALAPPDATA/EarthTransport/ScaleLab/VintageStoryLab/$Profile"
        if(Test-Path $folder){throw 'Use a new profile'}
        & "$root/adaptive/Smoke.ps1" -Scale 10 -Profile $Profile -Terrain -Prepare
        $s=Get-Content "$folder/session.json" -Raw|ConvertFrom-Json
        $cfg="$folder/$($s.world)/serverconfig.json"
        $json=Get-Content $cfg -Raw|ConvertFrom-Json -AsHashtable
        $json.WorldConfig.Seed='825293'
        $json|ConvertTo-Json -Depth 50|Set-Content $cfg
    }
    & "$root/adaptive/Smoke.ps1" -Scale 10 -Profile $Profile -Terrain -Requests $requests
}
& $py -B "$PSScriptRoot/regression.py" $Profile
if($LASTEXITCODE){throw 'Placement or direct routing failed'}
$record=Get-Content "$PSScriptRoot/results/$Profile.json" -Raw|ConvertFrom-Json
$seed=if($Panel -eq 'alternate'){825293}else{715191}
if($seed -ne $record.seed -or ($requests -join '/') -ne ($record.requests -join '/')){throw 'Panel mismatch'}
if($SkipDrive){return}
& "$root/drive/Prepare.ps1" -Source $Profile -Profile $Drive
$local=$env:LOCALAPPDATA
$tmp=$env:TEMP
$prev=$env:TMP
try {
    & "$root/drive/Run.ps1" -Terrain -Profile $Drive -Tests @($record.nodeOffsets.from)
}finally{$env:LOCALAPPDATA=$local;$env:TEMP=$tmp;$env:TMP=$prev}
& $py -B "$PSScriptRoot/verify_drive.py" $Profile $Drive
if($LASTEXITCODE){throw 'Check motion evidence'}
