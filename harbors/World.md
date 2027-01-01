# World harbor preview · Earth Transport 0.13.0

The [port catalogue](data/world/README.md) supplies 3,696 mapped sites. The patch surveys nearby sites as players explore. The world starts without prebuilt piers. A survey can defer construction if the water is shallow, a bank is blocked or another structure needs the space. At sites without an OpenStreetMap shoreline candidate, the survey can follow water into up to two overlapping neighboring areas. This allowed Hamburg to clear a protected railway corridor.

A single location can have dry land in one survey and deep water in the next. When the first survey contains fewer than 2,000 deep cells, the generator can recheck the two areas together, up to 480 × 288 blocks. It looks for a four-block channel first. Only when that yields no layouts does it try a three-block approach. Ordinary surveys retain the original four-block minimum. The combined search allows a pile-supported pier up to 320 blocks long to reach navigable water without dredging. Actual terminal shapes and pier lengths can differ substantially from the real waterfront.

[Download the preview ZIP](https://github.com/Homie-Hills/EarthTransport/raw/refs/heads/main/harbors/dist/earthtransport_0.13.0.zip) and use a fresh 1:10 Earth world with [the usual dependencies and transport setting](../README.md). To build from source, run `./latvia/Build.ps1 -Harbors`. Keep only the player ZIP in the test profile alongside its dependencies.

The preview ZIP has SHA-256 `108c8ef3769fe8f33780d3eb8181dad0a47494ae8621200ccd07a353528b1c80`.

- Use `/etharbor US 2` for the second page of US ports. A country page shows up to 12 sites.
- Use `/etharbor Sydney` to see possible matches. Search pages show up to five sites. Use the listed ID when names repeat.
- Use `/etharbor wpi16300` for San Francisco. Visit the survey point or request construction as an administrator with `/etbuild harbor wpi16300`.
- Repeat the lookup for the actual pier location and additional berths. Use the [boarding instructions](README.md) at the marker.
- A **shallow approach** in the lookup marks a three-block minimum. We tested the unarmed Ships 0.1.7 caravel in controlled conditions. A different vessel, rough weather, later ice or another mod can change clearance.

## In-game checks

Across five trials, 24 of 25 distinct ports generated. The final layout tested at each port accounts for 46 berths. All 51 caravel runs passed, including repeated runs at the same port. McMurdo remained deferred. These sites were deliberately selected and the results cannot predict success across the full catalogue.

These dedicated server trials used seed 715191, Vintage Story 1.22.8, Earth 2.2.1, Ships 0.1.7 and Sea 0.6.4 at 1:10. Each trial used a different development build.

| Trial | Purpose |
| --- | --- |
| [world](results/world) | Initial intercontinental sample with three Baltic controls |
| [second](results/world/second) | Shoreline search, inland lakes and protected railways |
| [shelf](results/world/shelf) | Combined water surveys and caravel trials in Toronto and Sydney |
| [coasts](results/world/coasts) | Fresh world with reeds and water lilies classified as replaceable vegetation, plus a repeat test of Rīga |
| [alternates](results/world/alternates) | Restart with a permanent ice check and five alternate port positions from Natural Earth |

The [alternate point rule](data/world/README.md) keeps the WPI position first. If the original survey fails, an exact name match can provide another area to inspect. At Mombasa the WPI position was in open sea. The Natural Earth point lies about 25 km away. Use the last column of the table to see this disagreement between the two sources. The bank offset from a survey point is a measure of placement relative to the input. It cannot establish the accuracy of the input itself.

Tests use a caravel launch at the marker, ladder access, a roughly 31-block maneuver out and back, and 36 heading checks per berth. The results apply to local maneuvers. The surveys do not check an entire voyage to sea. Trials with zero berths have no ship test. Multiple attempts at a site appear separately below. Summary distances use the latest trial for each site.

The [coasts restart](results/world/coasts/restore.json) restored all 11 berths and passed 23,086 block checks. Both Chicago and Sydney retained the shallow-water warning in the port lookup. A second measurement compared each reserved approach and basin against the recorded [depth measurements](results/world/coasts/depth.json). Chicago and Sydney had at least three water blocks throughout those areas, and the other nine berths had at least four.

The first trial reproduced all five baseline berths across Rīga, Tallinn and Klaipėda. After restart, 37,562 saved block checks passed across 25 berths. The 241-block Mettlach–Besseringen route remained available in both directions, with all 36 nodes restored. [Layout comparison](results/world/coasts/layout.json) matched the original 0.11.20 European catalogue for 23,433 station sites, 24,194 lines and 1,771 airfields, as well as the international control data. This checks planned geometry. Only the sampled route was tested for connectivity after restart.

The [rail and airfield control](results/world/coasts/rail.json) ran again during the alternate location surveys. Both routes returned 241 blocks, the airport was placed and all 36 nodes were present. The McMurdo surveys found permanent sea ice covering the proposed approaches. Water under ice no longer counts as an exposed water surface, so the planner left the site untouched.

The longest harbor callbacks were 2,170 ms in the second trial, 633 ms in the shelf trial, 367 ms in the coasts trial and 1,057 ms during the alternate location trial. These trials used different locations and workloads. Sampling and retries now pause between batches, but an individual world access or construction commit can still stall the server. These timings exclude other work on the same tick.

## Placement measurements

Run `python -X utf8 -B harbors/tests/world.py` from the repository root to verify the saved results and reproduce the table. Distances measure the pier bank in real-world metres. A reference position can be in the middle of a harbor. Neither distance measures error against a surveyed quay.

24 of 25 distinct sites built. 51 vessel checks passed across all trials. The latest test per site includes 46 berths.
Median bank offset from selected survey point 499 m, max 1749 m.
For 41 non-Baltic berths the median offset from the original WPI position was 1124 m, max 25800 m.

| Port | Trial | Berths | Bank to survey point (m) | Bank to original WPI (m) |
| --- | --- | ---: | ---: | ---: |
| San Francisco (US) | world | 3 | 459, 546, 680 | 1051, 1024, 1289 |
| Cape Town (ZA) | world | 3 | 257, 1023, 750 | 1984, 2400, 1214 |
| Kobe (JP) | world | 3 | 122, 340, 596 | 163, 339, 581 |
| Auckland (NZ) | world | 3 | 299, 605, 518 | 1124, 963, 1647 |
| Santos (BR) | world | 3 | 223, 518, 614 | 3411, 3434, 3474 |
| Reykjavik (IS) | world | 2 | 302, 242 | 352, 244 |
| Rotterdam (NL) | world | 3 | 475, 500, 577 | 475, 500, 577 |
| Sydney (AU) | world | 0 | — | — |
| Mcmurdo Station (AQ) | world | 0 | — | — |
| Rīga (LV) | world | 2 | 303, 441 | — |
| Tallinn (EE) | world | 2 | 199, 277 | — |
| Klaipėda (LT) | world | 1 | 319 | — |
| Sydney (AU) | world/second | 0 | — | — |
| Mcmurdo Station (AQ) | world/second | 0 | — | — |
| Toronto (CA) | world/second | 0 | — | — |
| Chicago (US) | world/second | 0 | — | — |
| New York City (US) | world/second | 3 | 198, 540, 850 | 198, 540, 850 |
| Keppel - (East Singapore) (SG) | world/second | 2 | 1096, 1226 | 2268, 2388 |
| Hamburg (DE) | world/second | 1 | 1749 | 1749 |
| Toronto (CA) | world/shelf | 2 | 508, 587 | 508, 587 |
| Chicago (US) | world/shelf | 0 | — | — |
| Sydney (AU) | world/shelf | 1 | 1353 | 1353 |
| Mcmurdo Station (AQ) | world/shelf | 0 | — | — |
| Chicago (US) | world/coasts | 1 | 1202 | 1202 |
| Mcmurdo Station (AQ) | world/coasts | 0 | — | — |
| Sydney (AU) | world/coasts | 1 | 246 | 246 |
| Toronto (CA) | world/coasts | 2 | 494, 557 | 494, 557 |
| Mombasa (KE) | world/coasts | 0 | — | — |
| Manaus (BR) | world/coasts | 1 | 1020 | 1020 |
| Honolulu (US) | world/coasts | 2 | 446, 498 | 457, 488 |
| Hong Kong (HK) | world/coasts | 2 | 496, 1051 | 3098, 3708 |
| Rīga (LV) | world/coasts | 2 | 303, 441 | — |
| Mcmurdo Station (AQ) | world/alternates | 0 | — | — |
| Mombasa (KE) | world/alternates | 2 | 771, 1035 | 25377, 25800 |
| Poti (GE) | world/alternates | 1 | 187 | 5756 |
| Jizan (SA) | world/alternates | 1 | 128 | 5614 |
| Ras Al Khafji (SA) | world/alternates | 1 | 566 | 5724 |
| Vanimo (PG) | world/alternates | 1 | 407 | 18029 |
