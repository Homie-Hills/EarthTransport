"""Check stable identifiers, unchanged surveyed traces and clear yard exits."""

import math
import sys
from pathlib import Path

import networkx as nx
from shapely.geometry import LineString

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root.parent / "regional"))
import bundle as b

d = b.read(root / "data/network.json")
old = b.read(root.parent / "baltic/data/network.json")
core = b.read(b.DATA / "network.json")
assert d["airports"] == old["airports"]
assert d["stations"][: len(core["stations"])] == core["stations"]
assert d["prime"] == old["prime"]
assert len(d["links"]) == 1205
S = d["stations"]
sites = {s["uid"]: s for s in S}
for s in old["stations"]:
    t = sites[s["uid"]]
    assert all(t[k] == v for k, v in s.items() if k != "build")
    if t["build"] != s["build"]:
        assert t["micro"]


def sections(doc):
    return {
        (doc["stations"][e["a"]]["uid"], doc["stations"][e["b"]]["uid"]): {
            k: e[k] for k in ("ns", "trace", "ways")
        }
        for e in doc["links"]
    }


before = sections(old)
after = sections(d)
assert all(after[k] == v for k, v in before.items())
assert len(after) - len(before) == 8
ports = {u: set() for u in sites}
graph = nx.Graph()


def xy(p):
    return ((p[0] - 24) * 11133.1555555556, (57 - p[1]) * 11132.6222222222)


for (a, c), e in after.items():
    graph.add_edge(a, c)
    assert all(w.startswith("w") and w[1:].isdigit() for w in e["ways"])
    axis = e["ns"]
    for uid, port in [(a, axis * 2 + 1), (c, axis * 2)]:
        assert port not in ports[uid]
        ports[uid].add(port)
    assert xy(sites[c]["build"])[axis] - xy(sites[a]["build"])[axis] > 130
    if (a, c) not in before:
        assert len(e["trace"]) >= 2
        assert LineString(list(map(xy, e["trace"]))).length < 1000
        for uid, coord in ((a, e["trace"][0]), (c, e["trace"][-1])):
            # The mapped Kopli yard centre sits 4.8 blocks off its freight track.
            tolerance = {"EE · 156": 105, "Kopli kaubajaam": 5}.get(sites[uid]["name"], 1)
            assert math.dist(xy(sites[uid]["coord"]), xy(coord)) < tolerance
assert set(graph) == sites.keys()
assert sorted(map(len, nx.connected_components(graph))) == [3, 4, 1188]
assert sum(s["kind"] not in ("border", "loop") for s in S) == 519
for u, s in sites.items():
    if not s.get("micro"):
        continue
    vertical = s["vertical"]
    for arm, direction in [("northArm", 1 if vertical else 2), ("southArm", 0 if vertical else 3)]:
        assert s[arm] in (-1, 0, 1)
        assert bool(s[arm]) == (direction in ports[u])
        if s[arm]:
            assert int(vertical) * 2 + int(s[arm] < 0) in ports[u]
print("All original IDs, airfields, traces and components retained. All compact exits assigned.")
