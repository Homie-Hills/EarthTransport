param([switch]$Harbors,[switch]$HarborLab,[switch]$Snapshot,[switch]$Adaptive,[switch]$West,[switch]$Central,[switch]$Trial,[switch]$Baseline,[switch]$Full,[switch]$Test,[string]$Game = "$env:APPDATA\Vintagestory", [string]$Mods = "$PSScriptRoot\..\.work\mods",
      [switch]$Regional,[switch]$Baltic,[switch]$Precision,[switch]$Depot,[switch]$Europe,[switch]$Mapped,[ValidateSet('Fields','Motion','DepotCheck')][string]$ProbeName,[switch]$WorldPilot,[switch]$Terrain,[switch]$Automatic,[switch]$Highlands,[switch]$Clearance,[switch]$RetrySurvey,[switch]$Rejoin,[switch]$Survey,[switch]$Fit,[switch]$Critical,[switch]$Relief,[switch]$Capture,[switch]$Refinement,[switch]$Yards,[switch]$Spacing,[switch]$Origin,[switch]$ClearPath,[switch]$Approach,[switch]$Fallback,[switch]$MappedStops)
if($HarborLab){$Harbors=$true}
if($Harbors){$Snapshot=$true;$harborDir="$PSScriptRoot\..\harbors"}
if($Snapshot){
    if($Capture -or $Survey -or $Trial -or $Baseline){throw 'Use the snapshot only with the published pilot build.'}
    $MappedStops=$true
}
if($MappedStops){$Fallback=$true}
if($Fallback){$Approach=$true}
if($Approach){$ClearPath=$true}
if($ClearPath){$Origin=$true}
if($Origin){$Spacing=$true}
if($Spacing){$Yards=$true}
if($Yards){$Refinement=$true}
if($Capture){$Relief=$true;$Survey=$true}
if($Refinement){$Relief=$true}
if($Relief){$Critical=$true}
if($Critical){$Fit=$true}
if($Survey -or $Fit){$Rejoin=$true}
if($Rejoin){$RetrySurvey=$true}
if($RetrySurvey){$Clearance=$true}
if($Clearance){$Highlands=$true}
if($Highlands){$Automatic=$true}
if($Automatic){$Terrain=$true}
$ErrorActionPreference = 'Stop'
$work = "$PSScriptRoot\.work"
$dist = "$PSScriptRoot\dist"
$out = "$work\stage"
$payload = "$PSScriptRoot\data\latvia-revised.json"
if($Terrain){
    $WorldPilot=$true
    $Test=$true
    $pilotRoot="$PSScriptRoot\..\worldpilot"
}
if($WorldPilot){
    if(!$Test -or $Full -or $ProbeName){throw 'The pilot is an isolated 1:10 lab build. Use -Test.'}
    $Adaptive=$true
    $pilot="$PSScriptRoot\..\worldpilot\.work"
    if($Terrain){
        $variant=if($Automatic){'auto'}else{'terrain'}
        $pilot="$pilot\$variant"
        if($Snapshot){
            $pilot="$pilotRoot\.work\snapshot"
            if($Harbors){
                $pilot="$harborDir\.work"
                if(!$HarborLab){$pilot+="\preview"}
            }
            New-Item -ItemType Directory -Path $pilot -Force | Out-Null
            foreach($name in 'network.json','structures.json'){
                Copy-Item -LiteralPath "$pilotRoot\data\$name" -Destination $pilot -Force
            }
        }else{
            & "$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe" -B "$pilotRoot\merge.py" $variant
            if($LASTEXITCODE){throw 'Combined catalogue failed'}
        }
    }
}
if($Adaptive){
    $West=$true
    $adaptiveDir="$PSScriptRoot\..\adaptive"
}
if($West){
    $Central=$true
    $work="$PSScriptRoot\..\west\.work"
    if($Adaptive){$work="$adaptiveDir\.work"}
    if($WorldPilot){$work="$pilot\runtime"}
}
if($Central){$Europe=$true}
if($Europe){$Mapped=$true}
if($Mapped){$Depot=$true}
if($Depot){$Precision=$true}
if($Precision){$Baltic=$true}
if($Baltic){$Regional=$true}
if($Baseline){
    if($Trial){throw 'Select only one lab layout'}
    $out="$work\baseline-stage"
    $dist="$work\baseline"
    $payload="$PSScriptRoot\data\latvia.json"
}
if($Trial){
    $out="$work\trial-stage"
    $dist="$work\trial"
    $payload="$work\adjusted.json"
}
if($Regional){
    if($Baseline -or $Trial){throw 'Select one layout'}
    $regionalDir="$PSScriptRoot\..\regional"
    $out="$work\regional-stage"
    $dist="$regionalDir\dist"
    $payload="$regionalDir\data\network.json"
    if($Baltic){
        $balticDir="$PSScriptRoot\..\baltic"
        $out="$work\baltic-stage"
        if($Precision){
            $balticDir="$PSScriptRoot\..\precision"
            $out="$work\precision-stage"
        }
        $dist="$balticDir\dist"
        $payload="$balticDir\data\network.json"
        if($Depot){
            $balticDir="$PSScriptRoot\..\depot"
            $dist="$balticDir\dist"
            $out="$work\depot-stage"
            if($Mapped){
                $balticDir="$PSScriptRoot\..\complete"
                $out="$work\mapped-stage"
                $dist="$balticDir\dist"
                $payload="$balticDir\data\network.json"
            }
            if($Europe){
                $balticDir="$PSScriptRoot\..\europe"
                $out="$work\europe-stage"
                if($Central){
                    $balticDir="$PSScriptRoot\..\central"
                    $out="$work\central-stage"
                    if($West){$balticDir="$PSScriptRoot\..\west"}
                }
                $dist="$balticDir\dist"
                $payload="$balticDir\data\network.json"
            }
        }
    }
}
if($Adaptive){$dist="$adaptiveDir\dist"}
if($WorldPilot){$dist="$pilot\dist";$payload="$pilot\network.json"}
New-Item -ItemType Directory -Force -Path $out,$dist | Out-Null
$tfm = (Get-Content "$Game\Vintagestory.runtimeconfig.json" -Raw | ConvertFrom-Json).runtimeOptions.tfm
$runtime = dotnet --list-runtimes | ForEach-Object {
    if ($_ -match '^Microsoft.NETCore.App ([0-9.]+) \[(.*)\]$' -and $Matches[1].StartsWith($tfm.Substring(3)+'.')) {
        Join-Path $Matches[2] $Matches[1]
    }
} | Select-Object -Last 1
$csc = dotnet --list-sdks | ForEach-Object {
    if ($_ -match '^([0-9.]+) \[(.*)\]$') { Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll" }
} | Select-Object -Last 1
if (!$csc -or !$runtime) { throw "Need .NET SDK and $tfm runtime" }
$refs = @(Get-ChildItem $runtime -Filter 'System*.dll' | Where-Object Name -NotMatch '\.Native' | ForEach-Object { "/r:$($_.FullName)" })
$refs += 'VintagestoryAPI.dll','VintagestoryLib.dll','Lib\Newtonsoft.Json.dll','Lib\protobuf-net.dll','Lib\0Harmony.dll' | ForEach-Object { "/r:$Game\$_" }
foreach ($pair in @{'earth-2.2.1.zip'='EarthMap.dll'; 'rnrworldgen_0.42.0.zip'='rnrworldgen.dll'; 'vpairfields_0.2.12.zip'='vpairfields.dll'}.GetEnumerator()) {
    $archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path "$Mods\$($pair.Key)").Path)
    try {
        $dll = "$work\$($pair.Value)"
        [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry($pair.Value),$dll,$true)
        $refs += "/r:$dll"
    } finally { $archive.Dispose() }
}
$src = "$PSScriptRoot\src"
$files = (Get-ChildItem $src -Filter '*.cs').FullName
if($Regional){
    $files=@("$src\Guide.cs","$src\LatviaStructures.cs")
    $src="$regionalDir\src"
    $files+=(Get-ChildItem $src -Filter '*.cs').FullName
    if($Precision){$files+=@("$PSScriptRoot\..\precision\Yards.cs",'/define:PRECISION')}
    if($Depot){$files+=(Get-ChildItem "$PSScriptRoot\..\depot\src" -Filter '*.cs').FullName}
    if($Mapped){
        $facilities=if($WorldPilot -and !$Terrain){"$pilot\facilities.json"}else{"$balticDir\data\facilities.json"}
        $files+=@('/define:MAPPED',"/resource:$facilities,facilities.json")
    }
    if($Europe){$files+='/define:EUROPE'}
    if($West){$files+=@('/define:WEST',"$balticDir\Demand.cs")}
    if($Adaptive){
        $files+='/define:ADAPTIVE'
        if($Terrain){
            $files+=@('/define:WORLDPILOT',"$pilotRoot\Mountain.cs","$pilotRoot\Viaduct.cs")
            if($Survey){$files+=@('/define:SURVEY',"$pilotRoot\FieldCapture.cs")}
            if($MappedStops){$files+='/define:MAPPEDSTOPS'}
            if($Fallback){$files+='/define:FALLBACK'}
            if($Approach){$files+='/define:APPROACH'}
            if($ClearPath){$files+='/define:CLEARPATH'}
            if($Origin){$files+=@('/define:ORIGIN',"$pilotRoot\Vegetation.cs")}
            if($Spacing){$files+='/define:SPACING'}
            if($Yards){$files+='/define:YARDS'}
            if($Refinement){$files+='/define:REFINEMENT'}
            if($Relief){$files+=@('/define:RELIEF',"$pilotRoot\Relief.cs")}
            if($Critical){$files+='/define:CRITICAL'}
            if($Fit){$files+=@('/define:FIT',"$pilotRoot\Fit.cs","$pilotRoot\TunnelFit.cs","$pilotRoot\BridgeFit.cs")}
            if($Rejoin){$files+=@('/define:REJOIN',"$pilotRoot\Rejoin.cs")}
            if($RetrySurvey){$files+='/define:RETRYSURVEY'}
            if($Clearance){$files+='/define:CLEARANCE'}
            if($Highlands){$files+="$pilotRoot\Highlands.cs";$files+='/define:HIGHLANDS'}
            if($Automatic){$files+=@('/define:AUTOMATIC',"$pilotRoot\Coastal.cs")}
        }
        $files+=(Get-ChildItem "$adaptiveDir/*.cs").FullName
        foreach($asset in 'layout-25','layout-50','layout-100','structures'){
            if($WorldPilot){
                if($asset -eq 'structures'){$files+="/resource:$pilot\structures.json,structures.json"}
                continue
            }
            $files+="/resource:$adaptiveDir\data\$asset.json,$asset.json"
        }
    }
    if($Central){$files+=@('/define:CENTRAL',"/resource:$balticDir\data\surveys.json,central-surveys.json")}
    $archive=[IO.Compression.ZipFile]::OpenRead((Resolve-Path "$Mods\rustandrailroads_3.2.0.zip").Path)
    try {
        [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry("rustandrailroads2.dll"),"$work\rustandrailroads2.dll",$true)
        $refs+="/r:$work\rustandrailroads2.dll"
    } finally { $archive.Dispose() }
}
if($Harbors){
    $refs+="/r:$Game\Mods\VSSurvivalMod.dll"
    $files+=@('/define:HARBORS',"/resource:$harborDir\data\ports.json,ports.json","/resource:$harborDir\data\industry\industry.json,industry.json","/resource:$harborDir\data\baltic\ports.json,baltic-ports.json","/resource:$harborDir\data\baltic\industry.json,baltic-industry.json","/resource:$harborDir\data\world\ports.json,world-ports.json","/resource:$harborDir\data\world\industry.json,world-industry.json")
    $files+=(Get-ChildItem "$harborDir\src" -Filter '*.cs').FullName
    if($HarborLab){$files+='/define:HARBORLAB'}
}
dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$out\EarthTransport.dll" "/resource:$payload,latvia.json" $refs $files
if ($LASTEXITCODE) { throw 'Build failed' }
Copy-Item "$src\*.json" $out -Force
Copy-Item "$src\assets" -Destination $out -Recurse -Force
if($Baltic){
    if($Adaptive){$balticDir=$adaptiveDir}
    Copy-Item "$balticDir\modinfo.json" $out -Force
    Copy-Item "$balticDir\worldconfig-en.json" "$out\assets\game\lang" -Force
}
if($WorldPilot){
    $info=Get-Content "$out/modinfo.json" -Raw|ConvertFrom-Json
    $info.name='Earth Transport private 1:10 regression fixture'
    $info.description='Test only. Five regional extracts, no European network.'
    $info.version='0.11.0-pilot'
    if($Terrain){
        $info.name='Earth Transport · 1:10 terrain preview'
        $info.description='Fresh 1:10 test worlds only. European network and five pilot extracts.'
        $info.version='0.11.1-terrain'
        if($Automatic){
            $info.name='Earth Transport · Automatic terrain trials'
            $info.description='International 1:10 test catalogue. Use a fresh world.'
            $info.version=if($Capture){'0.11.12-capture'}elseif($MappedStops){'0.11.20-stops'}elseif($Fallback){'0.11.19-fallback'}elseif($Approach){'0.11.18-approach'}elseif($ClearPath){'0.11.17-clearpath'}elseif($Origin){'0.11.16-origin'}elseif($Spacing){'0.11.15-spacing'}elseif($Yards){'0.11.14-yards'}elseif($Refinement){'0.11.13-pass'}elseif($Relief){'0.11.11-relief'}elseif($Critical){'0.11.10-crossings'}elseif($Fit){'0.11.9-fit'}elseif($Survey){'0.11.8-sampling'}elseif($Rejoin){'0.11.7-columns'}elseif($RetrySurvey){'0.11.5-survey'}elseif($Clearance){'0.11.4-clearance'}elseif($Highlands){'0.11.3-highlands'}else{'0.11.2-auto'}
        }
    }
    if($Harbors){
        $info.version='0.13.0'
        $info.name='Earth Transport · World harbors'
        $info.description='Experimental harbors for fresh Earth 1:10 worlds.'
        if($HarborLab){$info.name+=' (lab only)'}
    }
    $info|ConvertTo-Json -Depth 8|Set-Content "$out/modinfo.json"
}
$version = (Get-Content "$out\modinfo.json" -Raw | ConvertFrom-Json).version
$zip = "$dist\earthtransport_$version.zip"
Compress-Archive -LiteralPath "$out\EarthTransport.dll","$out\modinfo.json","$out\worldconfig.json","$out\assets" -DestinationPath $zip -Force
Write-Output "Built $zip"


