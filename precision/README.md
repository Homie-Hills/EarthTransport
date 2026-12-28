# Earth Transport 0.6.0 · Baltic accuracy preview

[Play the prepared world](Play%20Precision.cmd) · [Offline atlas](Baltics.html) · [Patch ZIP](dist/earthtransport_0.6.0.zip) · [Accuracy report](results/comparison.json)

Close Vintage Story, run **Play Precision.cmd** and select **Singleplayer → Latvia 1-10 | Earth Transport**. The inherited world name still says Latvia. The launcher uses a separate copy under `%LOCALAPPDATA%\EarthTransport\Precision-0.6.0`. Your previous worlds stay on their original builds. Sign-in may be required.

Try `/etfind Lilleküla` or `/etfind EYVI` for teleport commands. The atlas can also copy a command. Try `/etroute Tallinn > Tondi`, `/etroute Riga > Tartu` or `/etroute Vilnius > Oro uostas`. The in-game router checks built rails. Start a new route at each suggested change. Bring your own train or aircraft.

## What changed

The patch uses smaller native halt platforms with rotated through tracks and curved junction exits at 27 selected rail sites. This leaves room for nearby stops including Kirsi and Aardla. It follows six additional mapped freight approaches near Kopli, Vaivara, Maardu, Pakruojis, Utena and Alytus. Freight ends marked **F** are routing points. They do not increase the real station count.

The [matched comparison](results/comparison.csv) covers the same 56 Estonian and Lithuanian sections as 0.5.0. Error is measured in horizontal game blocks from built rails to that section’s mapped trace.

| Measure | 0.5.0 | 0.6.0 |
|---|---:|---:|
| Mean offset | 21.04 | 15.55 |
| Median offset | 10.44 | 9.65 |
| 95th percentile | 74.58 | 45.64 |
| Largest offset | 189.92 | 86.39 |
| Mean on seven short sections | 61.59 | 24.41 |
| Mean offset at 25 named stops | 31.94 | 15.39 |

Thirteen sections improved, 39 stayed identical and four had slightly larger mean errors. The largest remaining offset in this comparison is on Tartu–Aardla. The 478 original Latvia–Valga sections retained their measured geometry. The 11 extra test sections are reported separately.

[Planned coverage](results/coverage.json) within 150 metres of mapped branch tracks rose from 80.40% to 94.20% in Estonia and from 95.01% to 99.23% in Lithuania. Main-line figures stayed at 99.88% and 96.86%. The [gap list](results/gaps.csv) includes unrepresented routes around Vilnius and Kaunas and an Estonian freight connection. Proximity does not prove an individual track was built or connected.

## What is playable

| Area | Named sites built / planned | Airfields built / planned |
|---|---:|---:|
| Latvia | 206 / 206 | 59 / 59 |
| Estonia | 23 / 140 | 3 / 35 |
| Lithuania | 10 / 173 | 3 / 66 |
| **Total** | **239 / 519** | **65 / 160** |

The [release checks](results/review.json) cover 545 built sections in both directions. The other 660 sections are planned and may generate during exploration. Blue lines in the atlas show tested rails. Brown lines show source traces. The orange route follows the planned network. It can include unbuilt track.

The main connected area reaches 221 named sites with transfers. Tallinn and Vilnius are local test networks. Several freight tests are separate from the main network. The Ventspils museum line has four stops of its own. The small separate Gavys railway is still unbuilt. The patch leaves ruins, ruined villages, story locations and lore dungeons disabled.

### Can a locomotive turn around?

Most stations have no track arrangement to turn a locomotive end for end. The [switch audit](results/turning.csv) found seven candidates among 239 named sites. They are 524. kilometrs, Brasa, Jāņavārti, Krustpils, Lāčupe, Rēzekne-2 and Zemitāni. The compact Tartu and Lilleküla layouts lose that potential compared with 0.5.0. A simple loop may allow a run-around while the engine keeps facing the same way.

The atlas shows the local switch result for each built station. It does not check clear track length, rolling stock or actual shunting. No turntables were added. The [coach test](results/motion.json) used supplied speed on the Turmantas crossing in both directions. There was no engine turning test or flight test.

## Installation and evidence

For a separate new world, use the [seven pinned dependencies](../versions.json) and the patch with Vintage Story 1.22.8. Use [Earth 1:10 settings](../latvia/Latvia-WorldConfig.json) and select **Earth Transport · Baltics (preview)**. The patch suppresses random rail and airport placement worldwide in enabled worlds. Keep played worlds on their matching build. The prepared copy includes lab repairs to missing blocks and connections that fresh generation may still require.

[Build and test methods](Build.md) · [Stations](results/sites.csv) · [Rail sections](results/sections.csv) · [Airfields](results/airfields.csv) · [Runway checks](results/runways.json) · [Live route checks](results/live.json)

The [adapted database](data/network.json), maps and measurements use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Geofabrik supplied the [Estonian](https://download.geofabrik.de/europe/estonia.html), [Lithuanian](https://download.geofabrik.de/europe/lithuania.html) and [Latvian](https://download.geofabrik.de/europe/latvia.html) extracts. [OurAirports](https://ourairports.com/data/) supplied airport and runway records. See the [Latvian survey](../latvia/README.md#data-and-attribution) for additional sources.
