"""Stable batch selections for the lab, with small targeted tests before regional generation."""

import json
from collections import defaultdict
from pathlib import Path

import networkx as nx

root = Path(__file__).resolve().parent
data = root / "data"
base = json.loads((root.parent / "europe/data/network.json").read_bytes())
plan = json.loads((data / "network.json").read_bytes())
sites, links, fields = plan["stations"], plan["links"], plan["airports"]
n, m = len(base["stations"]), len(base["airports"])
g = nx.Graph()
groups = defaultdict(list)


def assign(tag, task, p):
    groups["Extension"].append(task)
    if tag == "PL":
        groups["Poland"].append(task)
        lon, lat = p
        groups[f"PL-{int(lon)}-{int(lat)}"].append(task)
    else:
        groups["International"].append(task)
        groups[tag].append(task)


for i, e in enumerate(links):
    a, b = e["a"], e["b"]
    key = "L" + str(i)
    g.add_edge(a, b, key=key)
    if max(a, b) < n:
        groups["Baseline"].append(key)
        continue
    tag = next((sites[v]["country"] for v in (a, b) if sites[v]["country"] != "PL"), "PL")
    assign(tag, key, e["trace"][len(e["trace"]) // 2])
    if min(a, b) < n:
        groups["Approaches"].append(key)
    if sites[a]["country"] != sites[b]["country"]:
        groups["Borders"].append(key)
for i, s in enumerate(sites[n:], n):
    assign(s["country"], "S" + str(i), s["coord"])
for i, a in enumerate(fields[m:], m):
    key = "A" + str(i)
    assign(a["country"], key, a["coord"])
    groups["Fields"].append(key)
for name in ("Approaches", "Borders"):
    for key in groups[name].copy():
        e = links[int(key[1:])]
        for u in [e["a"], e["b"]]:
            for v, attr in g[u].items():
                if attr["key"] not in groups[name]:
                    groups[name].append(attr["key"])
cities = {
    "Warszawa Centralna",
    "Kraków Główny",
    "Wrocław Główny",
    "Gdańsk Główny",
    "Poznań Główny",
    "Katowice",
    "Łódź Fabryczna",
    "Szczecin Główny",
    "Lublin Główny",
    "Rzeszów Główny",
    "Olsztyn Główny",
    "Białystok",
    "Ostrava hlavní nádraží",
    "Dresden Hauptbahnhof",
    "Žilina",
    "Frankfurt (Oder)",
}
cities.add("Dresden Hbf")
for i, s in enumerate(sites):
    if s["name"] in cities:
        groups["Hubs"].extend(t["key"] for t in g[i].values())
for name in ("Approaches", "Borders", "Hubs"):
    groups["Pilot"].extend(groups.get(name, []))
for tag in ("DE", "CZ", "SK", "PL"):
    air = next((k for k in groups.get(tag if tag != "PL" else "Poland", []) if k.startswith("A")), None)
    if air:
        groups["Pilot"].append(air)
for key, values in groups.items():
    groups[key] = list(dict.fromkeys(values))
assert len(groups["Baseline"]) == len(base["links"])
assert len(groups["Extension"]) == len(sites) + len(links) + len(fields) - n - m - len(base["links"])
(data / "groups.json").write_text(
    json.dumps(dict(revision=plan["revision"], groups=groups), separators=(",", ":")), encoding="utf8"
)
print({k: len(v) for k, v in groups.items() if not k.startswith("PL-")})
