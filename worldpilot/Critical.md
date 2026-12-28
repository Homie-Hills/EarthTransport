# Testing 649 critical rail sections at 1:10

[Explore the crossings](Critical.html) · [Game evidence](results/critical-live.json) · [Planner comparison](results/critical-model.json) · [Test patch](dist/earthtransport_0.11.20-stops.zip)

Every section in this set carries at least one mapped structure. Removing any one of these sections disconnects part of its rail network. The 649 sections contain **995 mapped spans** across the existing international pilot, including 890 bridges, 101 tunnels and four viaducts. No territory was added.

## What changed

- **Bridge placement.** The patch can retry short decks with adjusted approaches. For a straight bridge shorter than five blocks it can also test a six-block deck centred on the original tag if the terrain survey finds water in distinct cells. That hint alone cannot justify a dry bridge. Alternatives have to preserve existing matches and pass the generator's checks.
- **Tunnel placement.** The route planner can try both sides of a ridge, including the interior of curved tunnel guides. It still requires actual cover. A tag cannot supply a missing mountain or force a subsurface station.
- **Steep approaches.** When a short link lacks enough distance to climb, the generator can fit additional bends on either side and reserve space at the neighboring yards. The additional station spacing limit applies to short diagonal links with mapped crossings or a single-exit terminal. Native corner stations retain their own retry logic. Untagged links between multi-exit stations keep the full choice of dry sites. The route planner retains the grade ceiling. Some accepted approaches are steeper or longer than the mapped alignment.
- **Occupied yards.** At 1:10 a blocked pilot halt or through station can try a denser second survey. Candidate positions must leave approach space. For fresh columns the patch remembers generated fern tree coordinates and IDs around pilot stations. At a real mapped stop, the survey can keep the preferred footprint if every counted foreign block matches that evidence. At a synthetic intermediate point it must try ordinary clear locations first. No unmatched block can be discounted. Unloading a column or a player placing or breaking a block there discards the observation. Old saves lack these observations. Tests cover edited columns, mixed obstructions, changed IDs, rebuilds, different scales and non-pilot jobs.

The rules use geometry, grade, cover, survey and occupancy data. Station names and catalogue indices in the test panels select cases for measurement. They do not select fixes in the patch.

## Live server tests

Vintage Story 1.22.8 ran four fresh private Earth servers with lore, story and ruins off. The same 0.11.20-stops ZIP was used for placement and for the steam trials on restarted copies. Each section had to return a direct route both ways. The automatic driver used one steam locomotive per section. Each leg had to visit every segment under power, use water, stop within ten blocks of the end and finish the round trip braked. Testing did not include long consists, player controls, live traffic or turnarounds.

**122 of 122 one-way steam runs passed** across 54 distinct sections and 61 section and seed combinations. All 2,710 saved nodes survived restart. The probe recorded 2,862 segment visits, 31,992 blocks of travel and 17,356 saved rail samples. The four European controls at Mettlach, Špičák, Hämerten and Bartnica kept the same nodes and route geometry. Both automatically generated runways checked out.

**45 of the 649 critical sections were built and driven.** This includes every one of the twelve newly routable sections and the eleven other changed plans. Six critical sections were repeated on the second seed, giving 102 one-way trips on the critical set. The remaining twenty trips cover controls. The other 604 critical sections have model evidence only in this build.

The 45 displayed traces contain 85 mapped spans. Of 49 above the standard length threshold, **16 had all three indicators** of the mapped structure type. These were a positive local planner classification, a positive native section total and an appropriate saved-world reading near the span. Agreement does not establish exact portal locations or continuous structure length. Of 2,201 evenly distributed span samples, 466 were within five blocks of saved rail and 854 within ten.

### Comparison with earlier drives

For the 26 section and seed combinations previously driven on 0.11.9-fit, all 26 still passed. The saved rail coordinates were identical in 22 cases. Among the 37 eligible mapped spans in the paired tests, the number supported by all three checks rose from ten to eleven. Akhtala gained a tunnel match. No previously supported span lost one.

