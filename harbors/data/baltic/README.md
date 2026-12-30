# First Estonian and Lithuanian harbor surveys

The [survey catalogue](ports.json) covers six Estonian and three Lithuanian sites. Its 45 candidate positions locate search areas, not exact landings. The [terminal profiles](industry.json) set construction targets for the four larger groups. The maximum in this batch is 13 independent berths. The game can deliver fewer where the shoreline, railways, airfields, road reservations or water depth leave insufficient room. These targets do not establish that a pier was actually built or that a vessel can sail between ports.

| Country | Port | ID | Survey positions | Target berths | Highest-priority mapped feature |
| --- | --- | --- | ---: | ---: | --- |
| EE | Tallinn | tallinn | 6 | 2 | [Kai 17 cruise pier](https://www.openstreetmap.org/way/975170279) |
| EE | Muuga | muuga | 5 | 2 | [Ferry terminal](https://www.openstreetmap.org/node/6647120547) |
| EE | Paldiski | paldiski | 6 | 2 | [Kai number 7](https://www.openstreetmap.org/node/9272061050) |
| EE | Pärnu | parnu | 6 | 1 | [River quay](https://www.openstreetmap.org/way/1472093295) |
| EE | Kuivastu | kuivastu | 3 | 1 | [Kuivastu sadam](https://www.openstreetmap.org/node/30300975) |
| EE | Virtsu | virtsu | 6 | 1 | [Virtsu sadam](https://www.openstreetmap.org/node/30304996) |
| LT | Klaipėda | klaipeda | 6 | 2 | [Mapped berth](https://www.openstreetmap.org/node/412686570) |
| LT | Šventoji | sventoji | 4 | 1 | [Inner pier](https://www.openstreetmap.org/way/1462585769) |
| LT | Nida | nida | 3 | 1 | [Nidos keleivinė prieplauka](https://www.openstreetmap.org/node/833694698) |

The pilot treats Paldiski's north and south facilities as alternatives for one port. Kuivastu and Virtsu represent two independent ferry landings. Pärnu includes a [breakwater alternative](https://www.openstreetmap.org/way/709318843) near the river mouth. Klaipėda includes alternatives by the entrance channel and near the southern quays. Nida's sites are on the lagoon. A map feature does not by itself establish current service or navigability.

## How the map becomes a site

The roster in [compile.py](compile.py) assigns two reviewed OpenStreetMap references and a search radius to each port. The [extractor](extract.py) reads mapped nodes and ways, omitting relations. A node contributes its WGS84 location. A way contributes the arithmetic mean of its vertices, excluding any repeated closing vertex. The survey point can therefore fall off the mapped geometry. Additional candidates reward separation and prioritize explicit berths and ferry terminals over piers, marinas and breakwaters. Every candidate is at least 85 m from the others in its port.

Commercial groups reuse the [Latvian industrial rules](../industry/README.md). Longitude is scaled for the local latitude before applying the shared proximity and orientation rules. The runtime sorts candidates by industrial evidence, so the highest-priority location in the table can differ from the first catalogue entry. The [evidence file](evidence.json) retains mapped anchors, filtered facilities and peak counts. The game needs only ports.json and industry.json.

| Group | Mapped berth tags / warehouse tags / qualifying cranes | Target warehouses / cranes / cargo groups |
| --- | ---: | ---: |
| Tallinn | 0 / 4 / 1 | 1 / 1 / 4 |
| Muuga | 0 / 1 / 13 | 1 / 2 / 3 |
| Paldiski | 0 / 0 / 9 | 1 / 2 / 2 |
| Klaipėda | 3 / 2 / 0 | 1 / 1 / 3 |

Zero means no feature met that tag and proximity test inside the survey windows. Many mapped passenger facilities are tagged as piers or terminals. Commercial sites receive a minimum warehouse and crane even when those tags are absent. No cargo category had enough evidence for a specialized theme. These are compact gameplay interpretations of the mapping.

## Reproduction

Use the same [Estonia](https://download.geofabrik.de/europe/estonia.html) and [Lithuania](https://download.geofabrik.de/europe/lithuania.html) Geofabrik snapshots as the rail catalogue, both timestamped 2026-12-25 21:21:35 UTC. Name them estonia.pbf and lithuania.pbf in a common directory. The [source manifest](../../../baltic/data/sources.json) pins the SHA-256 digests. Run from the repository root with Python 3.12 and osmium 4.4.0.

```powershell
python -B harbors/data/baltic/compile.py path/to/directory --check
python -B harbors/data/baltic/test_profiles.py -v
```

The first command processes both snapshots and checks all three JSON files. Omit `--check` to regenerate them. The second uses only the standard library to replay retained evidence, reverse the input order, check country membership, verify spacing and confirm that all profiles correspond to commercial groups.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), distributed by [Geofabrik](https://download.geofabrik.de/). The derived databases in this directory are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
