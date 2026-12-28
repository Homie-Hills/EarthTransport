"""Pick terrain tests by structure and distance before inspecting any game outcomes."""

import json
from collections import defaultdict

import networkx as nx
from expansion import NEW
from merge import ROOT, SOURCE, WORK, read
from shapely import LineString
from viaducts import promote


def length(path):
    return LineString([(x * 11133.15555556, -y * 11132.62222222) for x, y in path]).length


def plan():
    doc = read(WORK / "panel/network.json")
    records = promote(doc, read(WORK / "panel/structures.json"), SOURCE)
    stats = read(ROOT / "results/panel.json")
    sites = doc["stations"]
    links = doc["links"]
    structures = defaultdict(list)
    for i, k, path in records:
        structures[i].append((k, length(path)))
    controls = read(ROOT / "results/WestTerrainLocalC.json")["requests"]
    matrix = {}
    for tag, info in stats.items():
        G = nx.Graph()
        candidates = []
        for i, e in enumerate(links):
            a, b = e["a"], e["b"]
            s, t = sites[a], sites[b]
            if s["country"] != tag:
                continue
            assert t["country"] == tag and s["hub"] == t["hub"]
            G.add_edge(a, b)
            guide = length(e["trace"])
            if not 220 <= guide <= 630:
                continue
            feature, extent = max(
                structures[i],
                key=lambda v: ((v[0] == 3) * 3 + (v[0] == 1 and v[1] >= 45) * 2, v[1]),
                default=(0, 0),
            )
            if extent < 18:
                feature = 0
            named = sum(site["kind"] == "station" for site in [s, t])
            score = (
                {3: 300, 1: 160, 2: 65, 0: 0}[feature]
                + named * 35
                + min(60, extent / 2)
                - abs(guide - 355) * 0.25
            )
            candidates.append((score, i, feature, extent, guide))
        assert G.number_of_nodes() == sum(s["country"] == tag for s in sites)
        assert nx.number_connected_components(G) == info["components"]
        assert len({sites[i]["hub"] for i in G}) == info["components"]
        used = set()
        picks = []
        for score, i, k, extent, guide in sorted(candidates, reverse=True):
            e = links[i]
            a, b = e["a"], e["b"]
            s, t = sites[a], sites[b]
            if {a, b} & used or any(p["request"].split(" > ")[0] in [s["name"], t["name"]] for p in picks):
                continue
            used.update([a, b])
            picks.append(
                {
                    "request": s["name"] + " > " + t["name"],
                    "index": i,
                    "guide": round(guide, 1),
                    "feature": ["ordinary", "tunnel", "bridge", "viaduct"][k],
                    "span": round(extent, 1),
                }
            )
            if len(picks) == 3:
                break
        matrix[tag] = {
            "candidates": picks,
            "airport": info.get("airport"),
            "sites": len(G),
            "components": nx.number_connected_components(G),
        }
        if tag in NEW:
            print(tag, picks[:2], info.get("airport"))
    requests = [m["candidates"][0]["request"] for t, m in matrix.items() if t in NEW and m["candidates"]]
    requests.extend(m["airport"] for t, m in matrix.items() if t in NEW and m["airport"])
    # Hold out a different seed, reversed build order, both other eligible
    # viaduct links, and the next highest ranked South Asian and Andean tests.
    alternate = [
        "Rinadeena > Hall's Creek",
        "落馬洲 Lok Ma Chau > HK · C23",
        "HK · C10 > HK · C9",
        matrix["LK"]["candidates"][1]["request"],
        matrix["EC"]["candidates"][1]["request"],
        "VHHH",
    ]
    (ROOT / "results/samples.json").write_text(
        json.dumps(
            {"controls": controls, "expansion": requests, "alternate": alternate, "regions": matrix},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    plan()
