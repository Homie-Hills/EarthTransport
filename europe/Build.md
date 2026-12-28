# Northeast Poland pilot · 0.8.0

## Scope and rail selection

This pilot extends [BalticComplete 0.7.1](../complete/Build.md) along one corridor in Podlaskie. The [offline catalogue report](results/catalog.json) counts 27 new named rail sites, 22 intermediate sites, 49 sections and two airfields. The combined plan has 546 named sites, 1,254 sections and 162 airfields. These are catalogue counts. Placement and routing require separate server checks.

[corridor.py](corridor.py) reuses the Lithuanian border point `LT/w346373335`. The sole new crossing leads to Trakiszki. The compiler follows a weighted shortest path to Białystok, penalising service tracks. At Suwałki and Papiernia the incoming and outgoing tracks nearly overlap. Each station sits on a short spur off a three-way junction marked **· J**. The compiler splits long traces, assigns directional exits and preserves Baltic IDs, links and airfield cells. Keep [ids.json](data/ids.json) when rebuilding.

The [catalogue test](tests/catalog.py) checks source references, station order, the crossing, junctions, spacing and unique exits. Each new planned trace must stay within ten projected blocks of its source ways. The source includes 96 ways tagged 1,435 mm and seven tagged 1,520 mm. The game simplifies parallel tracks and gauge differences. The trace check measures the plan, so actual terrain offsets can be larger.

Airfield selection keeps eligible sites inside Podlaskie within 1,000 projected blocks of the route. The two matches are Suwałki (EPSU) and Białystok-Krywlany (EPBK). The [bulk depot scan](../complete/Build.md#recreate-the-facility-selection) adds one Polish candidate. OpenStreetMap way `w220673720` marks a turntable 819 m from the Białystok station point. Installation depends on the in-game survey.

## Rebuild

From EarthTransport in PowerShell 7, run `./latvia/Build.ps1 -Europe` to package the checked-in [network](data/network.json) and [facility list](data/facilities.json). Use Vintage Story 1.22.8, the matching .NET runtime and SDK, and the [pinned dependency archives](../versions.json) in `.work/mods`.

To regenerate the data first, use the [Baltic source cache](../baltic/Build.md#from-source-snapshots) with its OurAirports CSVs and the [pinned Podlaskie extract](data/source.json) as `podlaskie.pbf`. The shared scanner reads all four local PBFs. The facility selector rewrites both sets of screening files.

```powershell
$env:PYTHONUTF8 = '1'
$cache = "$env:LOCALAPPDATA/EarthTransport/BuildLV"
$py = "$cache/env/Scripts/python.exe"
$pl = 'D:/VintageModding/EarthTransport/europe'
& $py -B europe/extract.py $pl
& $py -B europe/corridor.py $cache $pl
& $py -B complete/scan.py $cache $pl
& $py -B complete/facilities.py $pl
& $py -B europe/tests/catalog.py $pl
./latvia/Build.ps1 -Europe
```

## Server checks on an unplayed copy

Start with a stopped, verified `BalticComplete` lab under `%LOCALAPPDATA%\EarthTransport\BatchLab\VintageStoryLab`. On first use, [LabRun.ps1](../complete/tests/LabRun.ps1) copies the save, Earth data, configuration and survey records into `EuropePilot`. Subsequent runs resume that copy. The [lab probe](../regional/tests/RegionalProbe.cs) requires the exact parent revision for migration and can reopen the border exit. Keep player saves on their matching builds.

```powershell
./complete/tests/LabRun.ps1 -Europe -Mode Generate
# Inspect FullCheck/progress.json and resolve any skipped or failed sites first.
./complete/tests/LabRun.ps1 -Europe -Mode Restore
./complete/tests/LabRun.ps1 -Europe -Mode Install
./complete/tests/LabRun.ps1 -Europe -Mode Drive
./complete/tests/LabRun.ps1 -Europe -Mode Audit
./complete/tests/LabRun.ps1 -Europe -Mode Restore
./complete/tests/LabRun.ps1 -Europe -Mode Verify
```

In the first run all 100 additions were marked placed, yet the Suwałki approach lacked a return link. After restart the disk survey found 16 missing rails. Restore called the original generator to rebuild two sites and three lines. All 1,254 section checks then passed in the exported graph. Repeat the disk and route checks on a fresh restart after any repair.

Inspect `Install.json` for skipped facilities. Drive tests ready depots with a Rocket and tender separately, using supplied speed and native switch commands. Audit rechecks equipment after restart. Verify examines saved rails, runway surfaces and routes, including Vilnius queries in both directions for Trakiszki, Suwałki, Augustów and Białystok. Route searches allow changes. Client controls, coupled trains and aircraft require separate tests.

After verification, `./complete/tests/PublishLocal.ps1 -Europe` runs the [regression review](../complete/tests/review.py) against BalticComplete, checks the atlas and production startup, validates SQLite and compares save hashes. Its destination is a new `D:\VintageModding\EarthTransport\Europe-0.8.0` profile.

## Regression checks

The route planner used to stop after examining 120,000 directed edges. This prevented 26 valid Baltic itineraries from completing. The search now visits each directed edge at most once and stops when it finds the destination or exhausts reachable track. The review checks the returned endpoints and distance for each hub trip and all eight Vilnius queries.

The [review](results/review.json) records two reversed bridges at Muuga and Kalns. A half turn swaps which bridge node touches the approach. The check accepts that change only when both snapshots have a single connection to the same entry and the two bridge nodes remain linked to each other. All other saved connections must survive unchanged.

The [save check](../complete/tests/stage_save.py) reads the stopped lab database while copying to a new temporary file on the destination disk. Publication requires a successful SQLite quick check, a stable source file and matching SHA256 hashes. The launcher uses the final save filename only.

The adapted data use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), the [Geofabrik Podlaskie extract](https://download.geofabrik.de/europe/poland/podlaskie.html) and [OurAirports](https://ourairports.com/data/). See the [Baltic credits](../complete/README.md) for inherited sources.
