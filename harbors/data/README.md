# Latvian harbor search positions

[ports.json](ports.json) contains 53 possible survey centers for 11 ports. Each port can have one generated dock. A candidate locates the area to search. Only an in-game survey can establish whether a vessel fits the generated shoreline at the current scale.

The [Latvian Ministry of Transport](https://www.sam.gov.lv/en/transport-logistics) identifies three large and seven smaller ports. This pilot includes those ten plus [Kuiviži marina](https://www.openstreetmap.org/node/1836363317). The three size categories below are gameplay choices. The source map describes modern infrastructure.

| Port | Category | First mapped feature | Candidate count |
| --- | --- | --- | ---: |
| Rīga | Commercial | [Ferry terminal](https://www.openstreetmap.org/node/1295489842) | 6 |
| Liepāja | Commercial | [Berth](https://www.openstreetmap.org/node/11901187354) | 6 |
| Ventspils | Commercial | [Berth](https://www.openstreetmap.org/node/4310530796) | 6 |
| Skulte | Regional | [Pier](https://www.openstreetmap.org/way/143413790) | 3 |
| Mērsrags | Regional | [Pier](https://www.openstreetmap.org/way/1248075970) | 4 |
| Salacgrīva | Regional | [Pier](https://www.openstreetmap.org/node/3956867160) | 5 |
| Pāvilosta | Marina | [Ferry terminal](https://www.openstreetmap.org/node/1169782489) | 3 |
| Roja | Regional | [Berth](https://www.openstreetmap.org/node/1571210815) | 5 |
| Jūrmala | Marina | [Yacht club](https://www.openstreetmap.org/way/1431962378) | 4 |
| Engure | Marina | [Pier](https://www.openstreetmap.org/way/233181589) | 5 |
| Kuiviži | Marina | [Harbor](https://www.openstreetmap.org/node/1836363317) | 6 |

## How the compiler selects candidates

The pilot roster in [compile.py](../compile.py) pairs each port with two reviewed OpenStreetMap features and a search radius. The first marks a berth, terminal, pier or marina. The second offers an alternative approach, often closer to open water. In Rīga, for example, the first position is at the passenger terminal on the Daugava and the second is at the river mouth.

The compiler looks for further mapped options around both anchors. It filters for proximity to the coast or a broad part of a river, then favors geographic separation and direct evidence such as a mapped berth. Breakwater endpoints offer fallback survey areas. Distances use a local approximation at 57° N. Each coordinate is a source node or an endpoint of the referenced way. The `ref` prefixes `n` and `w` identify OSM nodes and ways. Coordinates are WGS84 longitude and latitude in degrees.

There are 18 pier, 13 berth, three ferry terminal and three harbor references. Seven additional coordinates mark the coastline and nine mark breakwaters. These last 16 are shoreline proxies. Mapped water widths cannot establish depth or a continuous navigable route. The catalogue contains no prebuilt structures, road paths or terrain edits.

## Reproduce the file

Use the same [Latvia Geofabrik extract](https://download.geofabrik.de/europe/latvia.html) as the railway compiler, timestamp 2026-12-23 21:21:27 UTC. The compiler checks the digest in [latvia/inputs.sha256](../../latvia/inputs.sha256) before processing. Use Python 3.12, osmium 4.4.0 and shapely 2.2.0 from the repository root.

```powershell
python harbors/compile.py path/to/latvia.pbf --check
```

The check verifies port IDs, candidate counts, coordinate range, distinct references, minimum spacing of approximately 100 m, and agreement with the checked-in file. Omit `--check` to regenerate it. A new extract requires checking the roster against changed OSM geometries before updating the shared source digest.

## Measure a generated dock

Pass the lab's diagnostic file to [accuracy.py](../accuracy.py). This step uses standard Python and the checked-in catalogues. The input is a list of built docks from one world. The file in this directory is the reference catalogue.

```powershell
python harbors/accuracy.py path/to/HarborProbe/ports.json --out harbor-report.md
```

Use additional positional files for separate batches from the same world. The report uses the bank coordinates returned by Earth and the latitude-aware haversine formula. Comparing the bank to both the selected anchor and the first choice makes distant fallbacks visible. The nearest mapped stop uses the original OSM position in [the rail catalogue](../../worldpilot/data/network.json). Proximity alone gives no evidence that a railway or road reaches the dock. A ship trial is needed to establish that a vessel can use it.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), distributed by [Geofabrik](https://download.geofabrik.de/). The derived database in this directory is available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
