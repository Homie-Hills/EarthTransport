"""Run with the BuildLV Python environment. No live save or OSM extract needed."""

import math
import sys
from pathlib import Path

import networkx as nx

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root.parent / "regional"))
import bundle as b

data = root / "data"


def read(name):
    return b.read(data / (name + ".json"))


d = read("network")
old = b.read(b.DATA / "network.json")
manifest = read("manifest")
packs = [read("LT"), b.lvpack(), read("EE")]
result, parts = b.assemble(packs, manifest["joins"], manifest["hubs"], manifest["prime"])
assert d == result
assert d["stations"][: len(old["stations"])] == old["stations"]
assert d["airports"][: len(old["airports"])] == old["airports"]
assert all(e in d["links"] for e in old["links"])
assert len(d["links"]) == 1197 and len(d["airports"]) == 160
assert [n for k, n in parts] == [1180, 4, 3]
S = d["stations"]
names = [s["name"] for s in S]
g = nx.Graph()
uids = read("ids")
for s in S + d["airports"]:
    if s["country"] == "LV":
        continue
    assert uids[s["uid"]] == [s["sid"]] + ([s["cell"]] if "cell" in s else [])
for e in d["links"]:
    a, z = map(S.__getitem__, (e["a"], e["b"]))
    g.add_edge(a["name"], z["name"])
    assert sum(math.dist(x, y) for x, y in zip(e["trace"], e["trace"][1:])) * 11133 < 1200
    assert all(w.startswith("w") and w[1:].isdigit() for w in e["ways"])
assert len(g) == len(S)
assert all(g.degree(n) > 0 for n in names)
assert len(manifest["joins"]) == 5
countries = {}
for tag in d["countries"]:
    sites = [s for s in S if s["country"] == tag and s["kind"] not in ["border", "loop"]]
    countries[tag] = dict(
        named=len(sites),
        yards=sum(s["kind"] == "yard" for s in sites),
        airfields=sum(a["country"] == tag for a in d["airports"]),
    )
assert sum(c["named"] for c in countries.values()) == 519
for t in (
    "Tallinn",
    "Vilnius",
    "Kaunas",
    "Narva",
    "Pärnu",
    "Tartu",
    "Valga",
    "Rokiškis",
    "Turmantas",
    "Joniškis",
    "Mažeikiai",
    "Võru",
    "Klaipėda",
):
    assert nx.has_path(g, "Rīga Centrālā", t), t
assert not nx.has_path(g, "Rīga Centrālā", "Gavys")
assert not nx.has_path(g, "Rīga Centrālā", "Muzejs")
assert set(a["code"] for a in d["airports"]) >= {"EETN", "EYVI", "EETU", "EYKA", "EVRA"}
assert [countries[tag]["airfields"] for tag in ["EE","LT"]] == [35,66]
# Threshold segments, water terminals and inactive strips cannot seed new fields.
assert not {"w1067589305","n4524471552","n8569020098","w470983939","w151171997","w1329068361"} & {
    a["code"] for a in d["airports"]
}
print("Baltic catalogue passed", countries, d["revision"])

