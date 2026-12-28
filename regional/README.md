# Earth Transport 0.4.0 · Latvia and Valga

**Ready for a staged expansion into the Baltics.** This release contains Latvia and one working continuation into Estonia. No other Estonian lines or airports are included.

## Play on this PC

1. Close Vintage Story. Run [Play Latvia and Valga.cmd](Play%20Latvia%20and%20Valga.cmd). Choose **Singleplayer → Latvia 1-10 | Earth Transport**. The profile uses about 6.6 GiB in `%LOCALAPPDATA%\EarthTransport\Regional-0.4.0`. You may need to sign in.
2. Open the [offline route planner](Regional.html). Select **Border crossing** for Lugaži–Valga. The orange overlay follows the sections selected by the route finder. Grey tracks show station interiors. Toggle **Built track** to compare the line to the brown source trace. Use **Clear** to return to the network.
3. Use `/etfind Lugazi` or `/etfind Valga` to get a teleport command based on the surveyed position. Teleporting requires permission. Bring your own train or aircraft.

| Command | Use |
|---|---|
| `/earthtransport` | Show how much of the selected network has been built |
| `/etfind EVRS` | Locate Spilve Aerodrome |
| `/etroute Lugazi > Valga` | Check the direct cross-border route, about 666 blocks from station to station |
| `/etroute Valga` | Find a route from Rīga Centrālā using the current rail graph |
| `/etroute Jelgava > Valmiera` | Check a trip from any named station to another |

The tested trip from Rīga is **Rīga Centrālā → Āraiši → Cēsis → Lode → Valmiera → Valga**. Start a new route at each change. A change can involve reversing, moving to another platform or taking another train. A direct train may take a long detour. The live command can find options beyond the offline planner's set of tested journeys. The museum railway uses Muzejs as its own hub.

## What passed

| Check | Saved result |
|---|---|
| Named stops | 206 in Latvia plus Valga. All 203 main-network stops and four museum stops are reachable within their networks |
| Through journeys | 140 of the 202 destinations from Rīga are direct. The other 62 require changes. The longest tested itinerary needs 13 changes |
| Rail generation | 476 rail sites and 478 sections. All 952 earlier Latvian rail records retained their positions, names and line nodes |
| Reload | 26,269 rail nodes checked in 9,783 saved chunk columns. No missing blocks. All 956 adjacent directions and 142 additional leg searches passed |
| Route command | 410 hub journeys and returns passed the live route handler. Tested a disconnected network, same station and invalid input separately |
| Vehicle | A Rust & Railroads coach traversed all 22 segments between the border yard's eastern exit and Valga's western exit in both directions, about 37.5 seconds each way |
| Airfields | All 59 placed. All 14,382 sampled runway centreline positions had solid blocks. This check excludes the outer four blocks at each end |
| World generation | A fresh server generated the border yard, Valga and the joining line. Reloading the prepared server without the generation probe queued no construction. Surface and underground ruins, ruined villages, story locations and lore dungeons stayed disabled |

The vehicle test used a disposable server copy. It supplied a speed of seven blocks per second and let the mod move the coach. There was no player driver, powered locomotive, traffic test or flight test. The vehicle was never added to the playable save. The command tests exercised the server handler, not a client chat window.

## Remaining limits

The network follows the existing simplified OpenStreetMap alignments. Across all sections the median offset was **8.2 blocks**, the mean was 19.7 and 73.4% of the samples were within 20 blocks. Ten sections average over 100 blocks away. The worst point is 272 blocks away on Sarkandaugava–Brasa. The added border section averages 12.9 blocks and peaks at 21.2. The [section table](results/sections.csv) uses this release's ordering. Compare versions by the native key, since the L numbers can change.

The 14 previously unsuccessful airfields required 24 attempts on an unplayed lab copy. The survey could reconsider terrain already loaded in this test world. It retained native reservations, grading, water and foreign-structure checks and added clearance from the saved track nodes. Some runways changed axis or moved. The largest final offset among these 14 was 270 blocks. The [airfield results](results/airfields.csv) list the measured offsets.

The prepared world contains these repairs. The [patch ZIP](dist/earthtransport_0.4.0.zip) by itself builds on exploration, so a fresh world can differ. Use the [seven existing dependency mods](../versions.json) with Vintage Story 1.22.8 and [Earth 1:10 settings](../latvia/Latvia-WorldConfig.json). Enable **Earth Transport · Latvia and Valga** during creation. The selected world suppresses the two generators' random networks worldwide. Keep older saves and layouts on their matching patch versions. No automatic migration for played worlds is included.

## Evidence and expansion

[Readiness and country packs](Expansion.md) · [Summary](results/summary.json) · [Live directions](results/live.json) · [Journeys](results/journeys.csv) · [Route searches](results/route-search.csv) · [Stations](results/sites.csv) · [Motion](results/motion.json) · [Runway materials](results/runways.json) · [Release checks](results/release.json)

The [adapted regional database](data/network.json), [border trace](data/valga.json), route maps and measurement tables use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The crossing uses 54 points on seven OSM ways from the same [Geofabrik Latvia extract](https://download.geofabrik.de/europe/latvia.html) as the original network. [OurAirports](https://ourairports.com/data/) supplied public-domain airport data. See [source details](../latvia/README.md#data-and-attribution) and [checksums](../latvia/inputs.sha256).
