# Earth Transport 0.7.1 · Baltic railways and airfields

[Play Baltics](Play%20Baltics.cmd) · [Offline atlas](Baltics.html) · [Build and test notes](Build.md) · [Release checks](results/review.json)

Close Vintage Story, run **Play Baltics.cmd**, then choose **Singleplayer → Latvia 1-10 | Earth Transport**. The original world name still says Latvia. The launcher uses the separate profile at `D:\VintageModding\EarthTransport\Baltics-0.7.1` and expects `Saves\Baltics.vcdbs` there. Sign-in may be required. Bring your own train or aircraft.

## Plan a trip

For a short first run, try `/etfind Muzejs` and use the returned `/earth tp` command. Follow `/etroute Muzejs > Kalns` for 667 blocks on the Ventspils museum line. At Kalns, head south past the platform to the turntable.

| In chat | What it gives you |
|---|---|
| `/earthtransport` | Counts of placed sites, sections and airfields |
| `/etfind Liepaja` or `/etfind EYVI` | A station or airport lookup and teleport command |
| `/etroute Riga > Tartu` | A route over live rails with changes at Āraiši, Cēsis, Lode and Valmiera |
| `/etdepots` | Each candidate's evidence, facility type and installation status |

Start a new route at each change. You may need to reverse or switch platforms. Labels like **LT · 308** identify intermediate routing points. In the [atlas](Baltics.html), use **Trace route** for a preview and select a depot to see its service tracks and controls. Check `/etroute` for changes before driving.

## Refuel and turn a short locomotive

| Station | Direction from platform | Turning facility | Evidence |
|---|---|---|---|
| Kalns | South | Turntable | Mapped in OpenStreetMap, 35 m from the station point |
| Muuga | East | Turntable | Mapped in OpenStreetMap, 202 m from the station point |
| Kybartai | West | Reversing triangle | Inferred from the size of the terminal yard |
| Liepāja | West | Reversing triangle | Inferred from the size of the terminal yard |

The map distances describe the source records. All four track layouts, water towers and coal stages are designed for play. The two triangles are suggestions from local rail data. Their existence in the real yards is unconfirmed. Terrain or existing blocks ruled out Musta, Kaunas, Bugeniai and Ventspils-1.

**Water and coal.** Stop the engine under the water tower, 52 blocks from the station centre. Wait for the boiler to take water. Position the **tender** under the coal stage 16 blocks farther along. The Rocket's firebox cannot take coal directly from the stage. Supplies persist and need refilling when empty.

**Turntable.** Uncouple the engine. Drive slowly onto the bridge and stop in the centre with the whole engine aboard. Use the crank beside the approach four times in the same direction, waiting for each movement to finish. Once the bridge lines up again, drive forward towards the station.

**Triangle.** Both triangles have a straight tail to the west and a side tail to the north. Each has about 24 blocks beyond the switch. Use a short uncoupled engine and operate the stands only when clear of the switches.

1. Set the near switch straight. Drive west past the far switch and stop clear of it before the buffer.
2. Set the far switch for the curve. Reverse onto the north tail and stop beyond the side switch.
3. Set the side switch for the arm nearest the station. Drive forward around the curve to the platform. Reset the far switch for straight running.

## Coverage and limits

The prepared save contains all **519 named rail sites, 1,205 sections and 160 airfields** in this plan. The main network connects 512 named sites with changes. The Ventspils museum line (4) and Gavys railway (3) run separately. The game also counts 676 intermediate and border sites. Some real tracks are omitted and stations or runways can shift to fit terrain.

| Country | Named rail sites | Airfields |
|---|---:|---:|
| Latvia | 206 | 59 |
| Estonia | 140 | 35 |
| Lithuania | 173 | 66 |

On a Vintage Story 1.22.8 dedicated server, the router found a path over every section in both directions. The [movement tests](results/Drive.json) used a Rocket and its tender separately at the four depots. The lab supplied speed and switch commands. Player controls, coupled trains, end-to-end driving and flights remain untested. You may see graded ground where the lab removed earlier depot prototypes.

For a **fresh world**, install the [patch ZIP](dist/earthtransport_0.7.1.zip) and [seven matching mods](../versions.json), use the [Earth 1:10 settings](../latvia/Latvia-WorldConfig.json) and enable **Earth Transport · Baltics with mapped depots**. This disables random rail and airfield placement worldwide, ruins, ruined villages, story locations and lore dungeons. Lore creature settings stay unchanged. Fresh generation can skip sites and lacks the lab repairs in the prepared save. Keep older saves on their original builds.

[Sites](results/sites.csv) · [Sections](results/sections.csv) · [Journeys](results/journeys.csv) · [Airfields](results/airfields.csv) · [Turning checks](results/turning.csv)

The atlas and [adapted databases](data/) use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Geofabrik supplied the [Latvia](https://download.geofabrik.de/europe/latvia.html), [Estonia](https://download.geofabrik.de/europe/estonia.html) and [Lithuania](https://download.geofabrik.de/europe/lithuania.html) extracts. [OurAirports](https://ourairports.com/data/) supplied public domain airport and runway records. The [Latvian station list](https://data.gov.lv/dati/dataset/dezlcela-stacijas-un-pieturas-punkti) served as a historical cross-check.
