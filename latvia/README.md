# Earth Transport · Latvia

## Full network, version 0.3.0

For the nationwide test save use [Play Latvia Network.cmd](Play%20Latvia%20Network.cmd). The [network map](Network-revised.html) shows saved track and directions. See [full results](Results.md) for verification, limitations and the [0.3.0 patch](dist/earthtransport_0.3.0.zip). This is a separate world. Keep each earlier profile with its original mod version.

The build now uses [latvia-revised.json](data/latvia-revised.json) by default. It contains the same source traces and IDs with adjustments to station and airfield footprints. The same ODbL terms and attribution below apply to the revised database, generated maps and measurement tables. To regenerate the revised payload from the original snapshot, use [revise.py](tests/revise.py) and compare its output in `.work/adjusted.json` to the checked-in file. See [full test procedure](tests/FullNetwork.md) for the lab.

## Earlier exploration save, version 0.2.0

### Play the earlier save on this PC

1. Close Vintage Story. Run [Play Latvia.cmd](Play%20Latvia.cmd) and choose **Singleplayer → Latvia 1-10 | Earth Transport**. This separate survival profile lives in `%LOCALAPPDATA%\EarthTransport\Latvia-0.2.0`. It may ask you to sign in. Seed 715191 starts near Rīga. Exploring beyond the cached area can trigger Earth terrain downloads.
2. Use `/earthtransport` for progress. Search with `/etfind Riga`, `/etfind Tukums` or `/etfind EVRA`. Open [Latvia.html](Latvia.html) offline to search, pan, zoom and copy travel commands. The map shows the plan. The in-game search also reports the generator's saved status.
3. Use an account with teleport permission to travel. Give the native generators time to survey and build new areas. Landing points target planned centres and may be a short walk from adjusted sites. Bring your own train or plane.

| Place in the prepared save | Travel command |
|---|---|
| Rīga Centrālā | `/earth tp 56.946530 24.122512` |
| Vagonu parks | `/earth tp 56.944258 24.156159` |
| Rīga airport | `/earth tp 56.920752 23.970711` |
| Liepāja airport | `/earth tp 56.507958 21.094344` |
| Tukums II | `/earth tp 56.959664 23.115288` |
| Daugavpils | `/earth tp 55.874431 26.528764` |

## What changes

This server patch keeps Earth, World Railways and Airfields installed. It supplies a fixed Latvia plan in a **new Earth 1:10 world** with **Earth Transport · Latvia** enabled. The two generators' random networks are suppressed worldwide in that world. Outside Latvia there is no planned transport. Keep the patch installed for the life of the save. The Rīga pilot has the same mod ID and a different network. Keep its profile separate.

**Ruins and lore structures are off throughout the Latvia world.** At server startup the patch filters vanilla surface and underground ruins, gates, Arctic supplies, buried treasure and the repurposed trader group from the in-memory structure list. It sets ruined village chance to zero and skips story location and dungeon generation. Ordinary traders, natural formations, hostile creatures and temporal settings retain their normal rules. Rail sites use intact templates and airfields use kept condition. The patch does not erase structures from existing saves or control extra structure mods.

The prepared save includes eight rail sites, five connecting sections and two airfields. In a fresh build the patch queues Rīga airport and the three Rīga sections. Native generators handle other construction during exploration. Terrain, water, template clearance and other obstacles can cause shifts, detours or rejected sites. The generator can reject an initial survey and try another location.

## Coverage and accuracy

The catalogue contains 138 stations, 62 halts and 6 additional named stops. Of these, 202 are on the main graph and four belong to the separate Ventspils museum railway. The plan adds 261 intermediate sites for bends and manageable job lengths plus 8 border endpoints. These use real generator templates and may appear as extra stations. The 477 sections follow approximately 1,704 km of mapped alignments. Parallel tracks and shared approaches are simplified. Some bypasses, sidings and yard tracks are omitted. Narrow-gauge lines use the same game gauge as the rest.

The 59 airfields include all 55 Latvian small, medium and large airports in the OurAirports snapshot plus four OSM airstrips. The plan excludes closed records, heliports, balloonports and water bases. Runways use cardinal directions and lengths of 250–400 blocks. To clear rail and airfield footprints, 13 planned airfield centres moved by up to 380 blocks. Named railway sites moved by up to about 101 blocks before terrain surveys. The data cannot guarantee every real-world facility is current or represented.

