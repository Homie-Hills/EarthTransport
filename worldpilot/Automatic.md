# International terrain tests at 1:10

The [crossing follow-up](Crossings.md) retests these rail sections and measures cover and clearance along the saved track.

[Explore the measured tracks](Automatic.html) · [Planning audit](results/accuracy.json) · [Connectivity](results/connectivity.json) · [Trial outcomes](results/validation.json) · [Test archive](dist/earthtransport_0.11.7-columns.zip)

Use the archive in a new 1:10 Earth world with its own profile, the [seven pinned dependencies](../versions.json) and the Earth Transport option enabled. It has the European catalogue plus twelve international test extracts. Each extract has one test airport. The patch still discovers locations on demand. Use a separate profile from the earlier five-extract trial and the installed European release. Keep the installed European package and the earlier Terrain Trial launcher with their respective worlds.

## Test results

The [combined check](results/validation.json) covers **19 international sections and four European controls**. Across seven sets of accepted measurements, including repeats, 74 one-way steam runs covered 17,213 game blocks and 1,480 segment visits. All 26 requested section and seed combinations passed in both directions on at least one build. All 12 airports passed saved pavement and overhead checks. The validator retains earlier failures and requires a repeat on the same seed. The final build alone ran five sections twice, once after repairing the old save and once in a new world.

**Placement still varies.** Counting each of the 19 international sections once using its latest measured layout, the [373 interior nodes](results/built-offsets.json) had a median offset of 15.02 blocks from the guide. The 95th percentile was 71.09 blocks and the maximum was 138.91. There were 46 nodes more than 50 blocks away and seven more than 100 blocks away. These are deliberately difficult samples. Most of the planned network awaits live construction tests.

## Coverage

These are samples of real routes. The extracts are independent. They do not model cross-border connections, every transit service, or international depot layouts. The original planning filters and geographic extent determine which stations are retained. Eleven source sites had no edge in the extracted networks, including four in the new regions. They were excluded instead of inventing tracks. All remaining network components survived layout. The 2,275 international sites include intermediate stops and junctions. The native plan registered both ends of all 2,261 sections, for 4,522 exits.

| New extract | Connected named sites | Components | Sections | Guide 95th percentile | Sample airfield |
|---|---:|---:|---:|---:|---|
| Armenia | 105 | 2 | 204 | 0.85 | UDYZ |
| Panama | 5 | 1 | 23 | 0.90 | MPTO |
| Rhode Island, US | 14 | 3 | 36 | 0.75 | KPVD |
| Eswatini | 9 | 1 | 66 | 0.85 | FDMS |
| Tunisia | 219 | 1 | 527 | 0.83 | DTNH |
| Ecuador | 30 | 2 | 123 | 0.78 | SEQM |
| Sri Lanka | 374 | 6 | 473 | 0.81 | VCBI |

