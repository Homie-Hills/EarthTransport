"""First Polish corridor. Reuse the border node, Baltic compiler and native port rules."""

import math
import runpy
import sys
from pathlib import Path

import networkx as nx
import shapely as sh
from shapely.geometry import Point, shape

root = Path(__file__).resolve().parent
dest = root / "data"
prior = root.parent / "baltic"
c = runpy.run_path(str(prior / "compile.py"))
b, xy, ll, graph = (c[k] for k in ("b", "xy", "ll", "graph"))
doc = b.read(root.parent / "complete/data/network.json")
manifest = b.read(prior / "data/manifest.json")
anchor = next(s for s in doc["stations"] if s["uid"] == "LT/w346373335")
cache = Path(sys.argv[2])
data = b.read(cache / "PL.json")
assert data["meta"]["sha256"] == "d2ccf7c6a4b7f2c71621ca8eeddc412659244ce8a96657f9e67500db6f287d4e"
area = shape(data["polygons"]["PL-20"])
p = xy(anchor["build"])
assert area.covers(Point(anchor["build"]))
sh.prepare(area)
c["fixed"].clear()
c["fixed"][anchor["ref"]] = anchor
G, H, stations, aer, rwy, excluded = graph("PL", data, area)
names = {s["name"]: u for u, s in stations.items()}
route = nx.shortest_path(H, p, names["Białystok"], weight="w")
assert len(route) == 28 and route[1:5] == [
    names[k] for k in ("Trakiszki", "Suwałki", "Papiernia", "Las Suwalski")
]
local = {u: stations[u].copy() for u in route}
h = nx.Graph()
for u, v in zip(route, route[1:]):
    path = H[u][v]["path"]
    h.add_edge(u, v, path=path if path[0] == u else path[::-1])

# These two yards have near-coincident approaches for about 100 blocks.
# Share one station throat at each fork. The line onward avoids doubling back.
for i, offset in ((2, 85), (3, 89)):
    u, v, w = route[i - 1 : i + 2]
    approach = h[u][v]["path"]
    onward = h[v][w]["path"]
    j = min(range(1, len(approach) - 1), key=lambda j: abs(math.dist(approach[j], v) - offset))
    fork = approach[j]
    k = min(range(1, len(onward) - 1), key=lambda k: math.dist(onward[k], fork))
    assert math.dist(onward[k], fork) < 8
    local[fork] = dict(name=local[v]["name"] + " · J", p=fork, kind="loop", ref="")
    start = h[u][v].get("anchor", u)
    h.remove_edges_from([(u, v), (v, w)])
    h.add_edge(start, fork, path=approach[: j + 1], anchor=start)
    h.add_edge(fork, v, path=approach[j:])
    h.add_edge(v, w, path=onward[k:], anchor=fork)
# Replace the temporary reference to the yard with its approach node.
for u, v, edge in list(h.edges(data=True)):
    if edge.get("anchor") and edge["anchor"] not in (u, v):
        h.remove_edge(u, v)
        h.add_edge(edge["anchor"], edge["path"][-1], **edge)
nodes, segments = c["split"]("PL", G, h, local)
new = [st for u, st in local.items() if u != p]
numbers = b.read(dest / "ids.json") if (dest / "ids.json").exists() else {}


def number(key):
    if key not in numbers:
        numbers[key] = max(numbers.values(), default=3000000) + 1
    return numbers[key]


for st in new:
    dead = st["name"] in ("Suwałki", "Papiernia")
    key = "PL/" + ("branch-" if dead else "") + (st["ref"] or st["name"])
    st.update(uid=key, sid=number(key))
links = c["assign"](nodes, segments, local, {anchor["uid"]: 1})
assert local[p] == anchor
byname = {s["name"]: s for s in new}
# Use the short native platforms on tight bends. West-facing terminals get
# the existing protected destination layout. Both forks use three ports.
ports = {s["uid"]: set() for s in new}
for e in links:
    for key, side in (("a", 1), ("b", 0)):
        if e[key] in ports:
            ports[e[key]].add(2 * e["ns"] + side)
for t in new:
    exits = ports[t["uid"]]
    if t["name"] in ("Suwałki", "Papiernia"):
        assert exits == {1}
        t.update(micro=True, vertical=False, northArm=0, southArm=0)
    elif t["name"] == "Suwałki · J":
        assert exits == {0, 1, 3}
        t.update(micro=True, vertical=False, northArm=0, southArm=-1)
    elif t["name"] == "Papiernia · J":
        assert exits == {0, 2, 3}
        t.update(micro=True, vertical=True, northArm=0, southArm=1)
    elif len(exits) == 2 and len({k // 2 for k in exits}) == 2:
        end = 1 if 0 in exits else -1
        t.update(
            micro=True, vertical=False, northArm=end if 2 in exits else 0, southArm=end if 3 in exits else 0
        )
for t in new:
    if t["name"] in ("Suwałki", "Papiernia", "Las Suwalski") or t["name"].endswith(" · J"):
        print(t["name"], ports[t["uid"]], t["build"], t["coord"])

rail = sh.MultiLineString([list(map(xy, e["trace"])) for e in links])
air = [
    a
    for a in c["airfields"]("PL", aer, rwy)
    if area.covers(Point(a["coord"])) and rail.distance(Point(a["p"])) <= 1000
]
assert {a["code"] for a in air} == {"EPSU", "EPBK"}
zone = sh.union_all([rail.buffer(72)] + [Point(xy(t["build"])).buffer(120) for t in local.values()])
c["place"](air, zone, area, [c["fieldbox"](a, *xy(a["build"])) for a in doc["airports"]])
cells = {tuple(a["cell"]) for a in doc["airports"]}
for a in air:
    key = "PL/air/" + a["code"]
    lon, lat = a["build"]
    x = int((1900670.5777778 + 11133.15555556 * lon) // 2560)
    z = int((1001984 - 11132.62222222 * lat) // 2560)
    while (x, z) in cells:
        x += 10000
    cells.add((x, z))
    a.update(uid=key, sid=number(key), cell=[x, z])

S = doc["stations"]
edges = [dict(e, a=S[e["a"]]["uid"], b=S[e["b"]]["uid"]) for e in doc["links"]]
packs = [
    dict(
        country=tag,
        stations=[s for s in S if s["country"] == tag],
        airports=[a for a in doc["airports"] if a["country"] == tag],
        links=[],
    )
    for tag in doc["countries"]
]
packs.append(dict(country="PL", stations=new, airports=air, links=links))
plan, groups = b.assemble(packs, edges, manifest["hubs"], doc["prime"])
assert plan["stations"][: len(S)] == S and plan["airports"][: len(doc["airports"])] == doc["airports"]
assert [e for e in plan["links"] if max(e["a"], e["b"]) < len(S)] == doc["links"]
for name, obj in {
    "network": plan,
    "ids": numbers,
    "land": {"PL": sh.geometry.mapping(area.simplify(0.001))},
    "source": dict(
        **data["meta"],
        extract="podlaskie-261226.osm.pbf",
        region="PL-20",
        stations=[stations[n]["ref"] for n in route],
        airfields=[a["code"] for a in air],
    ),
}.items():
    (dest / (name + ".json")).write_text(b.canonical(obj), encoding="utf8")
print(plan["revision"], groups, len(new), len(links), len(air))