The patch uses Earth's geometry to project each point and checks the reverse projection. Harmony intercepts the generators' site, section and direction lookups. When World Railways starts a line, the patch matches the two surveyed station exits to the line and asks its route planner to stay within successively wider corridors of 10, 20 and 36 blocks. Approaches have extra space. If all three attempts fail, the native planner can use its full search area. Original obstacles stay in effect.

## Verification on Vintage Story 1.22.8

The [offline audit](tests/Audit.txt) checks catalogue identities, graph connectivity, directional exits, boundaries and airport coverage. During [generation](tests/Generation.txt) and [reload](tests/Reload.txt), all 1,011 site and section lookups resolved. The dedicated server found paths in both directions on all five sampled connections. After reload it queued zero rebuilds, verified rail blocks at 401 of 401 graph nodes and sampled runway paving at three points each at Rīga and Liepāja. It reported 14 structure groups removed, zero remaining ruin entries, zero village chance and zero weathered transport sites. Story and dungeon hooks both ran. No test mods are in the play profile.

| Tested section | Mean offset in blocks | Maximum | Planner |
|---|---:|---:|---|
| Rīga Centrālā – Vagonu parks | 11.4 | 19.9 | 20 |
| Zemitāni – Vagonu parks | 68.3 | 122.4 | 20, wide approach |
| Vagonu parks – Jāņavārti | 26.2 | 56.8 | 36 |
| Tukums II – Tukums I | 2.5 | 7.0 | 10 |
| LV · 390 – Daugavpils | 48.9 | 70.3 | Native fallback |

Offsets measure horizontal distance from planner points to the projected source trace in game blocks. They exclude station interiors. These five sections give examples only. The rest of the country has not been built and inspected end to end. No client driving or flight test was performed.

## Install or rebuild

For another disposable profile, use the seven original mod ZIPs in [versions.json](../versions.json) and [earthtransport_0.2.0.zip](dist/earthtransport_0.2.0.zip). Tested with Earth 2.2.1, Cylinder World 1.1.2, Hydrology 0.6.2, Rust & Railroads 3.2.0, RnR World Railways 0.42.0, Vintage Planes 0.2.42 and Airfields 0.2.12. Match [Latvia-WorldConfig.json](Latvia-WorldConfig.json) when creating a world. This file supplies server WorldConfig values. It is not a mod. Hooks depend on the tested versions' method signatures and structure codes.

From the EarthTransport directory run `./latvia/Build.ps1` with PowerShell 7, a .NET SDK, the game installed under AppData and the dependency ZIPs in `.work/mods`. The current build produces 0.3.0. Keep the archived 0.2.0 ZIP for the earlier save. Add `-Test` to compile the small probe or `-Full` to compile the full lab probe. Both remain separate from the patch.

## Data and attribution

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Geofabrik Latvia extract](https://download.geofabrik.de/europe/latvia.html), snapshot 2026-12-23 21:21:27 UTC. The adapted databases [latvia.json](data/latvia.json) and [border.json](data/border.json) are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Airport and runway data also use [OurAirports](https://ourairports.com/data/) public domain CSV files. The [Latvian open data station list](https://data.gov.lv/dati/dataset/dezlcela-stacijas-un-pieturas-punkti) was a historical cross-check only.

To reconstruct the input use Python 3.12 with osmium 4.4.0, shapely 2.2.0, scipy 1.18.1, networkx 3.7 and numpy 2.5.5. Put the extract in a scratch folder as `latvia.pbf` alongside `airports.csv` and `runways.csv`. Input checksums are in [inputs.sha256](inputs.sha256). From the EarthTransport directory run the following with the scratch path in `$inputs`.

```powershell
$env:PYTHONUTF8 = '1'
foreach ($step in 'extract','areas','compile','outline','audit') {
    python "latvia/$step.py" $inputs
    if ($LASTEXITCODE) { throw "Failed at $step" }
}
python latvia/map.py
```

The compiler uses station catchments on the mapped rail graph, penalizes service lines, trims redundant routes and assigns distinct approach directions. Shared junction adjustments in Rīga, Jelgava and Daugavpils depend on this snapshot's numbering. Recheck them, missing corridors and audit expectations before switching inputs. Keep changed catalogues out of existing saves because cell IDs identify saved sites.
