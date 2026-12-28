# Earth Transport 1:10 terrain preview

[Open the comparison map](Terrain.html) · [Test ZIP](dist/earthtransport_0.11.1-terrain.zip) · [Construction log summary](results/WestTerrainLocalC.json) · [Driving and persistence checks](results/RailTerrainLocalC.json)

This build combines the seven-country European plan with the [five existing test extracts](README.md). It adds no new regions. Use a **fresh 1:10 Earth world in an isolated profile** with the [pinned dependencies](../versions.json). Select the Earth Transport world option. The combined catalogue has a different save revision. Keep the installed 0.11.0 mod with existing saves, including European Railways. Mixing the two versions or opening an existing world with the preview is unsupported.

## Drive the trial world

Use [Play Terrain Trial.cmd](Play%20Terrain%20Trial.cmd) on this PC. In Singleplayer choose **Earth Transport · Terrain Trial 1:10**. The launcher uses its own data folder on D. Sign in if prompted. On the Rocket, left-click the brake lever to release it, then right-click the regulator once for a quarter forward. Shut the regulator and apply the brake before the next station. See the [driving notes](../drive/README.md) for reversing.

Use the chat commands below to visit the initial parking coordinates. These are fixed locations. Earth chooses the surface height. For the airports, use `/etfind VHHH` or look up FBSK, KDOV, SUMU or YMHB. The airport survey moved VHHH to `/earth tp 22.303281 113.920031`.

| Starting point | Destination | Chat command |
|---|---|---|
| Yuen Long | HK · C9 | `/earth tp 22.446059 114.038871` |
| Hall's Creek | Rinadeena | `/earth tp -42.138398 145.500071` |
| Mettlach | Besseringen (Saar) | `/earth tp 49.491770 6.598392` |
| Hojsova Stráž-Brčálník | Špičák | `/earth tp 49.189206 13.223198` |
| Hämerten | Schönhausen (Elbe) | `/earth tp 52.599692 11.975254` |
| Bartnica | Świerki Dolne | `/earth tp 50.641219 16.410470` |
| Claymont | Marcus Hook | `/earth tp 39.804234 -75.442384` |
| BW · C31 | Pilane | `/earth tp -24.391799 26.082625` |
| Progreso | 18 de Mayo | `/earth tp -34.670976 -56.217042` |

## What passed

Vintage Story 1.22.8, Earth 1:10, seed 715191. The [European comparison](results/europe-regression.json) loaded the installed and candidate DLLs separately. All 23,433 European station plans, 24,194 line plans and 1,771 airport plans matched the control fingerprints. Line comparisons cover IDs, exit pairs, projected guides and mapped spans. The four European sections in the table also reproduced their original live interior track coordinates and guides. The rest of Europe was checked at planning level only.

The final server placed 18 rail sites, nine connecting sections and five airports. All nine routes resolved both ways. There were zero reported missing nodes, gaps or server errors. After shutdown a second server read the saved blocks. It found all 432 rail nodes and checked 44,352 runway cells for pavement and obstructions one block above. It found none missing or obstructed. The earlier [unsuccessful airport trial](results/WestTerrainLocalB.json) is retained separately.

Nine uncoupled Rockets ran under automated regulator and brake control with real steam consumption, visiting all 418 expected direction-specific segments over about 4,867 blocks. Each stopped at the destination, reversed and returned. These tests used preloaded chunks and no rider, freight or passenger cars. They do not measure client performance or test an aircraft.

## What changed

| Problem | Previous behavior | Preview on the same seed |
|---|---|---|
| Hall's Creek to Rinadeena | A 15-block climb led to 1,121 blocks of construction. | The approach survey balances cut and fill to bring the rail levels to 128 and 130. The 149-block section between the station exits holds a 1:30 grade limit. |
| Yuen Long to HK · C9 | The surface route had 67 blocks of fill and zero trestle. | The platforms are three blocks higher. The native builder reports 204 blocks of trestle and 28 of fill, with 40 trestle hosts. The grade budget on this short approach is 1:20, subject to the generator's maximum. |
| Hong Kong International | Previously generated terrain prevented a reservation. An airport-first trial also failed the survey. | The railway-first test reserves the site while the initial nearby region is being created. VP Airfields approved a 198 × 28 runway, with five buildings, near 07R/25L. |

The terrain build still generates on demand. The mountaintop adjustments are based on recorded station levels for the two tested pairs at 1:10. They apply before the native clearance and grading checks. A different observed height, an occupied footprint or a sea-level conflict can prevent an adjustment. These calibrations do not solve every steep route worldwide.

Viaduct selection starts from mapped `bridge=viaduct` ways. A span of at least 48 blocks must match within three blocks at its midpoint and at one of its quarter points. Four pilot spans qualify. The rail builder handles grade limits, flat leads, dry clearance and support construction. Ordinary European bridges keep the existing rules.

The airport preflight uses saved height and water samples from 266 chunk columns. It compares the mapped runway endpoints with possible strips on both sides of the apron, accounting for 20-block overruns. The winning proposal lies about 53 projected blocks from the midpoint of 07R/25L. It is shorter than the 380-block scale length and remains axis-aligned. VP Airfields independently checks the terrain, reservations and buildings at generation time. Other seeds can reject it. This test does not certify that every plane can take off or land there.

## Reproduction

Use PowerShell 7 from EarthTransport and the mapping environment from [the European build](../west/Build.md). The combined build reads the local international catalogue, the existing regional source cache and [the measured runway proposal](results/VHHH.json). The test probe, drive controls, user settings, world saves and game binaries stay outside the mod ZIP.

```powershell
./latvia/Build.ps1 -Terrain
./worldpilot/Regression.ps1
./worldpilot/tests/ViaductTest.ps1
./worldpilot/TestTerrain.ps1 -Profile WestTerrainLocalRepeat -Drive RailTerrainLocalRepeat
```

Choose a new pair of names for each repeat. The scripts use isolated VS-Lab profiles under the local EarthTransport data folder and compare against the installed release and the stopped WestBore10 control. The one-off survey tool is [SurveyProbe.cs](SurveyProbe.cs), with [coast.py](coast.py) for selecting a buildable site. The original measurement used the midpoint of runway 07C/25C as its search origin.

Rail geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under the ODbL, via [Geofabrik](https://download.geofabrik.de/). Airport information comes from [OurAirports](https://ourairports.com/data/).
