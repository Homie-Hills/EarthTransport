# German transport inputs

Germany uses the [national Geofabrik snapshot of 26 December 2026](https://download.geofabrik.de/europe/germany/germany-261226.osm.pbf). The input data are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

From the EarthTransport project directory, use the same Python environment as Central Europe. The tested versions are Python 3.12.8, osmium 4.4.0, requests 2.34.2 and Shapely 2.2.0.

```powershell
$py = "$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
$archive = 'D:/VintageModding/EarthTransport/west'
$cache = "$env:LOCALAPPDATA/EarthTransport/BuildLV/west-cache"
& $py -B west/germany/prepare.py --archives $archive --cache $cache
```

Keep the 4,910,463,134-byte `germany-261226.osm.pbf` on the archive drive. The [Geofabrik directory](https://download.geofabrik.de/europe/germany/index.html) rotates the daily snapshots. The script resumes its own partial download and checks the [published MD5](https://download.geofabrik.de/europe/germany/germany-261226.osm.pbf.md5), the SHA-256 recorded in [prepare.py](prepare.py) and the OSM replication timestamp `2026-12-26T21:21:21Z`. Run one downloader per archive. For a clean rebuild, point `--cache` to an empty directory. Allow 512 MiB for the compact outputs and scratch files.

[The Central Europe extractor](../../central/source.py) supplies the filters and export format. It scans the archive for transport features and reads it again to collect the ways and nodes that those features reference. Only the reduced PBF needs a location index for JSON export.

* `DE-transport.osm.pbf` retains the rail network, turntables, roundhouses, engine sheds and depot tags for the depot scan, along with station, airfield and boundary features.
* `DE.json` contains nodes and ways in `rows`, multipolygon stations and aerodromes in `areas`, the national administrative boundary in `polygons.DE`, and the original archive timestamp and SHA-256 in `meta`. Coordinates are longitude, latitude in decimal degrees.

Use the national files together. The older Saxony and Brandenburg corridor extracts overlap this data. Keep the Geofabrik buffer rows available for cross-border tracks and use `polygons.DE` to assign German sites.

## Reference build

The first build filtered features during the download. The script reads the same sequence from the verified archive so that it can rebuild offline. It checks the recorded SHA-256 values before reusing compact files.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `germany-261226.osm.pbf` | 4,910,463,134 | `1dd41c2ea10792255350773601de034638125fef9d2315f0963a406747714471` |
| `DE-transport.osm.pbf` | 28,397,999 | `bcf3d5687923275df6deb9fad58d9fb246570411ecad6b192b3e09bc6e781273` |
| `DE.json` | 129,188,124 | `62df5759aac56cd4dada896d51e42b90c45a4e07fb616a02392b0cde24ab8a3d` |

The JSON contains 266,702 distinct node or way IDs and 25 multipolygon features. Coverage checks found a valid national boundary and station data around Berlin, Cologne, Frankfurt am Main, Hamburg and Munich. The compact PBF includes 467 turntable features. These are mapped candidates whose suitability still depends on depot screening and in-game verification.
