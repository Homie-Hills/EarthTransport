# Tunnel and bridge survey at 1:10

The [follow-up study](Critical.md) checks all 649 critical sections against sampled terrain and retests both earlier successes and failed approaches. [Explore the new tracker](Critical.html).

[Compare the saved tracks](Crossings.html) · [Test archive](dist/earthtransport_0.11.9-fit.zip) · [Paired measurements](results/fit-summary.json) · [All trials and losses](results/fit.json)

This preview keeps the European catalogue and the [same twelve international extracts](Automatic.md). It changes **new construction in the international pilot at 1:10**. It leaves existing track in place. Use a separate new 1:10 Earth world with the [pinned dependencies](../versions.json) and Earth Transport enabled. Keep the installed European release with its own worlds. The archive contains the server patch. The diagnostic probe and automatic driver are separate test tools.

## In-game results

Vintage Story 1.22.8 ran the same 0.11.9-fit server archive in three private worlds. All **26 section and seed combinations** returned direct routes both ways after construction. After restarting copies of the worlds, **52 of 52 one-way steam runs passed** across 23 distinct sections. All 1,162 saved nodes were present, with no gaps or reported server errors. The locomotives traveled about 13,410 blocks across 1,152 segment visits. The probe took 7,280 saved rail measurements.

| Batch | Seed | Sections | Saved nodes | One-way steam runs |
|---|---:|---:|---:|---:|
| [Paired crossings](results/RailTerrainLocalAutoFitL.json) | 715191 | 10 | 456 | 20 |
| [Controls](results/RailTerrainLocalAutoFitM.json) | 715191 | 11 | 501 | 22 |
| [Alternate seed](results/RailTerrainLocalAutoFitN.json) | 825293 | 5 | 205 | 10 |

This includes 19 distinct international sections and four European controls. The European controls at Bartnica, Hojsova Stráž-Brčálník, Mettlach and Hämerten retained identical guides and placed nodes. Both directions registered overhead cover at the Czech and German tunnel controls and water under the Hämerten crossing. Loading the control corridors also triggered two nearby VP Airfields runways, FDMS and VCBI. The source logs confirm both builds. All 16,660 pavement positions passed the restart checks for material and clearance one block above.

The driver used a single uncoupled steam locomotive per section on preloaded track. Loaded freight, long trains, live chunk streaming and manual client driving remain untested. The test archive has the same SHA-256 digest as the three construction and drive pairs. The installed European package remains unchanged.

## Connectivity

The [full graph audit](results/fit-connectivity.json) traversed every component from its assigned hub and checked all 52,910 directional exits. It also checks the European input against the unmerged source and lists all 649 tagged international links whose removal would split a component. A graph cut edge describes a lack of alternative routes. It can contain a tunnel, an elevated deck or an ordinary bridge.

| Planned network | Sites reached | Links | Components | Links with mapped spans | Tagged links with no alternate route |
|---|---:|---:|---:|---:|---:|
| Europe | 23,433 | 24,194 | 139 | 14,339 | 3,375 |
| International pilot | 2,275 | 2,261 | 24 | 819 | 649 |

The [European plan fingerprints](results/europe-fit.json) match the installed release at 1:10 on seed 715191, including the 1,771 airport plans. International site, track and airport fingerprints match the [previous pilot](results/international-0.11.7-columns.json). [International hub paths](results/connectivity.json) fit the 512-job queue limit. The live trials cover 14 of the 649 tagged international links without a bypass. The remaining 635 are identifiable in the graph audit by removing the tested pairs listed in the [summary](results/fit-summary.json). Reachability in the catalogue cannot certify physical construction on every seed.

Across all 26 cases, including repeat seeds, the planner classified the expected structure on 12 of 37 eligible spans. Eleven had insufficient continuous cover and 14 had no nearby planner samples. The next comparison uses only the ten sections with continuous measurements from both builds.

## Crossing accuracy on the ten paired sections

Among **25 mapped spans large enough for the native rules**, three had both a classified structure and nearby terrain evidence in the reference. Six have both in this build. Of the 19 remaining spans, seven had insufficient continuous cover at the proposed rail height and twelve had no planner samples in the mapped corridor. Another eleven spans were shorter than the native checks allow. The minimum is eight blocks for tunnels and five for bridges. These difficult sections were selected to expose misses. Their success rate cannot be applied to the rest of the network.

| Horizontal check | Previous | New |
|---|---:|---:|
| Mapped points within 5 blocks of the saved rail | 129 / 879 (14.7%) | 222 / 879 (25.3%) |
| Mapped points within 10 blocks | 308 / 879 (35.0%) | 379 / 879 (43.1%) |
| Median offset of saved rail from the track guide | 13.80 | 12.39 |
| 95th percentile offset | 51.40 | 50.86 |
| Maximum offset | 70.48 | 69.36 |

The first two rows sample eligible mapped spans. The last three include the full lengths of the ten sections, with 3,010 previous and 3,037 new rail measurements. All distances are horizontal game blocks.

| Mapped span | Median distance to rail, previous → new | Longest run of terrain samples, previous → new |
|---|---:|---:|
| Phuzamoya, 19.6-block bridge | 10.58 → 1.37 | 0 → 13 |
| Selja, 62.3-block tunnel | 19.28 → 5.62 | 0 → 66 |
| Selja, 19.1-block tunnel | 3.01 → 1.31 | 13 → 20 |
| Ecuador C84–C85, 84.7-block tunnel | 5.99 → 11.33 | 0 → 75 |
| Yuen Long, 136.7-block viaduct | 9.18 → 9.27 | 4 → 5 |
| Yuen Long, 158.0-block viaduct | 38.20 → 38.40 | 3 → 5 |

