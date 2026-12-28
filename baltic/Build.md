# Reproducing the Baltic preview

## From the checked-in packs

Run from EarthTransport in PowerShell 7. The [regional instructions](../regional/Expansion.md) cover the SDK and Vintage Story dependencies. The preview uses the same [seven dependency archives](../versions.json) and Vintage Story 1.22.8. The release DLL uses the regional country loader, spatial index and Rust & Railroads router. The same two generator hooks and structure controls are applied to all three countries.

```powershell
$env:PYTHONUTF8=1
$cache="$env:LOCALAPPDATA/EarthTransport/BuildLV"
$py="$cache/env/Scripts/python.exe"
& $py -B baltic/tests/catalog.py
./latvia/Build.ps1 -Baltic
```

[The catalogue test](tests/catalog.py) rebuilds the combined document in a different input order, checks every pre-existing station and airfield record and all original links, validates the three components and checks the major cities. The build embeds [network.json](data/network.json) and keeps test code out of the archive.

## From source snapshots

The [Estonia extract](https://download.geofabrik.de/europe/estonia.html) and [Lithuania extract](https://download.geofabrik.de/europe/lithuania.html) from Geofabrik both have OSM replication time 2026-12-25 21:21:35 UTC. The [source manifest](data/sources.json) pins the SHA-256 values and named exclusions. Store them in the cache's baltic directory as estonia.pbf and lithuania.pbf. Use the [same snapshots](../latvia/inputs.sha256) of [OurAirports](https://ourairports.com/data/) and [Geofabrik Latvia](https://download.geofabrik.de/europe/latvia.html) as the pilot, with Latvia's boundary relation already extracted as 72594.json. Dependencies include osmium, Shapely, NetworkX, NumPy and SciPy.

```powershell
& $py -B baltic/extract.py $cache
& $py -B baltic/compile.py $cache
& $py -B baltic/coast.py $cache
& $py -B baltic/tests/catalog.py
& $py -B baltic/tests/coverage.py $cache
```

The importer clips rail and stop records against national boundaries and matches existing crossing nodes exactly. It prioritizes named stations and halts over nearby duplicate platform records. Named yards on the graph are included. Rokiškis comes from its station building. Short connections within the same station can join parallel tracks. The compiler traces weighted paths along rail ways, penalizes service sidings, splits long sections, assigns directional ports and preserves separate coordinates for the mapped and build positions. It reserves extra space for the native templates. Six shared approaches use explicit fork positions. The two platforms south of Tartu connect back to Tartu on separate tracks. The tiny Gavys line and the Ventspils museum line have separate routing hubs. Neither is joined to the main network by an invented line.

The preview targets one playable corridor between stations. It simplifies parallel tracks, omits some alternative routes, sidings and unnamed branches, and does not reproduce gauge changes or timetables. Only rail and narrow-gauge ways are selected. A mapped line can be inactive in real life. The build omits transit features marked inactive, Ikla without a nearby matching railway, and the isolated Lasterong stop. The airports layer combines fixed-wing records with aerodromes, airstrips and mapped runway candidates. It excludes closed OurAirports records, water aerodromes, heliports, runway threshold segments and OSM objects marked abandoned, closed or disused. An independent OurAirports site may remain when one of its OSM features is inactive. An isolated runway symbol is not a claim about active passenger service or public access.

[Coverage](results/coverage.json) compares the source rail geometry with the simplified plan. It samples each non-service main or branch track at intervals of at most 50 metres, weights by approximate segment length and reports the fraction within 150 metres of a trace. It counts parallel track lengths separately. This is an approximate geographic measure using longitude scaling at 59° and 55°. The lab's [section offsets](results/sections.csv) compare generated track with source traces in projected game blocks. Longitude is stretched on this Earth projection.

The numeric IDs and field cells in [ids.json](data/ids.json) are permanent. EE uses the one-million range and LT uses two million. A changed extract needs a reviewed match of intermediate sites before updating the manifest. Never reuse existing numbers for new loops. Regional packs are [EE](data/EE.json) and [LT](data/LT.json), with separate [international joins](data/manifest.json). Latvia is imported unchanged from the regional pilot.

## Server test sequence

```powershell
./baltic/tests/LabRun.ps1 -Mode Smoke
./baltic/tests/LabRun.ps1 -Mode Motion
./baltic/tests/LabRun.ps1 -Mode Pilot
./baltic/tests/LabRun.ps1 -Mode Restore
./baltic/tests/LabRun.ps1 -Mode Verify
$profile="$env:LOCALAPPDATA/VintageStoryLab/BalticPreview"
$world=(Get-Content "$profile/session.json" -Raw|ConvertFrom-Json).world
& $py -B baltic/tests/review.py
& $py -B baltic/map.py "$profile/$world/FullCheck"
./baltic/tests/atlas.ps1
```

Smoke initializes a separate new world. Motion uses a disposable copy of that fresh test. Pilot starts from a stopped, unplayed RegionalProof database. The lab-only adapter checks the prior revision, reconsiders the crossing regions, restores two rotated terminal aliases from the original templates and reconnects exact native station exits. At Tondi the lab also adjusts the open rail axis between the existing and incoming bearings, then asks the native rail blocks to accept the connection. This is restricted to an unplayed lab world. Production rejects mismatched layouts. Restore inspects saved rail blocks before normal loading, then requests native reconstruction where needed. Verify performs another cold inspection, samples runway materials and runs native route searches. A missing platform for an unexplored stop is expected in this partial build. The review checks the selected jobs, compares original placements and verifies the exact archive payload.

The Generate mode expands the job queue to the entire plan and is separate from this pilot. New results should be audited again before creating another playable preview. Keep large saves and source extracts on the cache drive. Do not copy lab mods into a play profile.