The five earlier extracts cover Delaware, Botswana, Hong Kong, Tasmania and Uruguay. [The manifest](results/panel.json) records the dates, fingerprints, exclusions and source paths. Railway data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL, via [Geofabrik](https://download.geofabrik.de/). Runway and airport data from [OurAirports](https://ourairports.com/data/).

The [hub audit](connectivity.py) follows the actual merged guides using the same distance weights as the build queue. It reached all 2,275 sites, including 914 named sites, in their 24 respective components. The largest shortest-distance request from a hub, Laureles to Treinta y Tres, spans 223 links and would queue 447 jobs in an empty world. All hub-to-site requests fit under the 512-job cap. This check precedes terrain generation. It cannot predict native turnout directions or a failed placement.

### How to read the measurements

* **Guide error** samples the projected guide every ten blocks or less against the nearest point of the cited source ways. It checks one direction and does not measure omitted railways. There were 60,378 samples across the seven additions. Their largest distance was 9.95 blocks.
* **Station displacement** measures the shift during layout, before the live terrain survey. Adjacent stations need space for exits and approaches. The audit lists 27 sites shifted over 100 blocks in the international plan. The largest was 228.4 blocks at باردو in Tunisia.
* **Built-track error** measures each saved interior rail node against its projected guide. A plot joins the nodes for orientation. It excludes track inside the stations and does not sample the continuous curve between nodes. Route lengths include the station approaches. Construction lengths run between the exits.
* **Structure coverage** compares the last accepted planner samples with each eligible mapped crossing. The final native summary measures tunnel and trestle blocks across the entire connection. A trestle in another part of the section cannot confirm the mapped bridge. A successful drive alone cannot confirm accurate placement.

## What the patch decides automatically

The new logic applies to the international pilot at 1:10. It does not require manual heights, named route exceptions, airport-specific offsets or per-world survey files.

* [Mountain.cs](Mountain.cs) estimates nearby station heights from surveyed columns or available Earth terrain. Already built neighbors keep their actual heights. The station can move vertically by up to eight blocks while respecting the sea floor, available height, adjacent track and the native foreign-block checks. The grade budget starts with the straight approach and flat leads. RnR still selects the final curve and grade.
* [Highlands.cs](Highlands.cs) raises the mapped station's hard elevation cutoff locally while leaving room for structures at the top of the world. It retains the native altitude score. New pilot halts can use the native ranked list of up to twelve candidates when their first footprint conflicts with foreign blocks. The integration is pinned to the RnR 0.42.0 station coroutine.
* [viaducts.py](viaducts.py) clips actual mapped viaducts out of shared bridge ways. [Viaduct.cs](Viaduct.cs) uses the available approach run and local ground to request up to three additional blocks at a platform. It keeps flat station leads. The three qualifying connections in this panel are all in Hong Kong, so independent geographic coverage of this feature is limited.
* [AirportScale.cs](../adaptive/AirportScale.cs) checks rail footprints and alignments, tries both apron sides and limits relocation to half the runway length or 180 blocks, whichever is smaller. VP Airfields still checks actual claims and terrain. [Coastal.cs](Coastal.cs) searches shorter dry windows in a rejected footprint, including apron and overruns, and passes the result through native evaluation. The minimum fallback length is 120 blocks. The runway remains cardinal. The survey does not certify takeoff distance.

* [Rejoin.cs](Rejoin.cs) loads and checks the corresponding station exits before a requested line begins. After a placement and on reload it checks that each recorded portal and its adjacent track node have reciprocal graph edges. It asks the native generator to verify damage and rejoin eligible endpoints. It leaves player-edited records alone and excludes disconnected lines from the built link count. The check only covers the pilot IDs.

## Where the built railway differs from the map

* **Approaches can dominate short links.** [Guide.cs](../latvia/src/Guide.cs) tries search radii of 10, 20 and 36 blocks along the guide. It opens at least 44 blocks around each exit, more if the exit is displaced. It can also retry without the guide constraint. In [HighClearF](results/WestTerrainAutoHighClearF.json), IPZ – Katunayake South to Liyanagemulla used `corridor 10`, yet the median node was 95.64 blocks from the guide and the farthest was 138.91 blocks away. Both [steam runs](results/RailTerrainAutoHighClearF.json) passed on that section.
* **Height and alignment both matter for structures.** Between Balana and Kadugannawa in [HighD](results/WestTerrainAutoHighD.json) and [HighE](results/WestTerrainAutoHighE.json), the builder produced 235 blocks of tunnel. Zero planner samples matched the mapped 30.6-block bore. In [FinalG](results/WestTerrainAutoFinalG.json) the 84.7-block bore between Ecuador C84 and C85 matched 94 samples, but peak cover was only four blocks against the required eight. The builder reported zero tunnel blocks.
* **A mapped crossing may have only partial support.** [A](results/WestTerrainAutoA.json) recorded 204 blocks of trestle from Yuen Long to HK · C9. On the adjacent HK · C9 to C10 section in HighD, the builder produced just 15 blocks of trestle. The [locomotive probe](results/RailTerrainAutoHighD.json) found no moving sample with open air both two and three blocks beneath the engine on either pass. In [C](results/WestTerrainAutoC.json), Phuzamoya to SZ · C15 had 12 trestle blocks elsewhere and zero matched samples at the mapped bridge.

### Route settings and test equipment

The station estimate uses RnR 0.42.0 defaults of 28 flat blocks at each end and a 1:30 grade. A 130-block straight run therefore budgets two whole blocks of climb. The route planner can change the leads and grade on retries. The viaduct adjustment can request up to 1:20 within the native grade limit. The survey cannot guarantee the final slope or predict the order in which neighboring stations will be built.

The [drive harness](../drive/Steam.cs) preloads the track and nearby chunks, fills the boiler of one uncoupled `rustandrailroads2:rocket-lacquered` per section and operates the throttle and brake automatically. The [checks](verify_drive.py) require each segment in both directions, steam pressure, water consumption and a stop within ten blocks of each exit. Loaded trains, junction movements, through services and chunk loading at speed remain untested by these runs.

## Live checks in Vintage Story 1.22.8

The [version manifest](builds.json) selects a separate mod archive per lab. The European comparison checks all 23,433 original rail sites, 24,194 sections and 1,771 airfield plans against the installed 0.11.0 build. The [final fingerprint](results/europe-columns.json) includes the planned geometry and structure paths. All server trials disabled story locations, lore dungeons and ruined villages.

| Trial | What it tested | Result |
|---|---|---|
| [A](results/WestTerrainAutoA.json) | Original five regions and four European sections | 32 of 32 jobs. The European controls preserved their exact guides and interior node coordinates. |
| [C](results/WestTerrainAutoC.json) | Seven more regions | 23 of 28 jobs. Hoja Blanca was too high, and two airport sites conflicted with rail infrastructure. |
| [D](results/WestTerrainAutoHighD.json) | Seed 825293 and changed station order | 16 of 16 jobs. Hall’s Creek used 138 blocks. The dry runway at VHHH measured 126 blocks. |
| [E](results/WestTerrainAutoHighE.json) | High terrain on the original seed 715191 | 13 of 15 jobs. The Hoja Blanca link placed, but Ecuador C85 still lacked a clear footprint. |
| [F](results/WestTerrainAutoHighClearF.json) | Airfields alongside railways | FDMS and VCBI moved 121 and 148 blocks respectively. The full 260- and 335-block runways and all three nearby rail sections placed. |
| [G](results/WestTerrainAutoFinalG.json) | Combined test with ranked footprint retries | 16 of 16 jobs reported placement. Hall’s Creek lost one connection during station recovery. Both route queries failed. |
| [H](results/RailTerrainAutoRepairH-restart.json) | Reloaded a verified copy of G | The native log confirmed the join to the restored portal. No section was regenerated. All 190 saved nodes were intact, and all five routes passed [steam in both directions](results/RailTerrainAutoRepairH.json). |
| [I](results/WestTerrainLocalAutoRepairI.txt) | First preflight check on a new world | Stopped after Ecuador C84–C85 timed out waiting for surrounding chunks. The next build checks the requested column using the native generator’s criterion. |
| [J](results/WestTerrainLocalAutoRepairJ.json) | Fresh world on seed 715191 | All 16 jobs placed. The five pairs returned direct routes with identical guides and interior nodes to H. [All ten steam passes](results/RailTerrainLocalAutoRepairJ.json) succeeded. |

The first [E drive](results/RailTerrainAutoHighE.json) logged a file lock while writing telemetry. During disk contention, the [E repeat](results/RailTerrainAutoHighE2.json) and the [G drive](results/RailTerrainAutoFinalG.json) exceeded the track loading window before motion. These runs are excluded. The [third E drive](results/RailTerrainLocalAutoHighE3.json) passed all four available lines. Stages C and E still fail their own complete-request checks because those worlds lack the skipped jobs. Later builds recovered them on the original seed. The harness now allows more time for track loading. All criteria for a successful drive are unchanged. A saved runway check covers its pavement and the single block directly above it, with no aircraft flight test.

## Reproduction

Use PowerShell 7 from EarthTransport and the mapping environment in [the European build notes](../west/Build.md). Use the previous five-extract files produced by [the pilot](README.md). Cached downloads are on D. A fresh network download can reflect a newer map snapshot. Use a new profile name on each trial.

```powershell
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
& $py -B worldpilot/expansion.py
& $py -B worldpilot/panel.py
& $py -B worldpilot/sample.py
./latvia/Build.ps1 -Rejoin
./worldpilot/Regression.ps1 -Rejoin
./drive/Build.ps1 -Automatic
& $py -B worldpilot/accuracy.py
& $py -B worldpilot/connectivity.py
./worldpilot/tests/MountainTest.ps1 -RetrySurvey
./worldpilot/tests/CoastalTest.ps1
./worldpilot/tests/ViaductTest.ps1
& $py -B worldpilot/tests/viaducts_test.py
./worldpilot/TestAuto.ps1 -Profile WestTerrainAutoRepairRepeat -Panel survey
```

To check the saved failure again, run `./worldpilot/VerifyRepair.ps1 -Profile RailTerrainAutoRepairRepeat` against the stopped G source. The script keeps the generating and recovery archives separate, requires identical regional fingerprints, verifies a clone of the database, and compares every saved node and guide before counting the steam runs. To regenerate the comparison, use `& $py -B worldpilot/validate_panel.py` and then `python -B worldpilot/tests/automatic_map.py` with Playwright installed.

The archived stages use different builds to pinpoint regressions. Keep each test save with the build recorded in its report. The combined validator reads the original profile folders on this machine. The interactive HTML includes its data and works offline.