**Tradeoffs.** Ecuador C84–C85 now has 70 tunnel blocks and two portals. The approach steepened from 1:12 to 1:10, the bore moved farther from the mapped alignment, and trestle length fell from 32 to 13 blocks. A three-block bridge below the planning threshold lost its three clearance readings. Selja gained 69 tunnel blocks and changed from 1:30 to 1:17, with less alignment at a short bridge. On Ecuador C79 the worst interior node offset grew from 15.18 to 16.65 blocks. Yuen Long gained trestle length but both viaducts still have short clearance runs. No previously classified span lost classified samples in the paired test.

At Akhtala the saved track moved closer to the guide, but there was insufficient cover to build the mapped tunnel. Corozal, Providence and both Sri Lankan sections retained the original rail alignment. Balana illustrates why the raw total is misleading. The section has 235 tunnel blocks while the mapped 30.6-block tunnel still has no nearby planner samples.

On seed 825293 the chosen Ecuador C84–C85 alignment had at most 6.5 blocks of cover against a requirement of eight. RnR built a cutting and zero tunnel blocks. This is a terrain-dependent result, even with the same mapped span.

## What changed

The patch asks the native RnR planner for an ordinary route first. On eligible international links it tries adjusting the approaches to the two most underrepresented spans of at least eight blocks. A search can narrow the approach at the crossing and test a nearby ridge within the original tolerance. None of the rules use a station name, country, seed or manually chosen portal.

* A tunnel needs a ridge, enough continuous cover, dry banks and feasible approach grades. The profile can descend at most six blocks to find cover. The patch rechecks the final grade and roof after native smoothing.
* A bridge candidate must follow the mapped direction. A dry deck needs sustained clearance, with a grade the approaches can accommodate. Water crossings, deck limits and supports use the native generator.
* The original route remains available if the alternatives fail. A replacement cannot reduce the number of classified samples on any mapped span. Its mean horizontal error can grow by at most two blocks and its peak and node 95th percentile by at most five in the planner. Those checks precede the final spline. The saved track is measured separately below.
* The extra search is bounded to sections up to 1,200 blocks with at most 1.4 million surveyed cells. The fine grid and ridge searches are limited to 520 blocks and 330,000 cells. A tag alone cannot create a mountain, alter the river or override a blocked site.

## Reading the measurements

The ten paired sections use the same seed, endpoints, projected guides and construction requests. The reference build 0.11.8-sampling records the original planner inputs. Its placement was checked against the [previous traces](results/traces.json). The reference had 20 successful one-way locomotive runs and all 454 saved nodes were present on restart. The other controls have earlier node measurements but no earlier continuous survey.

The drive probe samples the actual saved RnR physics curve roughly once per game block after restart. The map reports two different distances.

* **Rail offset** measures from each saved rail sample to the projected track guide. This includes the station approaches.
* **Span distance** measures from equally spaced midpoints along each mapped tunnel or deck to the nearest point on the saved rail in plan view. Each interval is at most one block long. This exposes crossings that the generated line bypasses.

A planner match needs classification as a tunnel or trestle inside the mapped corridor and a positive section total of that type. A section total includes structures elsewhere on that route. The independent terrain check looks for a solid underside 5–10 blocks above the rail, air two and three blocks below it, or water within 18 blocks below. Trees, overpasses and adjacent water can produce similar readings. Supports can interrupt a deck reading. Mapped corridors can overlap, particularly on viaducts. These counts cannot establish exact portal or deck boundaries.

## Reproducing the tests

Use PowerShell 7 in the EarthTransport directory with the prepared lab, cached extracts and [original panel](Automatic.md). Use unused profile suffixes. Each placement test uses an isolated server. The steam test restarts a verified copy of its save. The test runner checks direct routes, traversed segments, steam pressure, water use, braking and stopping distance. All trials disable ruins, lore and story structures.

```powershell
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
./latvia/Build.ps1 -Survey
./worldpilot/Regression.ps1 -Survey
./drive/Build.ps1 -FitProbe
./worldpilot/TestFit.ps1 -Panel survey -Profile WestTerrainLocalAutoSurveyRepeat
./latvia/Build.ps1 -Fit
./worldpilot/Regression.ps1 -Fit
./drive/Build.ps1 -FitProbe
./worldpilot/tests/TunnelFitTest.ps1
./worldpilot/tests/BridgeFitTest.ps1
./worldpilot/tests/ViaductTest.ps1
./worldpilot/tests/Replay.ps1 -Profile WestTerrainLocalAutoSurveyRepeat
& $py -B worldpilot/connectivity.py
& $py -B worldpilot/fit_connectivity.py
./worldpilot/TestFit.ps1 -Panel crossings -Profile WestTerrainLocalAutoFitPrimary
./worldpilot/TestFit.ps1 -Panel controls -Profile WestTerrainLocalAutoFitControls
./worldpilot/TestFit.ps1 -Panel alternate -Profile WestTerrainLocalAutoFitAlternate
& $py -B worldpilot/fit_report.py --reference WestTerrainLocalAutoSurveyRepeat:RailTerrainLocalAutoSurveyRepeat `
    WestTerrainLocalAutoFitPrimary:RailTerrainLocalAutoFitPrimary `
    WestTerrainLocalAutoFitControls:RailTerrainLocalAutoFitControls `
    WestTerrainLocalAutoFitAlternate:RailTerrainLocalAutoFitAlternate --out worldpilot/results/fit.json
& $py -B worldpilot/fit_review.py
python -B worldpilot/tests/crossings_map.py
```

The replay uses recorded height fields and approximates a native retry. Live results take precedence. The report builder needs the original log and save profiles. The viewer can be rebuilt from the archived JSON and works offline. The viewer test uses Chromium through Playwright.

Rail data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Geofabrik. See the [pilot notes](README.md) for sources and coverage.
