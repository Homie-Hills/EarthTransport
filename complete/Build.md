# Baltic build and verification · 0.7.1

## Rebuild the patch

Run `./latvia/Build.ps1 -Mapped` from EarthTransport in PowerShell 7. Use the [existing build environment](../precision/Build.md), Vintage Story 1.22.8, a .NET SDK with the game's target runtime and the [seven pinned ZIPs](../versions.json) in `.work/mods`. The build embeds [network.json](data/network.json) and [facilities.json](data/facilities.json) in the [release ZIP](dist/earthtransport_0.7.1.zip). The server probes, cached extracts and prepared save are separate.

The regional system checks the saved network revision at startup. The [depot system](../depot/src/DepotSystem.cs) validates each station ID and name, then persists installation results under `earthtransport.depots.v2`. Fresh generation waits for a placed, idle station. Installing this patch over an older world is unsupported.

## Recreate the facility selection

The pipeline scans local PBF extracts in bulk. It makes no per-station queries. The [source dates and hashes](data/extracts.json) identify the Baltic files. The shared scanner also reads Podlaskie for the separate [Polish pilot](../europe/). With the original caches and [Python dependencies](../latvia/README.md#data-and-attribution), run the following before rebuilding.

```powershell
$env:PYTHONUTF8 = '1'
$cache = "$env:LOCALAPPDATA/EarthTransport/BuildLV"
$py = "$cache/env/Scripts/python.exe"
$regional = 'D:/VintageModding/EarthTransport/europe'
& $py -B complete/surveys.py
& $py -B complete/scan.py $cache $regional
& $py -B complete/facilities.py $regional
& $py -B complete/tests/triangles.py
& $py -B complete/tests/facilities_test.py
```

[surveys.py](surveys.py) applies successful [airfield surveys](results/Fields.json) to the 0.6.0 plan. It keeps the original site IDs, cell keys and source coordinates. [Seventeen build positions](data/surveys.json) changed. [scan.py](scan.py) reads `latvia.pbf`, `baltic/estonia.pbf` and `baltic/lithuania.pbf` from the first cache and `podlaskie.pbf` from the second. It writes evidence files to the second cache. When the European plan exists, [facilities.py](facilities.py) also regenerates its screening files and checks that the Baltic selections agree.

1. **Mapped equipment takes priority.** The scanner reads tagged turntables and searches for three track arms of matching gauge, each 40–1,200 m long, with a usable turnout and tail at each corner. A roundhouse alone is insufficient. Each feature goes to the nearest named site in the country within 1,100 m. Duplicate features of the same kind within 25 m merge.
2. **Inference is restricted to large terminals.** Without mapped turning equipment, a station or yard with one exit needs at least 40 branching nodes and 15 km of siding, spur or yard track within an 850 m radius to qualify for a game triangle. These counts approximate yard size. They cannot establish that a real triangle exists.
3. **Check the layout and actual ground.** The [screening table](data/screening.csv) covers 519 named sites. Of 15 mapped candidates, 12 lacked a suitable standard exit. Three mapped and five inferred sites went to [terrain inspection](../depot/src/Depot.cs). The installer checks the spare platform exit, player edits, claims, runway clearance, height, fluids and existing blocks before grading.

| Inspection result | Sites |
|---|---|
| Mapped turntables installed | Kalns (OSM n1693202944), Muuga (w1370837436) |
| Inferred triangles installed | Kybartai, Liepāja |
| Mapped turntable skipped | Kaunas (w303270158), ground 8 blocks below the layout |
| Inferred triangles skipped | Musta and Bugeniai (peat), Ventspils-1 (water) |

The game uses standard service tracks and places water and coal at 52 and 68 blocks from the station centre. In [Audit.json](results/Audit.json), `station` marks the platform rail 28 blocks from that centre. This explains the shorter distances visible from that marker.

## Recheck the prepared world

The prepared save required multiple passes on a disposable, unplayed copy of the stopped BalticDepotB world. [LabRun.ps1](tests/LabRun.ps1) runs the actual Vintage Story dedicated server through VS-Lab. Its modes modify the lab copy. Keep them away from player profiles.

* **Generate, Retire and Fields** handled network expansion, prototype removal and runway retries. The [lab helper](../depot/tests/DepotCheck.cs) checked ownership and connections, used native track removal and closed the old station exits at Saurieši, Skulte, Liepāja and Alūksne. [Retire.json](results/Retire.json) records 88 closed nodes. Terrain grading may remain. The lab also retried blocked approaches, repaired rail connections and cleaned up an isolated track fragment. These repairs are specific to this save.
* **Install, Drive and Audit** recorded [placement decisions](results/Install.json), [movement](results/Drive.json) and [post-restart checks](results/Audit.json). The probe spawned a Rocket tender for coal and a separate Rocket locomotive for water and turning. It supplied speed, selected native switch states and cycled the native bridge. The engine returned facing about 180° from its initial heading at all four sites. No client driving, coupled train or flight was tested.
* **Verify** inspected the saved blocks, sampled runway centrelines and exercised Rust & Railroads routing. [review.py](tests/review.py) compares against BalticPrecision, checks package contents and the embedded plan, and verifies that all 545 previously measured sections retained their geometry. No prior graph edges or successful route checks were lost.

To rerun the report against existing stopped lab exports without regenerating the world, use the Python path above.

```powershell
$old = "$env:LOCALAPPDATA/VintageStoryLab/BalticPrecision"
$new = "$env:LOCALAPPDATA/EarthTransport/BatchLab/VintageStoryLab/BalticComplete"
$before = (Get-Content "$old/session.json" -Raw | ConvertFrom-Json).world
$after = (Get-Content "$new/session.json" -Raw | ConvertFrom-Json).world
& $py -B complete/tests/review.py "$old/$before/FullCheck" "$new/$after/FullCheck"
& $py -B depot/map.py "$new/$after/FullCheck" complete
./complete/tests/atlas.ps1
```

[PublishLocal.ps1](tests/PublishLocal.ps1) also runs a [production-only startup check](tests/CheckLaunch.ps1), SQLite quick check and save hash comparison. It refuses to overwrite an existing player profile.

The Baltic-only profile received a route command update after the initial save copy. The old search budget stopped 26 valid journeys. The revised command visits each directed edge at most once and now confirms all 1,032 hub itineraries. We reran Verify, atlas tests and startup with this patch and updated the ZIP in the new profile. The prepared save is unchanged.

## Interpret the results

The [final audit](results/summary.json) found all 64,549 registered rail nodes in saved terrain. All **2,410 directed section searches** and **1,134 additional leg searches** passed. Only **292 of 1,032 direct hub searches** succeeded. Combining successful routes in both directions reached all 519 named sites from their respective hubs, with up to 13 changes. See the [itineraries](results/journeys.csv) and [live command results](results/live.json). The [turning analysis](results/turning.csv) checks fixed-track geometry only. Movable turntables are assessed separately.

Horizontal offsets compare built rail samples at intervals of at most four game blocks with the corresponding projected source trace. Median offset was 9.2 blocks and the 95th percentile was 75.6. The largest deviation was 381 blocks on Gavys–Paplūdimys. Named sites had a median offset of 4.3 blocks. The [runway checks](results/runways.json) found non-air surfaces at 39,164 sample points across 160 airfields. They measure surface presence only.

[Player guide and data credits](README.md) · [Country measurements](results/review.json) · [Earlier coverage analysis](../precision/Build.md#interpreting-accuracy)
