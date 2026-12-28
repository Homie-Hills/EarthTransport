# Central European transport sources

The railway, airfield and boundary data come from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The extracts use Geofabrik’s public snapshots from 26 December 2026.

| Cache key | Geofabrik region | OSM administrative boundaries | Source bytes |
| --- | --- | --- | ---: |
| PL | [Poland](https://download.geofabrik.de/europe/poland/index.html) | PL and PL-20 (Podlaskie) | 2,134,574,692 |
| CZ | [Czechia](https://download.geofabrik.de/europe/czech-republic/index.html) | CZ | 957,302,072 |
| SK | [Slovakia](https://download.geofabrik.de/europe/slovakia/index.html) | SK | 350,694,527 |
| SN | [Saxony](https://download.geofabrik.de/europe/germany/sachsen/index.html) | DE-SN | 271,130,282 |
| BB | [Brandenburg and Berlin](https://download.geofabrik.de/europe/germany/brandenburg/index.html) | DE-BB and DE-BE separately | 298,988,488 |

All five snapshots have an OSM replication timestamp of `2026-12-26T21:21:21Z`. The full Polish extract reproduces the 2,230 transport rows and the Podlaskie boundary from the earlier pilot. It also includes both pilot airfields, EPBK and EPSU.

[Geofabrik’s export boundaries](https://download.geofabrik.de/technical.html) include a buffer. Neighbouring extracts can share ways or contain stations outside their region. The JSON files retain these rows for cross-border connections. Use the administrative polygons to assign stations and deduplicate overlapping features by OSM type and ID. The PL cache covers all of Poland. The separate [Podlaskie pilot](../europe/data/source.json) used the smaller regional extract.

## Rebuild the cache

Run from the EarthTransport project root. The tested environment uses Python 3.12, osmium 4.4.0, requests 2.34.2 and Shapely 2.2.0.

```powershell
$py = "$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
$cache = 'D:/VintageModding/EarthTransport/central'
& $py -B central/source.py $cache PL CZ SK SN BB
```

Pass a single key to process one region. [source.py](source.py) checks each dated PBF against the byte length, published MD5, locally recorded SHA-256 and replication timestamp. The JSON `meta` object retains the SHA-256 and timestamp of the full source. The script resumes interrupted downloads from a matching `.part` file and reuses completed files. Use a fresh cache directory to regenerate all derivatives. Keep the original PBFs because Geofabrik rotates older daily snapshots.

The compact `<key>-transport.osm.pbf` keeps referenced nodes and ways. It includes railway and building tags for the separate depot scan. The matching `<key>.json` contains nodes and ways in `rows`, station and aerodrome multipolygons in `areas`, and administrative geometry in `polygons`. Coordinate pairs are longitude then latitude in decimal degrees. The source features are candidates for network generation. Their presence alone does not establish a playable route or an operational depot.
