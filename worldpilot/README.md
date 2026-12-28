# International pilot at 1:10

[Review all 649 critical rail sections](Critical.html) · [Bridge, tunnel and connectivity results](Critical.md)

The [bridge and tunnel survey](Crossings.md) compares mapped spans with saved track after construction. [Inspect each section and elevation profile](Crossings.html).

The [international follow-up](Automatic.md) covers twelve extracts, terrain-based station placement, runway selection and saved-world locomotive tests. [View the measurements](Automatic.html).

These are the initial results. The [terrain preview](Terrain.md) retests the three failures and includes a [before-and-after comparison](Terrain.html).

This test uses a separate catalogue and a private server profile. It is **excluded from the installed mod and European save**. Its purpose is to test the existing planner and native generators in both hemispheres with different terrain and railway densities. The trial selects one section and one runway per region for live construction.

### Planning results

| Region | Connected named sites | Rail components | Sections | 95th percentile guide error in blocks | Sample airport |
|---|---:|---:|---:|---:|---|
| Delaware, US | 13 | 2 | 53 | 0.88 | KDOV |
| Botswana | 24 | 1 | 171 | 0.77 | FBSK |
| Hong Kong | 14 | 1 | 26 | 0.91 | VHHH |
| Tasmania, Australia | 32 | 3 | 183 | 0.83 | YMHB |
| Uruguay | 75 | 1 | 376 | 0.82 | SUMU |

The 814 rail sites include intermediate points and junctions. All 809 sections have a unique exit at each end in the C# plan. The eight connected components survive layout. Seven additional Tasmanian sites had no graph edge and were left out. The existing mainline filters exclude most Hong Kong urban transit. The pilot does not model depot facilities. Names like BW · C31 designate generated intermediate sites.

The guide metric samples each simplified guide at intervals of at most ten projected blocks and measures the nearest distance to its cited railway geometry. It is one-directional. The worst sample was 11.33 blocks. Platform clearance, terrain and generator constraints can move the final track further. Keep the [source audit](results/audit.json) separate from live placement results.

### Live terrain trial

On the [first server](results/live.json), all ten rail endpoints and all five connecting sections placed. All ten directions returned a direct route, with zero missing rail nodes, gaps or server errors. The 299-node routing graph includes the station tracks. These were routing and construction checks. Only the [European trial](../drive/README.md) ran locomotives.

The following offsets measure the horizontal distance of **built interior rail nodes** to the projected guide in blocks. Station tracks and the curved track between nodes are outside this measure. Construction length excludes the extra distance through the stations.

| Route | Built length | Median offset | 95th percentile | Maximum |
|---|---:|---:|---:|---:|
| Claymont to Marcus Hook | 315 | 26.0 | 44.0 | 44.5 |
| BW · C31 to Pilane | 170 | 8.8 | 47.1 | 49.8 |
| Yuen Long to HK · C9 | 232 | 30.4 | 47.8 | 48.3 |
| Hall's Creek to Rinadeena | 1,121 | 81.9 | 162.9 | 167.8 |
| Progreso to 18 de Mayo | 276 | 5.3 | 22.0 | 23.3 |

The Tasmanian station levels were 121 and 136. At 1:30, climbing 15 blocks requires at least 450 horizontal blocks before allowing for approach tracks. The mapped guide was 278 blocks long. The generator kept a detour with 91 tunnel and 47 trestle blocks. It also reported two lifted nodes without a ground slab. At Yuen Long the route crossed two mapped bridge intervals, but the terrain was nearly level and the generator built no trestle. These are fidelity problems even though routing succeeded.

FBSK, SUMU, KDOV and YMHB placed. VP Airfields skipped Hong Kong International (VHHH), recording existing terrain in region 6190,1470. The test intentionally fails its five-airport acceptance check in that case. All existing-terrain protections remain enabled.

A [second trial](results/hk-first.json) on the same seed requested VHHH first. It reached the runway survey. VP Airfields rejected the 380-block layout because no sufficiently flat section was available. Terrain heights ranged from 109 to 134. Of 420 cross sections, 124 were too uneven and nine had excessive water. The airport needs a better footprint or site selection strategy. Simply changing generation order does not resolve this case.

Railways © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL, via [Geofabrik](https://download.geofabrik.de/). The audit includes snapshot dates and checksums. Airfield coordinates and runway records come from the local [OurAirports](https://ourairports.com/data/) tables. The longest open runway with recorded endpoints at a medium or large airport in each extract provides the sample. Runways are projected to a cardinal axis and limited to 250–400 blocks for this test.

### Rebuild

Use the existing EarthTransport Python environment and PowerShell 7 from the project root. The data cache is under `D:\VintageModding\EarthTransport\world-pilot`. The build script keeps all pilot binaries under `worldpilot/.work`. The fixture shares a mod ID with the European patch and requires a dedicated 1:10 test world.

```powershell
$py="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe"
& $py -B worldpilot/sources.py
& $py -B worldpilot/pilot.py
./latvia/Build.ps1 -WorldPilot -Test
./worldpilot/Inspect.ps1
./worldpilot/Live.ps1 -Profile WestWorldA
./worldpilot/Live.ps1 -Profile WestWorldHK -HongKongFirst
```

Use a fresh WestWorld profile for each new test. To check saved rail blocks, use the same profile with `-Restart`. Live runs require the local VS-Lab and stopped EuropePilot terrain cache. The report script preserves the measured results before testing acceptance criteria.
