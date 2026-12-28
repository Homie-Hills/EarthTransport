"""Select complete mapped runs, including intermediate sites, for the real server."""

import json
import sys
from pathlib import Path

import networkx as nx

C = json.loads((Path(__file__).resolve().parents[1] / "data/network.json").read_text(encoding="utf8"))
S = C["stations"]
G = nx.Graph()
for i, e in enumerate(C["links"]):
    G.add_edge(S[e["a"]]["name"], S[e["b"]]["name"], key="L" + str(i))
routes = [
    ("Valga", "Tartu"),
    ("Valga", "Antsla"),
    ("Robeža 3", "Turmantas"),
    ("Robeža 4", "Joniškis"),
    ("Robeža 5", "Mažeikiai"),
    ("Robeža 8", "Rokiškis"),
    ("Tallinn", "Kitseküla"),
    ("Tallinn", "Tondi"),
    ("Vilnius", "Oro uostas"),
    ("Vilnius", "Pavilnys"),
]
routes.append(("Tartu", "Kirsi"))
routes += [
    ("Tallinn", "EE · Kopli F"),
    ("Vaivara", "EE · Vaivara F"),
    ("EE · 156", "EE · Maardu F"),
    ("Utena", "LT · Utena F"),
    ("Alytus", "LT · Alytus F"),
    ("Pakruojis", "LT · Pakruojis F"),
    ("Kitseküla", "Tallinn-Väike"),
    ("Tondi", "Järve"),
]
if sys.argv[2] == "Smoke":
    routes = [
        ("Valga", "Valga · J"),
        ("Robeža 3", "Turmantas"),
        ("Tallinn", "Tallinn-Väike"),
        ("Kirsi", "Aardla"),
        ("Lilleküla", "Tondi"),
        ("Vilnius · J", "Oro uostas"),
        ("Pakruojis", "LT · Pakruojis F"),
        ("Vaivara", "EE · Vaivara F"),
    ]
work = []
for a, b in routes:
    path = nx.shortest_path(G, a, b)
    work.extend(G[u][v]["key"] for u, v in zip(path, path[1:]))
if sys.argv[2] != "Smoke":
    work.extend(
        "A" + str(i) for i, a in enumerate(C["airports"]) if a["code"] in ("EETN", "EYVI", "EETU", "EYKA")
    )
Path(sys.argv[1], "pilot.txt" if sys.argv[2] == "Report" else "only.txt").write_text(
    "\n".join(dict.fromkeys(work)), encoding="ascii"
)