if($Test -or $Full -or $ProbeName){
    $flavor=if($Full){"FullCheck"}else{"LVCheck"}
    $probeSrc="$PSScriptRoot\tests\$flavor.cs"
    if($West -and $Test -and !$Full){$probeSrc="$PSScriptRoot\..\west\tests\DemandProbe.cs"}
    if($ProbeName){$flavor=$ProbeName;$probeSrc="$PSScriptRoot\..\regional\tests\$ProbeName.cs"}
    if($Depot -and $ProbeName -eq 'DepotCheck'){$probeSrc="$PSScriptRoot\..\depot\tests\DepotCheck.cs"}
    if($Regional -and $Full){$probeSrc=@($probeSrc,"$regionalDir\tests\RegionalProbe.cs",'/define:REGIONAL')}
    if($Baltic -and $Full){$probeSrc+='/define:BALTIC'}
    if($Precision -and $Full){$probeSrc+='/define:PRECISION'}
    if($Mapped -and $Full){$probeSrc+='/define:MAPPED'}
    if($Europe -and $Full){$probeSrc+='/define:EUROPE'}
    if($Central -and $Full){$probeSrc+=@('/define:CENTRAL',"$PSScriptRoot\..\central\Approach.cs","$PSScriptRoot\..\central\BatchTuning.cs")}
    $probe="$work\$flavor"
    New-Item -ItemType Directory -Force -Path $probe|Out-Null
    Copy-Item "$PSScriptRoot\tests\modinfo.json" $probe -Force
    if(!$Regional){
        $archive=[IO.Compression.ZipFile]::OpenRead((Resolve-Path "$Mods\rustandrailroads_3.2.0.zip").Path)
        try {
            [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry("rustandrailroads2.dll"),"$work\rustandrailroads2.dll",$true)
            $refs+="/r:$work\rustandrailroads2.dll"
        } finally { $archive.Dispose() }
    }
    dotnet $csc /nologo /nowarn:1701 /nostdlib /target:library /optimize+ /deterministic "/out:$probe\LVCheck.dll" "/r:$out\EarthTransport.dll" $refs $probeSrc
    if ($LASTEXITCODE) { throw 'Test probe compilation failed' }
}



