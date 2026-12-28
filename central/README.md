# Earth Transport 0.9.0 · Poland and the first four crossings

[Offline atlas](Central.html) · [Server patch](dist/earthtransport_0.9.0.zip) · [Bulk generation status](Check%20Progress.cmd) · [Build guide](Build.md) · [Server lab](Lab.md)

## Play

Close Vintage Story and run [Play Central.cmd](Play%20Central.cmd). Choose **Singleplayer → Central trial**. This isolated 1:10 demo is stored under `D:\VintageModding\EarthTransport\Central-Borders-0.9.0`. It starts around Rīga. The four border samples and starting area are separate parts of this save. Use `/etfind` and the returned `/earth tp` command to reach each sample. The larger generation lab has its own world. The demo has no FullCheck or VS-Lab probe.

| What to try | In-game command |
|---|---|
| Cross the Neisse | `/etroute Görlitz > Zgorzelec` |
| Cross the Oder | `/etroute Frankfurt (Oder) > Słubice` |
| Reach the Czech approach | `/etroute Chałupki > Bohumín přednádraží` |
| Try the compact mountain stations | `/etroute Skalité-Serafínov > Zwardoń` |
| Find a tested runway | `/etfind EPWA`, `/etfind EDDC`, `/etfind CZ-0154` or `/etfind LZZI` |

The [demo restart report](results/borders.json) covers 13 sections with 26 successful directional checks, 756 saved rail nodes and 1,674 non-air surface samples across six airfields. The first restart exposed 84 missing rail blocks. The railway mod rebuilt nine sites and lines before the final restart, which found none missing. Tests used the dedicated server. The extra Spilve Aerodrome near Rīga was skipped in this fresh demo. It is present in the earlier full Baltic save.

The four international sections have maximum saved horizontal offsets of 15.58 blocks at Görlitz, 49.50 at Frankfurt, 77.51 at Bohumín and 12.08 at Skalité. Across all 13 sections the median is 13.12 and the 95th percentile is 51.90. A tighter grid for short approaches reduced Zgorzelec Miasto’s 808-block grade loop to 213 blocks. The maximum departure there fell from [159.87](results/borders-before.json) to [54.36](results/borders.json) blocks.

The [continuation audit](results/approaches.json) covers a separate copy of the Baltic and northeast Poland network. All 28 directional searches passed on 14 selected sections. The full disk check found all 67,035 rail nodes, with non-air samples on 162 runways. For those 14 sections the median offset was 20.66 blocks and the 95th percentile was 103.29. The largest departure was 129.32 blocks between Białystok Starosielce and Białystok Zielone Wzgórza. Bulk generation continues separately on that copy.

Use Vintage Story 1.22.8 with the [pinned dependencies](../versions.json). For a new world, install the ZIP as a server mod, choose Earth 1:10 and enable **Earth Transport · Central Europe** in world customization. The regional patch replaces random transport placement worldwide for that world. World Railways and VP Airfields still survey the terrain and build the actual infrastructure. Vanilla ruins, ruined villages and lore structures are disabled. The lore creature settings are unchanged.

Keep earlier worlds on their original launchers. The 0.8.0 world is still available through [Play Europe](../europe/Play%20Europe.cmd). Only the lab can migrate an unplayed copy to the new layout. The production patch refuses a mismatched transport revision.

Use `/etfind NAME` to get the location, generation status and a teleport command. Travel to unexplored areas to trigger the generators. Allow terrain and nearby stations to finish before asking `/etroute FROM > TO` for a live route. `/earthtransport` reports built sites separately from the catalogue. `/etdepots` reports actual turning facilities.

## Coverage

| Area | Named rail sites | Airfields | Scope |
|---|---:|---:|---|
| Estonia, Latvia and Lithuania | 519 | 160 | Existing Baltic network |
| Poland | 3,510 | 335 | National compilation, including the earlier pilot |
| Germany | 27 | 4 | Görlitz to Dresden Hbf and the Oder crossing to Frankfurt (Oder) |
| Czechia | 4 | 3 | Chałupki via Bohumín to Ostrava hlavní nádraží |
| Slovakia | 20 | 1 | Zwardoń via Skalité to Žilina |

The totals include 4,080 named sites, 2,668 additional track or border points, 6,953 rail sections and 503 airfields. Airport counts cover eligible airfields in the compiled data. They do not establish complete real-world inventories or successful in-game surveys. The atlas marks the 0.8.0 baseline separately from the new plan. Its route traces show connections in the catalogue. Native switch directions and platform changes can affect journeys in a save.

The [independent audit](results/catalog.json) checked all 5,699 added sections. All 51 named stops beyond Poland are connected to the main group in the plan, along with 3,333 Polish sites. The [29 separate Polish groups](results/separate.csv) contain 155 narrow-gauge stops, 10 standard-gauge tourist stops and 12 other standard-gauge sites where the active source network has a break. Line 291 includes a mapped construction gap. Construction and removed ways occur on line 108, where a continuous connection could not be confirmed. No fictitious connectors have been added. Gameplay uses standard gauge throughout, including the 32 new sections with more than one source gauge.

The [Polish unmatched list](results/poland-unmatched.csv) includes 90 source records after matching and alias resolution. These include 58 without eligible nearby rail, 22 isolated records and 10 platform merges. Some source objects are duplicate platforms. The [combined list](results/unmatched.csv) also includes records outside the four foreign corridors.

## Accuracy and testing

The plan lies within 20 projected blocks of 97.45% of mapped Polish main-line length and 90.27% of branch length. This uses the length of individual mapped ways, including parallel tracks. In the reverse direction, the largest distance from 496,094 samples of the new planned traces to the nearest mapped rail is 4.66 blocks. These checks measure different things. They cannot establish that an engine will follow every curve after construction.

Native generation shifts sites and can detour around terrain, grade limits, other tracks and reservations. The saved-world tests sample chords between rail nodes at intervals of at most four blocks against **that section's own trace**, including approaches. They also check reciprocal graph edges, restart persistence and native route searches in both directions. The runway survey checks for surfaces under the centreline. There is no claim of a complete drive or flight test.

The [runway survey overrides](data/surveys.json) keep Warsaw Chopin’s terminal west of its runway to clear the railway station. At Žilina the successful in-game survey moved the runway 64 blocks east and 36 south to clear water and steep terrain. Both retain their source coordinates for comparison.

The [turning-facility inventory](data/facilities.json) has 40 candidates. Eleven use mapped turntable evidence, two use other mapped reversal evidence and 27 use yard size and track connectivity. Terrain and clearance determine which can be installed. See the [screening decisions](data/screening.csv).

Rail and boundary data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL. See [sources and extraction notes](sources.md) for Geofabrik snapshots, [OurAirports](https://ourairports.com/data/) and provenance.
