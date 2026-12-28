# Earth Transport 0.5.0 · Baltic preview

[Open the offline atlas](Baltics.html) · [Play the prepared preview](Play%20Baltics.cmd) · [Patch ZIP](dist/earthtransport_0.5.0.zip)

## Play on this PC

Close Vintage Story and run **Play Baltics.cmd**. Open **Singleplayer** and select **Latvia 1-10 | Earth Transport**. The inherited world name still says Latvia. This launcher uses its own copy under `%LOCALAPPDATA%\EarthTransport\Baltic-0.5.0`. You may need to sign in. Older Latvia and Valga profiles remain separate.

Start with `/etfind Valga` or `/etfind Turmantas` to get an Earth teleport command. In the atlas, search for a place or airport code and use **Copy command**. Teleporting requires permission. Bring your own rolling stock or aircraft.

| Try in chat | What to expect in the prepared world |
|---|---|
| `/earthtransport` | See placed sites and the size of the full plan |
| `/etroute Valga > Antsla` | Direct Estonian service |
| `/etroute Riga > Tartu` | A longer cross-border journey with changes |
| `/etroute Riga > Joniškis` | A Lithuanian run via the Meitene crossing |
| `/etroute Riga > Turmantas` | The crossing used in the coach test |
| `/etroute Tallinn > Tondi` | Local test of the Tallinn junctions |
| `/etroute Vilnius > Oro uostas` | Local test of the Vilnius airport railway |
| `/etfind EETN` or `/etfind EYVI` | Locate the Tallinn or Vilnius runway |

The game route finder checks the current rail graph. Start a new route at each change. A change can mean reversing, changing platforms or using another train. A direct service can take a long detour. The atlas highlights the shortest mapped path in orange. Its directions, when available, come from the lab router and can use a different path. Blue sections have been tested individually in both directions. Brown lines show mapped traces. Click **All** to reset the map.

## Scope

| Country | Named rail sites in plan | Airfield candidates | Named sites built | Airfields built |
|---|---:|---:|---:|---:|
| Latvia | 206 | 59 | 206 | 59 |
| Estonia | 140 | 35 | 19 | 3 |
| Lithuania | 173 | 66 | 7 | 3 |
| **Total** | **519** | **160** | **232** | **65** |

The catalogue includes 31 named yards, 668 additional loop and border sites and 1,197 rail sections. It preserves the original Latvia–Valga layout. The main planned railway serves 512 named sites. Four Ventspils museum stops and three sites on the small Gavys line use separate networks.

The [release checks](results/review.json) passed on all **534 placed sections**, including 56 new ones. The router confirmed both directions on every section and the final restart found all 29,176 rail nodes on disk. The new sections had a median offset of 10.4 blocks from their source traces. The 95th percentile was 74.6 blocks and the worst sample was 189.9 blocks away. Across all 1,197 planned sections, 663 still need generation and validation.

The preview extends Valga to **Tartu**, **Kirsi** and **Antsla** and continues all four mapped Latvian crossings into Lithuania to **Joniškis**, **Mažeikiai**, **Rokiškis** and **Turmantas**. Tallinn, Lilleküla, Kitseküla and Tondi form a separate test area. Vilnius, Pavilnys and Oro uostas form another. **The capital areas still need the connecting trunk sections to Rīga.** Unexplored sections can generate as you travel. The game can shift or reject sites. No full-world generation guarantee is implied.

The prepared world adds runways at Tallinn, Tartu, Antsla, Vilnius, Kaunas and Rokiškis. All 65 placed runways have saved centreline samples. No flight test was performed. The [coach trial](results/motion.json) supplied speed to a coach in a disposable fresh-world copy. It traversed all 13 track segments from the Latvian border yard to Turmantas and back. There was no player driver.

## Installation and limits

The launcher is the easiest way to use the tested repairs. For a separate **new** world, use the [patch](dist/earthtransport_0.5.0.zip) and [seven dependencies](../versions.json) on Vintage Story 1.22.8. Use [Earth 1:10 settings](../latvia/Latvia-WorldConfig.json) and select **Earth Transport · Baltics (preview)**. The internal setting remains `earthTransportLatvia` for compatibility. Random rail and airfield placement is suppressed worldwide in the enabled world. Vanilla ruins, ruined villages, story locations and lore dungeons remain disabled. The patch leaves lore creature settings alone.

Keep any existing played world on its matching patch. The production mod rejects a mismatched layout. The controlled lab used extra steps to reopen trimmed endpoints, rebuild missing blocks, reconnect approaches and adjust the angle of one rail at Tondi. A new world generated from the ZIP can differ from this prepared copy.

## Data and evidence

[Build instructions and methods](Build.md) · [Release review](results/review.json) · [Source coverage](results/coverage.json) · [Stations](results/sites.csv) · [Sections](results/sections.csv) · [Airfields](results/airfields.csv) · [Runway samples](results/runways.json) · [Live directions](results/live.json) · [Journeys from each hub](results/journeys.csv)

The [adapted database](data/network.json), map and measurements use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The extracts come from Geofabrik for [Estonia](https://download.geofabrik.de/europe/estonia.html), [Lithuania](https://download.geofabrik.de/europe/lithuania.html) and [Latvia](https://download.geofabrik.de/europe/latvia.html). [OurAirports](https://ourairports.com/data/) supplied airport and runway records. See the [original Latvian survey](../latvia/README.md#data-and-attribution) for additional sources.

