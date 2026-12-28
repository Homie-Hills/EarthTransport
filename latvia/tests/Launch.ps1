param([switch]$Resume,[switch]$Inactive)
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot
$lab="$project\..\..\VS-Lab\Lab.ps1"
$profile=if($Inactive){'EarthTransportLVOff'}else{'EarthTransportLV4'}
$root="$env:LOCALAPPDATA\VintageStoryLab\$profile"
$meta="$root\session.json"
if(Test-Path $meta){ & $lab stop -Profile $profile }
if(!$Resume){
    $slug=[guid]::NewGuid().ToString('N')
    $dir="$root\$slug"
    New-Item -ItemType Directory -Force -Path "$dir\ModData" |Out-Null
    & "$env:APPDATA\Vintagestory\VintagestoryServer.exe" --dataPath $dir --genconfig | Out-Null
    $cfg=Get-Content "$dir\serverconfig.json" -Raw|ConvertFrom-Json
    $cfg.Ip='127.0.0.1'
    $cfg.Upnp=$false
    $cfg.AdvertiseServer=$false
    $world=Get-Content "$project\Latvia-WorldConfig.json" -Raw|ConvertFrom-Json
    foreach($property in $world.PSObject.Properties){ $cfg.WorldConfig | Add-Member $property.Name $property.Value -Force }
    $cfg.WorldConfig.WorldConfiguration.earthTransportLatvia = !$Inactive
    $cfg.WorldConfig.WorldName="Latvia 1-10 | Earth Transport"

    $cfg|ConvertTo-Json -Depth 40|Set-Content "$dir\serverconfig.json"
    $cache="$env:LOCALAPPDATA\EarthTransport\Riga-0.1.0\ModData\earth"
    if(Test-Path $cache){ Copy-Item -LiteralPath $cache -Destination "$dir\ModData\earth" -Recurse }
    # Lab stages mods under the selected slug. The prepared serverconfig selects Earth.
    @{pid=2147483647;ticks='0';world=$slug;mode='server';style='preset-surviveandbuild'}|ConvertTo-Json|Set-Content $meta
}
$version=(Get-Content "$project\src\modinfo.json" -Raw|ConvertFrom-Json).version
$mods=@((Get-ChildItem "$project\..\.work\mods\*.zip").FullName) + "$project\dist\earthtransport_$version.zip"
if(!$Inactive){ $mods += "$project\.work\lvcheck" }
& $lab start -Headless -Style preset-surviveandbuild -Profile $profile -Mod $mods -NoWait