Close alignment got worse at Akhtala. Across the 16 paired critical runs, 285 of 1,306 mapped samples were within five blocks, down from 318. Within ten blocks the count held at 535. This result reflects the tradeoff between following the centerline and finding enough cover for a real bore. Total trestle construction across the 26 paired tests fell from 631 to 552 blocks as the untagged Katunayake approach shortened. A smaller total across a whole section does not tell us whether an individual mapped span improved. The sample deliberately emphasizes difficult sites and provides no global accuracy estimate.

The [tracker](Critical.html) displays one trace per distinct critical link. It prefers seed 715191 where both seeds were tested. Seed 825293 adds two Hong Kong links and repeats six critical sections. The model uses 715191 throughout. Select a span for its median distance to the saved rail. The two colored rows on the elevation plot show solid overhead cover and air or water below. An overhead reading checks for a solid underside five to ten blocks up. Deck readings check for air two and three blocks down or water within eighteen blocks. Vegetation and earthworks can affect these indicators.

### Cases worth inspecting

- [Gangoda to Ihalakotte](Critical.html#26152) and [Hatton](Critical.html#26188) previously failed to build on seed 715191. They now have 50 and 21 tunnel blocks respectively. Within the mapped tunnel footprints, 21 and ten saved samples respectively showed overhead cover.
- [Ecuador C84 to C85](Critical.html#25944) is a regression check for the placement rule. Treating generated ferns as clear on the first search moved the second intermediate yard down seven blocks on seed 715191 and removed 70 blocks of tunnel. The final patch restores the original 70-block bore there while preserving the Gangoda tunnel. Seed 825293 still has no bore at C84–C85, as in its earlier baseline. The [earlier run](results/critical-before-fallback.json) records the loss.
- [Akhtala](Critical.html#25035) gained 19 blocks of tunnel on that seed. Its grade steepened from 1:30 to 1:15. [Uruguay C181 to C180](Critical.html#24808) had 64 trestle blocks and 31 nearby saved samples with air or water below.
- [Hong Kong Austin to Hung Hom](Critical.html#24420) follows the curved guide through a low area. Ground above the proposed alignment peaked at about 1.2 blocks in the survey. The eight-block roof requirement prevented a bore. [Payagala South to Maggona](Critical.html#26035) built after the server identified 76 freshly generated fern tree blocks. The dry survey did not yield a deck at the short mapped crossing.
- [Bambaranda to Wewrukannala](Critical.html#26336) had 127 classified trestle samples in its mapped footprint, but none of the saved samples there detected air or water below. Treat this as unresolved.
- The coastal panel also retested the Matstapha terminal and two rail sections near Katunayake airport. Earlier versions lost a connection at each site for different reasons. The 335 by 28 block VCBI runway and the FDMS runway were automatically generated by the airfields mod. All 9,380 and 7,280 runway cells respectively passed the restart inspection.

## What the replay established

The [survey archive](results/critical-surfaces.ndjson.gz) contains 2,026,158 terrain samples from a private 1:10 Earth server. The replay used the actual generator and the compiled patch from each ZIP. Both versions got the same survey, fixed preconstruction exits and entrance heights. The surface grid is interpolated at six-block intervals and the roof setting is eight. For 159 sections the recorded exits differed from the catalogue-only calculation. The replay uses the recorded positions in both runs.

| Identical-input test | 0.11.9-fit | 0.11.20-stops |
| --- | ---: | ---: |
| Sections with a plan | 637 / 649 | 649 / 649 |
| Eligible bridge spans with matching samples | 50 / 255 | 56 / 255 |
| Eligible tunnel spans with matching samples | 7 / 65 | 7 / 65 |
| Eligible viaduct spans with matching samples | 3 / 4 | 3 / 4 |
| Mapped samples within five blocks of the route | 2,696 / 10,986 | 2,719 / 10,986 |
| Mapped samples within ten blocks of the route | 4,466 / 10,986 | 4,494 / 10,986 |

Only the first row includes the twelve routes recovered by the new planner. The paired sample covers 973 spans on the 637 previously routable sections. Each span is divided into equal intervals no longer than one block. The distance test measures from their midpoints back to the track. Classification requires at least one planner sample of the right type within a projected span's capped footprint. A partial match can pass. Adjacent spans can share samples.

No eligible paired span lost classified samples. Three route guides had at least one worse distance statistic in the model. Check [Uruguay](Critical.html#24808), [Armenia](Critical.html#25057) and [Tunisia](Critical.html#25819) with **Crossing check → Increased guide offset in model**. The offsets compare the median, 95th percentile and maximum from rail samples to the original guide. These are separate from the midpoint measurements in the table.

Across all 649 links, **664 of 995 spans** are shorter than the standard five-block deck or eight-block bore threshold. On 379 sections this applies to every span. Actual station movement, terrain detail, water, obstructions, protective masks and native construction can all change the result. The modeled routes establish planning coverage only.

## Network and scope

The [network check](results/fit-connectivity.json) verifies 25,708 sites, 26,455 links and 52,910 distinct directional exits. The original 139 European and 24 international components remain. All 2,275 international sites are reachable from their respective component roots and [no route to those roots exceeds the demand queue limit](results/connectivity.json). The [European plan fingerprint](results/europe-stops.json) matches the installed 0.11.0 archive for 23,433 rail sites, 24,194 sections and 1,771 airfields. The original international catalogue is unchanged too. These checks compare the planned network. They do not test every physical interchange or prove that a train can traverse an entire country.

This is a separate test build for **new construction in a private 1:10 Earth world** with the [pinned dependencies](../versions.json). Keep it in its own profile with one Earth Transport ZIP. The patch does not rebuild existing rails. The installed release and playable saves were left alone. Other scales and arbitrary third-party terrain generators remain unverified for this revision.

## Reproducing the checks

The [inventory](results/critical-inventory.json) freezes the earlier three trials as a baseline. Its tested flags refer to that older build. The interactive view uses the current test evidence. [Earlier control runs](results/critical-controls.json) are retained separately and excluded from the final totals.

From the EarthTransport folder with the existing local build environment and dependencies, use PowerShell 7. The ZIPs, game profiles and local survey are inputs to the reports. Rebuilding the ZIP creates a new artifact and requires new fingerprint and game evidence. Use new lab profile names for new game runs.

```powershell
./worldpilot/tests/MountainTest.ps1 -MappedStops
./worldpilot/tests/BridgeFitTest.ps1 -Critical
./worldpilot/tests/TunnelFitTest.ps1 -Critical
./worldpilot/tests/ViaductTest.ps1
./worldpilot/tests/CutReplay.ps1 -Threads 2
./worldpilot/tests/CutReplay.ps1 -MappedStops -Threads 2
$py = "$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
& $py -B worldpilot/connectivity.py
& $py -B worldpilot/fit_connectivity.py
& $py -B worldpilot/critical_inventory.py
& $py -B worldpilot/cut_audit.py
& $py -B worldpilot/pass_report.py
python -B worldpilot/tests/critical_map.py
```

The [approach audit](results/critical-approaches.json) compares station search limits across packaged planners and verifies that changing the fern tree rule left those limits unchanged. The final terminal rule changes 20 pilot sites relative to the prior test build, all at or adjacent to a single-exit station. Only two appear in these panels. To regenerate that comparison, use `tests/CutReplay.ps1` in this directory with `-LimitsOnly -Origin`, `-LimitsOnly -ClearPath` and `-LimitsOnly -Approach`, followed by the full `-MappedStops` replay and `approach_audit.py`.

The build switches are `latvia/Build.ps1 -MappedStops` and `worldpilot/Regression.ps1 -MappedStops`. The [live runner](TestFit.ps1) uses `-WithReferences` and the panels `passes`, `valleys`, `coast` and `alternate`. Profiles use the prefix `WestTerrainLocalAutoFitStops` with suffixes A through D. The [report builder](pass_report.py) checks the recorded test identities, the release hashes, the server results and saved rails together. It keeps earlier unsuccessful attempts in the audit.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. See the [international pilot](Automatic.md) for the source extracts and data limits.
