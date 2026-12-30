# Commercial waterfront profiles

[industry.json](industry.json) gives the generator build targets and a ranked preference for each candidate in [ports.json](../ports.json). The same rules apply to every port marked `commercial`. The file contains no hand-placed buildings or proposed ship coordinates. The game still needs to find a usable shoreline, fairway, and land for a yard. A site's actual capacity may be lower.

| Port | Highest-scoring industrial search location | Mapped berths / warehouses / cranes | Target berths / warehouses / cranes / stacks | Cargo theme |
| --- | --- | --- | --- | --- |
| Rīga | [Pier near the Daugava mouth](https://www.openstreetmap.org/way/1347816309) | 0 / 1 / 2 | 2 / 1 / 2 / 3 | Mixed |
| Liepāja | [Berth 42](https://www.openstreetmap.org/node/11901187350) | 48 / 20 / 5 | 3 / 2 / 2 / 5 | Mixed |
| Ventspils | [Berth 24](https://www.openstreetmap.org/node/11891964099) | 55 / 4 / 2 | 3 / 1 / 1 / 4 | Liquid |

These counts describe the filtered OpenStreetMap features in the search windows. They omit facilities farther away, missing tags and features represented only by relations. Some map features may describe the same working facility. The targets compress those observations into gameplay-sized terminals. They convey neither historical layouts nor estimates of port throughput.

Rīga has no tagged berth in the windows. Two portal cranes [east](https://www.openstreetmap.org/way/933030448) and [west](https://www.openstreetmap.org/way/969633296) of the selected pier give that area a higher score than the downtown passenger terminal. The score measures proximity and can include features across a channel. In Ventspils, 14 of 19 berths with recognized cargo categories indicate tankers. This is a visual cue for one cargo theme. The other ports lack a qualifying category and use mixed cargo.

## Reproduce the profiles

Use the [same snapshot as the harbor catalogue](../README.md) and the SHA-256 in [latvia/inputs.sha256](../../../latvia/inputs.sha256). Run from the Earth Transport repository root with Python 3.12 and osmium 4.4.0. No network access is required.

```powershell
python harbors/data/industry/compile.py path/to/latvia.pbf --check
python harbors/data/industry/test_profiles.py -v
```

Omit `--check` to regenerate both files. [evidence.json](evidence.json) retains feature identifiers, representative coordinates, classes, and peak densities for inspection outside the game. Prefixes `n` and `w` identify OSM nodes and ways. The tests replay that evidence without the PBF and check sparse, dense, and ambiguous synthetic inputs.

## How the rules work

1. Count each source feature once per port within 1,250 metres of any search candidate. Use node positions or the arithmetic mean of a way's vertices, omitting a repeated closing point. Distances use the same approximate local scale as the [harbor compiler](../../compile.py) in Latvia. Other latitudes require changing this projection.
2. Start with `seamark:type=berth`, `industrial=port` and `amenity=ferry_terminal`. Include portal cranes and other mapped cranes within 400 metres of the initial features. Include warehouses and silos within 400 metres of those features or an accepted crane. The source keys are in [compile.py](compile.py).
3. For each candidate, a feature contributes its weight times the positive remainder of 1,000 minus its rounded distance in metres. Weights are 10 for a crane, 6 for a berth, 5 for a port, 1 for a warehouse or silo, and 0 for a ferry terminal. Prefer the higher score. The compiler retains catalogue order so callers can resolve ties consistently.
4. Nearby frontage features vote for an expansion direction. Use the unit vector toward each berth, ferry, port or crane 25 to 2,000 metres away, divided by 250 plus its distance in metres. The resulting signs give `dx` east and `dz` south. Suppress a component smaller than 10% of the resultant length. The port-level fallback repeats the first catalogue candidate's signs. The in-game planner can project the preferred side onto a feasible shore.
5. For each feature class, use the maximum count within 500 metres of a single candidate. Start each commercial port at two berths and one warehouse and crane. A peak of eight berths adds a third. Two cranes add a second crane. Two warehouses plus at least eight across the search windows add a second warehouse. The stack target is two plus the whole part of log₂(1 + warehouses + silos), capped at five.
6. A recognized `seamark:harbour:category` on at least two berths with a strict majority of the recognized observations selects the theme. The compiler recognizes tanker, timber, bulk and container. Ties and missing data yield mixed cargo.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), distributed by [Geofabrik](https://download.geofabrik.de/europe/latvia.html). The derived databases in this directory are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
