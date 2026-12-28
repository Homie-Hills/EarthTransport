# Latvia by rail · Earth Transport 0.3.0

**All 206 named stops are reachable within their respective networks.** Vintage Story 1.22.8 reloaded the generated save and Rust & Railroads found routes both ways on all 477 sections. This took a revised layout and a repair pass.

## Play the verified save

1. Close Vintage Story. Run [Play Latvia Network.cmd](Play%20Latvia%20Network.cmd), then open **Singleplayer → Latvia 1-10 | Earth Transport**. The separate profile lives in `%LOCALAPPDATA%\EarthTransport\Latvia-0.3.0`. Its save and Earth cache take about 6.5 GiB. You may need to sign in.
2. Open the [offline map](Network-revised.html). Select a station for its surveyed location, teleport command and tested journey from Rīga Centrālā or Muzejs. The built track and mapped routes can be switched on and off independently. Search for **L172** to see the largest detour. Enable **Loops and border sites** to see the extra yards.
3. Start at Rīga Centrālā with `/earth tp 56.946512 24.122489` if you have teleport permission. Use `/earthtransport` for status and `/etfind Jelgava` for a station lookup. Bring a train. No rolling stock or aircraft was spawned.

Try a direct trip to Jelgava, Daugavpils or Ventspils-1. For Valmiera, the tested itinerary is Rīga Centrālā → Āraiši → Cēsis → Lode → Valmiera. Set a new route at each intermediate stop. A change may require reversing, switching platforms or changing trains. The in-game route finder can take long detours even on direct journeys.

## What passed

| Test | Result |
|---|---|
| Named stops with a round trip to their hub, allowing changes | 202/202 on the main network and 4/4 on the Ventspils museum railway |
| Direct round trips from Rīga Centrālā | 140/201 destinations. The other 61 need changes |
| Direct round trips from Muzejs | 3/3 destinations |
| Additional intermediate and border rail sites | 269/269 placed |
| Continuous section chains with reciprocal edges | 477/477, zero gaps reported |
| Native route searches between adjacent sites | 954/954 passed |
| Native searches from or to a hub without a change | 286/408 passed |
| Additional transfer legs, both directions counted | 104/104 passed |
| Saved rail blocks | 26,234/26,234 found in 9,771 chunk columns. Coordinates matched the reloaded graph |
| Airfields | 45/59 built. Eight rejected and six skipped |

The museum line stays separate, as in the source data. The longest tested itinerary has 16 changes. Some are at generated intermediate yards such as LV · 354. The route checks do not demonstrate a train driving every curve, clearance under every bridge or a client flight.

## How closely the tracks follow the map

The 477 sections use about 1,704 km of source alignments. The median distance from a sample on a generated line to its own projected source trace was **8.2 blocks**. The mean was 19.7, 73.4% of samples were within 20 blocks and 95% were within 92.1 blocks. The median named station centre was 6.5 blocks from its mapped location. Mangaļi moved the farthest at 175.6 blocks.

| Section | Mean offset in blocks | Worst point |
|---|---:|---:|
| L172 · Sarkandaugava – Brasa | 145.6 | 272.0 |
| L177 · LV · 307 – Jāņavārti | 188.8 | 250.8 |
| L161 · Torņakalns – Bieriņi/Bērnu slimnīca | 125.2 | 226.4 |
| L166 · Vecāķi – Vecdaugava | 115.2 | 202.8 |
| L434 · Rēzekne-2 – Rēzekne 1 | 124.0 | 187.8 |

The revision improved connectivity at a small cost to alignment. On the [457 sections built in both runs](tests/results/comparison.csv), the mean offset rose from 17.95 to 18.70 blocks. The median changed from 8.02 to 8.03. In the final network ten sections averaged more than 100 blocks away. Yard clearances, cardinal station exits and sharp bends explain why the densest areas deserve a closer look. The measurement samples chords between saved rail nodes every four blocks or less and excludes station interiors.

## What broke and how it was repaired

* An approach opened a search area one cell past the edge of the terrain array near Brasa. The patch now respects the exclusive bounds.
* The [first national pass](tests/results/initial/summary.json) built 205 stops and 457 sections. Only 433 section chains passed both ways. A runway reservation blocked Krustpils. After [repairs to that layout](tests/results/baseline/summary.json), eight sections still could not fit.
* The revised catalogue adjusts 31 rail sites, uses five compact junctions and moves the Jēkabpils airfield reservation 96 blocks north. The patch tries the original planner inside 10-, 20- and 36-block corridors. Short, difficult approaches can use the native free route planner with a shorter straight lead. The mapped traces are unchanged.
* The revised run placed all 477 sections. Twenty initially had graph breaks. Rejoining station entrances left [one internal break](tests/results/revised-first/summary.json) on L118. A separate inspection found 151 missing rail blocks even though the generator reported zero gaps. The lab requested native rebuilds of 19 affected sites and lines, saved, then verified the world again. The saved copy matched the tested database byte for byte and passed SQLite's quick check.
* Six airfields had no sufficiently flat runway, one had excessive water and one had existing buildings. Five sites already had generated terrain. Spilve overlapped a railway reservation. The [airfield table](tests/results/revised/airfields.csv) retains the original reasons and the map explains each in English.

## Files and scope

[Summary](tests/results/revised/summary.json) · [Journeys](tests/results/revised/journeys.csv) · [Rail sites](tests/results/revised/sites.csv) · [Sections](tests/results/revised/sections.csv) · [Native searches](tests/results/revised/route-search.csv) · [Methods](tests/FullNetwork.md)

The [patch ZIP](dist/earthtransport_0.3.0.zip) uses the existing [seven dependency mods](../versions.json). The prepared save includes the lab's repairs. A fresh world with the patch builds as you explore and may produce different outcomes. Keep the Rīga pilot and Latvia 0.2.0 saves on their original layouts. No test probes are in the play profile. Ruins, ruined villages, story locations and lore dungeons remain disabled.

The [original data notes and attribution](README.md#data-and-attribution) apply to the [revised database](data/latvia-revised.json), maps and measurements. © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Geofabrik](https://download.geofabrik.de/europe/latvia.html), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Airfield records also use [OurAirports](https://ourairports.com/data/).
