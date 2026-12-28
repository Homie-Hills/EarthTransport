"""Offline 0.8 catalogue checks. Optional argument: directory holding the pinned Polish extracts."""

import csv
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import networkx as nx
import shapely as sh
from shapely.geometry import shape

root = Path(__file__).resolve().parents[1]
data = root / "data"
base = root.parent / "complete/data"
cache = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("D:/VintageModding/EarthTransport/europe")
anchor = "LT/w346373335"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def network(folder):
    doc = read(folder / "network.json")
    content = {key: val for key, val in doc.items() if key != "revision"}
    canonical = json.dumps(
        content, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    assert hashlib.sha256(canonical.encode()).hexdigest() == doc["revision"], folder
    return doc


def xy(point):
    lon, lat = point
    return lon * 11133.1555555556, -lat * 11132.6222222222


def named(site):
    return site["kind"] not in ("loop", "border")


def screening(folder):
    with (folder / "screening.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


if not __debug__:
    raise RuntimeError("Run catalog.py without -O so all checks execute")

old, doc = network(base), network(data)
assert old["revision"] == "a6da2db19254e9fc1ed75f51db250035266b67c0a88fab65bdff365f0446ecdc"
assert doc["countries"] == [*old["countries"], "PL"] and doc["prime"] == old["prime"]
sites, airports, links = (doc[k] for k in ("stations", "airports", "links"))
n, m = len(old["stations"]), len(old["airports"])
assert sites[:n] == old["stations"] and airports[:m] == old["airports"]
# Links are ordered by source ID and port, so the new border link can be interleaved.
assert [e for e in links if max(e["a"], e["b"]) < n] == old["links"]
added = [e for e in links if max(e["a"], e["b"]) >= n]
new, fields = sites[n:], airports[m:]
assert len(added) == len(new) == 49 and len(fields) == 2
assert all(t["country"] == "PL" and t["uid"].startswith("PL/") for t in new + fields)
assert read(data / "ids.json") == {t["uid"]: t["sid"] for t in new + fields}
assert len({t["uid"] for t in sites + airports}) == len(sites) + len(airports)
for items in (sites, airports):
    assert len({t["sid"] for t in items}) == len(items)
assert len({tuple(f["cell"]) for f in airports}) == len(airports)
assert len({f["code"].casefold() for f in airports}) == len(airports)
by_name = {s["name"]: i for i, s in enumerate(sites)}
assert len(by_name) == len(sites)
counts = Counter(t["country"] for t in sites if named(t))
assert counts == {"LV": 206, "LT": 173, "EE": 140, "PL": 27}
kinds = Counter(t["kind"] for t in new)
assert kinds == {"station": 13, "yard": 2, "halt": 12, "loop": 22}

source = read(data / "source.json")
assert source["region"] == "PL-20"
assert source["sha256"] == "d2ccf7c6a4b7f2c71621ca8eeddc412659244ce8a96657f9e67500db6f287d4e"
with (cache / "podlaskie.pbf").open("rb") as stream:
    assert hashlib.file_digest(stream, "sha256").hexdigest() == source["sha256"]
osm = read(cache / "PL.json")
extracts = read(data / "extracts.json")
assert extracts == {**read(base / "extracts.json"), "PL": osm["meta"]}
assert osm["meta"] == {k: source[k] for k in ("sha256", "date")}
area = shape(osm["polygons"][source["region"]])
sh.prepare(area)
rows = {ref: (tags, coords) for ref, tags, coords in osm["rows"]}
for t in new + fields:
    assert all(area.covers(sh.Point(t[key])) for key in ("coord", "build")), t["name"]
for s in new:
    if named(s):
        tags, coords = rows[s["ref"]]
        assert (tags["name"], tags["railway"], coords) == (s["name"], s["kind"], [s["coord"]]), s
    else:
        assert not s["ref"]

graph = nx.Graph()
ports = set()
for e in links:
    a, b, axis = e["a"], e["b"], e["ns"]
    assert 0 <= a < len(sites) and 0 <= b < len(sites) and a != b and axis in (0, 1)
    assert not graph.has_edge(a, b), (a, b)
    graph.add_edge(a, b)
    for port in ((a, axis, 1), (b, axis, -1)):
        assert port not in ports, port
        ports.add(port)
    assert xy(sites[b]["build"])[axis] - xy(sites[a]["build"])[axis] > 130, (a, b)
assert len(graph) == len(sites)
assert sorted(map(len, nx.connected_components(graph))) == [3, 4, 1237]
border = next(i for i, s in enumerate(sites) if s["uid"] == anchor)
crossings = [(v["a"], v["b"]) for v in added if min(v["a"], v["b"]) < n]
assert crossings == [(border, by_name["Trakiszki"])] and graph.degree(border) == 2
assert sites[border]["coord"] in rows[sites[border]["ref"]][1]
main = nx.shortest_path(graph, border, by_name["Białystok"])
spurs = {by_name[name + " · J"]: by_name[name] for name in ("Suwałki", "Papiernia")}
for junction, end in spurs.items():
    assert junction in main and graph.degree(junction) == 3 and set(graph[end]) == {junction}
assert set(main[1:]) | set(spurs.values()) == set(range(n, len(sites)))
assert nx.has_path(graph, by_name["Rīga Centrālā"], border)
# Replace each fork by its named spur to compare with the original OSM route order.
route = [sites[spurs.get(i, i)] for i in main]
assert [t["ref"] for t in route if t["ref"]] == source["stations"]
assert len(set(source["stations"])) == 28

ways = {w for e in added for w in e["ways"]}
assert all(rows[w][0].get("railway") == "rail" for w in ways)
gauges = Counter(rows[w][0].get("gauge", "unknown") for w in sorted(ways))
lines = []
for e in added:
    trace = e["trace"]
    assert area.covers(sh.LineString(trace)), (e["a"], e["b"])
    line = sh.LineString([xy(p) for p in trace])
    assert 0 < line.length < 1200
    for i, p in ((e["a"], trace[0]), (e["b"], trace[-1])):
        assert math.dist(xy(sites[i]["coord"]), xy(p)) < 25, sites[i]["name"]
    # Allow short platform transfers between adjacent mapped tracks and trace simplification.
    mapped = sh.MultiLineString([[xy(p) for p in rows[w][1]] for w in e["ways"]])
    assert mapped.buffer(10).covers(line), (e["a"], e["b"])
    lines.append(line)
rail = sh.MultiLineString(lines)
spacing = min(math.dist(xy(t["build"]), xy(u["build"])) for t in new for u in sites if t is not u)
assert spacing >= 161.99, spacing  # 162 blocks before seven-decimal rounding

assert [f["code"] for f in fields] == source["airfields"] == ["EPBK", "EPSU"]
areas = {ref: (tags, shape(geom)) for ref, tags, geom in osm["areas"]}
for f in fields:
    ref, *runways = f["ref"]
    if ref in areas:
        tags, footprint = areas[ref]
    else:
        tags, coords = rows[ref]
        footprint = sh.Polygon(coords)
    assert tags["aeroway"] == "aerodrome" and tags["icao"] == f["code"]
    assert footprint.covers(sh.Point(f["coord"])) and rail.distance(sh.Point(xy(f["coord"]))) <= 1000
    assert runways and all(rows[w][0]["aeroway"] == "runway" for w in runways)
    assert abs(math.dist(xy(f["coord"]), xy(f["build"])) - f["shift"]) < 0.01
    assert 250 <= f["length"] <= 400

inventory, prior = read(data / "facilities.json"), read(base / "facilities.json")
assert inventory[:-1] == prior
survey, before = screening(data), screening(base)
assert survey[: len(before)] == before
assert Counter(r["name"] for r in survey) == Counter(s["name"] for s in sites if named(s))
assert Counter(r["name"] for r in survey if r["decision"] == "survey") == Counter(
    d["name"] for d in inventory
)
candidates = Counter(d["uid"][:2] for d in inventory)
assert candidates == {"EE": 2, "LT": 3, "LV": 3, "PL": 1}
facility = inventory[-1]
assert facility["uid"] == sites[by_name["Białystok"]]["uid"] and facility["name"] == "Białystok"
assert facility["table"] and facility["basis"] == "mapped"
evidence = read(cache / "PL-depots.json")
assert {k: evidence[k] for k in osm["meta"]} == osm["meta"]
ref = facility["reference"]
assert ref["kind"] == "turntable" and ref["ref"] == "w220673720" and ref["metres"] <= 1100
assert {k: ref[k] for k in ("kind", "ref", "coord")} in evidence["places"]

report = dict(
    revision=doc["revision"],
    preservedRevision=old["revision"],
    anchor=anchor,
    sites=len(sites),
    sections=len(links),
    airports=len(airports),
    namedByCountry=counts,
    addedSites=kinds,
    addedSections=len(added),
    addedAirfields=source["airfields"],
    minimumNewSiteSpacingBlocks=round(spacing, 2),
    sourceWaysByGaugeMm=gauges,
    facilityCandidatesByCountry=candidates,
    polishTurntableSource=ref,
)
out = root / "results"
out.mkdir(exist_ok=True)
(out / "catalog.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
print("Europe catalogue passed", doc["revision"], counts, "facility candidates", candidates)
