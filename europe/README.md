# Earth Transport 0.8.0 · Baltics to Białystok

[Play Europe](Play%20Europe.cmd) · [Offline atlas](Europe.html) · [Route preview](results/Poland.png) · [Build notes](Build.md) · [Network checks](results/review.json)

Close Vintage Story, run **Play Europe.cmd** and choose **Singleplayer → Latvia 1-10 | Earth Transport**. The world kept its original name. This separate profile lives at `D:\VintageModding\EarthTransport\Europe-0.8.0`. Sign-in may be required. Bring your own locomotive or aircraft.

## Try the crossing

Use `/etfind Trakiszki` and follow the returned `/earth tp` command to visit the first Polish station. The route crosses from Lithuania near Mockava. It follows the mapped railway via Suwałki, Augustów and Sokółka to Białystok. Suwałki and Papiernia use short spurs off shared junctions. The atlas labels these forks **· J**.

| In chat | What to look for |
|---|---|
| `/etroute Vilnius > Białystok` | A route with the required changes. Start a new route at each change. |
| `/etfind EPSU` and `/etfind EPBK` | Suwałki and Białystok-Krywlany airfields |
| `/etdepots` | Turning facilities, their evidence and any installation problems |
| `/earthtransport` | Counts for this save |

In the atlas select **Trace route** for an overview. Use the in-game route command to check transfers. Some changes require reversing or changing platforms. Labels such as **PL · 42** are intermediate track points.

The [server route check](results/live.json) returned **56,259 blocks** from Vilnius to Białystok in both directions. Heading south, change at Kaunas, LT · 338, Kazlų Rūda, LT · 291 and LT · 280.

## Turn and service an engine

The local OpenStreetMap extract shows a [turntable](https://www.openstreetmap.org/way/220673720) 819 m from the Białystok station point. In the game its service track runs south from the platform. Stop the engine under the water tower and use a tender for coal. Uncouple, centre the short engine on the bridge and use the crank four times in the same direction, letting each movement finish. Drive forward towards the platform.

The [Baltic guide](../complete/README.md#refuel-and-turn-a-short-locomotive) covers Kalns and Muuga turntables and the Liepāja and Kybartai reversing triangles. All depots use game layouts and supplies. Mapped evidence takes priority. When equipment is absent from the map, a terminal needs at least 40 branching nodes and 15 km of service track within 850 m to qualify for an inferred triangle. The [screening table](data/screening.csv) shows all decisions. Terrain and platform clearance can rule out a candidate.

## Coverage

This save combines the [Baltic network](../complete/README.md) with **one corridor in northeastern Poland**. Its 27 new named rail sites include 13 stations, 12 halts and two yards. There are 22 new intermediate points, 49 new sections and two new airfields. All countries use one in-game gauge. Of the 103 mapped rail ways used for this extension, 96 carry a 1,435 mm gauge tag and seven carry 1,520 mm.

The prepared world contains 546 named sites, 698 intermediate or border points, 1,254 sections and 162 airfields. The main network has 539 named sites. Ventspils museum railway (four sites) and Gavys railway (three) remain separate. The data represent the selected network. Real railways, stations and airfields can be missing or displaced by terrain and layout constraints.

## Accuracy and testing

| Measure in projected game blocks | Baltic network | Polish extension |
|---|---:|---:|
| Median named site offset | 4.3 | 2.2 |
| Median track offset | 9.2 | 18.5 |
| 95th percentile track offset | 75.6 | 54.5 |
| Largest track offset | 381.0 | 114.6 |

Offsets measure horizontal distance to the corresponding projected source geometry. The Polish track generally deviates farther than Baltic track, with fewer extreme shifts. The widest Polish deviation is near Dąbrowa Białostocka. Białystok-Krywlany and Suwałki airfields are 0.5 and 70.3 blocks from their source points respectively.

Vintage Story 1.22.8 dedicated server checks found all 66,649 registered rail nodes and sampled 39,648 runway surface positions after restart. The native router passed all 2,508 directional section checks. Only 292 of the 1,086 hub journeys were direct. All 1,086 worked with changes, together with eight additional searches between Vilnius and Polish stops. All 1,205 previous sections retained their geometry.

[Movement tests](results/Drive.json) used scripted speed and switch commands. A Rocket took water, turned 180° and returned to the platform at all five depots. Its tender took coal separately. Player controls, coupled operation, full-length trips and flights remain untested.

For a fresh world, use the [patch](dist/earthtransport_0.8.0.zip), [seven pinned mods](../versions.json) and [Earth 1:10 settings](../latvia/Latvia-WorldConfig.json). Enable **Earth Transport · Baltics and northeast Poland**. The patch disables random rail and airfield placement worldwide, vanilla ruins, ruined villages, story locations and lore dungeons. Lore creature settings stay unchanged. Fresh generation can skip sites and lacks the repairs made on this prepared save. Keep existing worlds on their original versions.

[Rail sites](results/sites.csv) · [Sections](results/sections.csv) · [Journeys](results/journeys.csv) · [Airfields](results/airfields.csv) · [Source checks](results/catalog.json)

The atlas and [adapted databases](data/) use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See the [Geofabrik Podlaskie extract](https://download.geofabrik.de/europe/poland/podlaskie.html), [OurAirports](https://ourairports.com/data/) and [Baltic data credits](../complete/README.md).
