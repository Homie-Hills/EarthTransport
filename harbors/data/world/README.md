# World port data

[World Port Index, November 2025](https://gis.unocha.org/server/rest/services/Hosted/global_world_seaport_index_202511/FeatureServer/0) supplies names, identifiers, approximate locations and facility flags. [OpenStreetMap coastlines](https://osmdata.openstreetmap.de/data/coastlines.html) supply possible shoreline locations. Coastline data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The derived shoreline database is available here under ODbL 1.0.

## Coverage

Of 3,689 records, three failed basic validation, nine already have detailed Baltic profiles and one is unresolved. WPI 28615 lies about 29 km from the existing Lielupe marina. We exclude it until its location can be reconciled. The 3,676 additions and 20 existing sites cover 191 distinct source country or territory codes. The codes need not match modern ISO codes. This inventory misses many smaller marinas and inland landings.

The compiler selects up to four points at least 1,150 m apart from coastline segments within 3,900 m of the reference position. It keeps the original port point first when the coast is over 1,300 m away and for river or lake sites. Those inland sites only accept coastal alternatives closer than 1,500 m. The runtime surveys terrain at these points before placing any blocks.

Five additional survey points come from [Natural Earth ports](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/ports/) via the [GeoJSON dataset](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_10m_ports.geojson). They are alternatives at existing sites. A non-river, non-lake WPI record must lack a selected coastline point. Its name must be unique in both catalogues and match exactly after trimming and ignoring case. The alternative must be 3.9 to 30 km away. Original points retain priority. The extra survey only runs after the original fails. Poti, Mombasa, Jizan, Ras al Khafji and Vanimo meet the criteria. The offset from the original reference can therefore be large, and the match is an estimate.

The 1,209 new commercial profiles use WPI size and evidence of a cargo wharf or cranes. Small ports require a crane. Berth counts, warehouses, stacks and crane placement are procedural estimates. Cargo handling remains manual.

## Reproduce from the repository root

```powershell
python -B harbors/data/world/compile.py --check
python -B harbors/data/world/test_profiles.py
```

The offline check rebuilds both runtime files from [retained input rows and selected coastline points](evidence.jsonl). The [manifest](manifest.jsonl) records the rejected rows, endpoints and SHA-256 hashes of the coastline archive and Natural Earth data. Run without `--check` to write the generated files.

To repeat spatial selection, put the [split WGS84 coastline archive](https://osmdata.openstreetmap.de/download/coastlines-split-4326.zip) in a scratch directory as `coast.zip`. Run `python -B harbors/data/world/compile.py --source PATH_TO_DIRECTORY --check` with Python 3.11 or newer. The compiler fetches and caches the source rows as `wpi.json` and `naturalearth.geojson` if absent. Upstream data changes can alter the hash, segment numbers and results. The game uses the bundled data offline.
