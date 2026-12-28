# Rebuild 0.10.0

From EarthTransport with PowerShell 7, use the pinned game, mod archives and Python environment in the [Central build guide](../central/Build.md). For the supplied data just run `./latvia/Build.ps1 -West`. Its binaries go to `west/.work` and `west/dist`. The Poland campaign continues to use the separate 0.9 build.

## Source and graph jobs

Keep the 0.8 pilot and 0.9 ID inventory intact. Use the unchanged OurAirports snapshots and the 2026-12-26 OSM extracts. Prepare the compact PL, CZ and SK files via [central/source.py](../central/source.py) and Germany via [the national extractor](germany/README.md). The OSM data in the four compact PBFs also drive bulk depot screening.

```powershell
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$env:PYTHONUTF8='1'
$lv="$env:LOCALAPPDATA/EarthTransport/BuildLV"
$py="$lv/env/Scripts/python.exe"
$cache="$lv/west-cache"
$source='D:/VintageModding/EarthTransport/central'
New-Item -ItemType Directory -Force -Path $cache,west/results | Out-Null
& $py -B central/source.py $source PL CZ SK
foreach ($tag in 'PL','CZ','SK') {
    Copy-Item "$source/$tag.json","$source/$tag-transport.osm.pbf" -Destination $cache
}
& $py -B west/germany/prepare.py
```

The four `extract.py` jobs have independent outputs. They may run in parallel with sufficient RAM. Only load local pickle files produced by those jobs. The boundary jobs consume the national extracts and rebuild shared strips. Run the join once the inputs have finished. The join reads the 0.9 ID inventory, preserves the existing 0.8 baseline and writes the new layout. Keep `west/data/surveys.json` for game and atlas builds. The larger layout requires a new save.

```powershell
foreach ($tag in 'CZ','DE','SK','PL') {
    & $py -B west/extract.py $tag
}
& $py -B west/frontiers.py PLCZ PLSK CZSK PLDE CZDE
& $py -B west/join.py
& $py -B west/audit.py
& $py -B west/cz/check.py --output west/cz/summary.json
& $py -B west/sk/audit.py --network west/data/network.json
& $py -B west/atlas_west.py
& "$env:LOCALAPPDATA/Python/pythoncore-3.14-64/python.exe" -B west/tests/atlas_check.py
./latvia/Build.ps1 -West -Test
& $py -B west/tests/network.py
```

## Headless game check

The test build includes a separate probe in `west/.work/LVCheck`. The ZIP excludes that probe. The test runner copies Earth data and the world configuration from the isolated EuropePilot lab and creates a fresh local 1:10 save on D:. It uses the actual server command parser, queries both directions, then reads saved rail blocks during a separate restart before command replay. It does not test a human driving or flying. Choose an unused profile name for another run.

```powershell
$profile='WestDemand02'
./west/Smoke.ps1 -Profile $profile -Requests 'Falkensee > Seegefeld','Zeleneč > Mstětice','Rovinka > Miloslavov','LZPP'
& $py -B west/tests/measure.py $profile
./west/Smoke.ps1 -Profile $profile -Restart
& $py -B west/tests/measure.py $profile --restart
```

Review the command transcripts, on-disk node count and measured centerline samples in `west/results`. The sample routine follows the recorded interior rail nodes at intervals of at most four blocks. It excludes yards and portal approaches. The full offline catalogue audit checks the source guides separately.
