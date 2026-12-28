# Earth Transport 0.11 · Earth scale preview

[Server ZIP](dist/earthtransport_0.11.0.zip) · [Compare locations](ScaleLookup.html) · [Layout audit](results/layouts.json) · [Planner tests](results/earthworks.txt) · [Server trials](results/live.json)

For the closest fit use **1:5 or 1:10**. The same server mod works with the five numeric Earth world sizes from 1:5 through 1:100. Leave old saves on their matching Earth Transport version. Use one version at a time in a **new** Earth world with the [pinned mods](../versions.json) and enable **Earth Transport · Central Europe on demand**. Earth 2.2.1 lists 5 in the world-size selector under the existing play styles. Vanilla sizes and 1:200 are outside this preview.

Earth supplies the map geometry. The patch projects coordinates through that geometry, including the latitude spacing and cylinder seam. It supplies station, track and airfield plans to World Railways and VP Airfields. They still perform terrain surveys, construction, and checks against nearby buildings. Rail and airfield generation happens during exploration. Random transport elsewhere, vanilla ruins, ruined villages, story locations and lore dungeons are disabled in opted-in supported worlds.

Use `/earthtransport` to confirm the detected scale. Try `/etfind Mettlach` or `/etfind EYVI`. A server administrator can request `/etbuild Mettlach > Besseringen (Saar)`, then check `/etbuild status` and `/etroute Mettlach > Besseringen (Saar)`. Use the lookup page to check shared stops and deferred airport codes at your scale. Terrain can change final locations.

## What fits

| Earth scale | Rail sites | Sections | Named stops sharing another site | Airfields with a plan | Median / 95th percentile station shift in blocks |
|---|---:|---:|---:|---:|---:|
| 1:5 | 23,433 | 24,194 | 0 | 1,771 | 0 / 185 |
| 1:10 | 23,433 | 24,194 | 0 | 1,771 | 0 / 93 |
| 1:25 | 13,700 | 14,313 | 5,498 | 1,771 | 4 / 138 |
| 1:50 | 6,727 | 7,278 | 9,617 | 1,545 | 62 / 196 |
| 1:100 | 3,542 | 4,042 | 12,284 | 436 | 99 / 303 |

These are pre-survey plans with the default airfield grade margin. Rail sites include operational junctions and intermediate sites. Shifts compare the planned platform for every named stop with the source coordinate in projected blocks. Physical distance per block varies with latitude and direction. The comparison page uses great-circle distances. The source has 15,778 named stops in 139 rail components across the Baltics, Poland, Germany, Czechia and Slovakia. Separate and potentially incomplete systems remain separate. All five planned graphs preserve component membership. A terrain rejection can still break a route in game.

At 1:5 and 1:10 the station anchors are the full catalogue's clearance-adjusted geographic locations. At 1:25 and smaller maps, adjacent stops may share a native facility. Short redundant paths may be omitted where there is another local path. Links concatenate the ordered source traces. The solver reserves unique directional exits. Compact junctions use native halt turnouts, and the patch limits competing surveys from moving too far toward one another. Merged names resolve to their host. A junction lacking a dedicated depot exit skips its service track.

The tested 1:10 layout keeps its original airfield dimensions. Other sizes use recorded runway metres where available, the catalogue length otherwise, and a native range of 60–1,000 blocks. Airports are reserved in order of size and importance. A search limited to 18,000 divided by the scale denominator in projected blocks keeps the strip near its source. If both sides of the runway are blocked it stays searchable and deferred. At 1:100 this applies to 1,335 sites, including Riga International. Vilnius International fits. Verify your airport in the lookup before choosing this scale. The older [regional map](../west/CentralEurope.html) represents the 1:10 plan only.

## Bridges and tunnels

The [source audit](data/structures-report.json) matched 32,051 of 32,059 cited, active, tagged rail ways in the cached map extracts. Clipping and joining these along the traces gave 1,338 tunnel spans and 30,380 bridge spans. A tag affects its own geometry. Short spans can fall below the generator's eight-sample tunnel or five-sample trestle threshold. Native terrain rules also cover untagged locations.

For a mapped bore the patch limits the profile's climb between the station approaches and allows a gradual dip below a ridge. It preserves the grade, flat leads and water constraints. A bore requires cover for the configured tunnel height plus three blocks. Where Earth flattens a mountain the generator may leave a cutting. It rejects a trial that misses most of a mapped bore at least 50 blocks long or leaves a sustained deep crossing without a tunnel. Other candidates are tried. A rejected section may stay unbuilt.

Mapped bridges favor a supported deck where the bed falls away. The native generator places trestles over water or suitable dry spans and may fill shallow approaches. The bridge can be shorter than its mapped viaduct. Limits on water crossings, dry trestles and tunnels still apply. In World Railways 0.42 the “off” setting for a maximum span removes that length cap. Trials used the pilot's 400-block water-crossing cap. The patch leaves the player's options intact.

## Dedicated server observations

All nine route trials across five fresh worlds returned live paths in both directions, with zero missing nodes or reported rail gaps. A [separate driving test](../drive/README.md) ran Rocket steam locomotives both ways on three of the 1:10 sections. These trials cover a small sample of the full plan.

| Site | Scale | Native construction |
|---|---|---|
| Mettlach | 1:5 / 1:10 | 213 tunnel blocks in a single bore / 72 across three short bores |
| Bartnica | 1:5 / 1:10 | 146 tunnel blocks / open cutting with seven blocks of cover at most |
| Špičák | 1:10 | 150 tunnel blocks and two portals |
| Elbe near Hämerten | 1:10 / 1:25 | 45 / 24 trestle blocks. Mean track offset 3.5 / 3.3 blocks |
| Elbe near Hämerten | 1:50 / 1:100 | 15 trestle blocks each. Both crossed water outside the mapped span. Mean track offset 40.2 / 23.8 blocks |

Piešťany placed at 1:5 and 1:25, Riga at 1:50 and Vilnius at 1:100. A restart verified all 35 saved rail nodes at 1:100 and the route remained usable in both directions. The five fresh trials preceded one final change giving eight unnamed strips their map identifiers for search. The published ZIP passed the restart, all five offline plan checks and the crossing tests. The [live report](results/live.json) records the distinction. Recheck it with `python -B adaptive/tests/verify_trials.py`.

## Rebuild and check

Use the Python environment from [the seven-country build](../west/Build.md) and PowerShell 7 from the EarthTransport directory. The precomputed layouts and spans are included. Only the first two commands need the mapping toolchain and source extracts.

```powershell
python -B adaptive/extract.py
python -B adaptive/layouts.py
./latvia/Build.ps1 -Adaptive -Test
./adaptive/tests/Inspect.ps1
./adaptive/tests/Crossings.ps1
python -B adaptive/tests/audit.py
python -B adaptive/lookup.py
python -B adaptive/tests/lookup.py
./adaptive/Smoke.ps1 -Profile WestTrial25 -Scale 25 -Requests @('Hämerten > Schönhausen (Elbe)','LZPP')
```

The lookup UI test uses Playwright and Chromium. The live harness uses isolated VS-Lab worlds on D and requires the local EuropePilot cache. The test probe is separate from the ZIP. The synthetic test runs the pinned planner on a ridge, shallow hill, dry ravine, water and a tunnel length cap. Check the actual native placement summary for portals, trestle hosts, missing nodes and gaps.

Rail and supplementary airfield geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Also [OurAirports](https://ourairports.com/data/), [Latvian public data](https://data.gov.lv/dati/dataset/dezlcela-stacijas-un-pieturas-punkti) and the [seven-country source notes](../west/README.md).
