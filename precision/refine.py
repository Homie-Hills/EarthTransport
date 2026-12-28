"""Rebuild the accuracy pass from the pinned Baltic plan and source snapshots."""

import sys
import math
import runpy
import itertools
from pathlib import Path
import networkx as nx
import shapely as sh

root = Path(__file__).resolve().parent
prior = root.parent / "baltic"
source = runpy.run_path(str(prior / "compile.py"))
b, xy, ll, graph = (source[k] for k in ("b", "xy", "ll", "graph"))
doc = b.read(prior / "data/network.json")
manifest = b.read(prior / "data/manifest.json")
S = doc["stations"]
sites = {s["name"]: s for s in S}
edges = [dict(e, a=S[e["a"]]["uid"], b=S[e["b"]]["uid"]) for e in doc["links"]]
# Permanent per-country number, mapped endpoint, free exit axis (0 E/W, 1 N/S).
# Keep numbers stable when extending the list. The line numbers participate
# in RnR's saved station and line keys.
ends = {
    "EE": {
        "Kopli kaubajaam": (1, (24.6974791, 59.4601007), 1),
        "Vaivara": (2, (27.7413493, 59.3983595), 1),
        "Maardu": (3, (24.8282233, 59.4987112), 0),
    },
    "LT": {
        "Utena": (1, (25.6400046, 55.4860025), 0),
        "Alytus": (2, (24.0227323, 54.4399037), 0),
        "Pakruojis": (3, (23.8468653, 55.9685163), 0),
    },
}

# A destination is a surveyed rail endpoint, never a synthetic passenger station.
# Match exact vertices, including the shared approach to the port near Maardu.
survey = []
for tag in ends:
    data = b.read(Path(sys.argv[1]) / "baltic" / (tag + ".json"))
    assert data["meta"]["sha256"] == b.read(root / "data/sources.json")[tag]["sha256"]
    border = sh.geometry.shape(data["boundary"])
    sh.prepare(border)
    G, _, stops, *_ = graph(tag, data, border)
    for name, (line, p, axis) in ends[tag].items():
        (node,) = [v for v, t in stops.items() if t["name"] == name]
        path = nx.shortest_path(G, node, xy(p), weight="w")
        start = sites["EE · 156" if name == "Maardu" else name]
        if name == "Maardu":
            split = min(range(len(path)), key=lambda i: math.dist(xy(start["coord"]), path[i]))
            assert math.dist(xy(start["coord"]), path[split]) < 110
            path = path[split:]
        pairs = list(itertools.pairwise(path))
        assert any(G[u][v]["usage"] == "branch" for u, v in pairs)
        assert all(G[u][v]["ref"] != "platform" for u, v in pairs)
        route = sh.LineString(path)
        count = math.ceil(route.length / 900)
        survey.append(
            dict(
                country=tag,
                origin=start["name"],
                endpoint=p,
                sections=count,
                length_blocks=round(route.length, 1),
                approach_offset_blocks=round(math.dist(xy(start["coord"]), path[0]), 1),
                ways=list(dict.fromkeys(G[u][v]["ref"] for u, v in pairs)),
            )
        )
        cuts = [0]
        for i in range(1, count):
            point = route.interpolate(i / count, normalized=True).coords[0]
            cuts.append(min(range(len(path)), key=lambda j: math.dist(point, path[j])))
        cuts.append(len(path) - 1)
        for piece, (i, j) in enumerate(itertools.pairwise(cuts), 1):
            coord = ll(path[j])
            label = tag + " · " + name.split()[0] + (" " + str(piece) if j < len(path) - 1 else " F")
            end = dict(
                kind="loop",
                country=tag,
                sid={"EE": 1500000, "LT": 2500000}[tag] + line * 100 + piece,
                uid=tag + "/branch-" + str(line) + "-" + str(piece),
                ref="",
                name=label,
                coord=coord,
                build=coord,
            )
            S.append(end)
            sites[label] = end
            a, c = start, end
            section = path[i : j + 1]
            if xy(a["coord"])[axis] > xy(c["coord"])[axis]:
                section = section[::-1]
                a, c = c, a
            refs = list(dict.fromkeys(G[x][y]["ref"] for x, y in itertools.pairwise(section)))
            trace = list(map(ll, sh.LineString(section).simplify(0.8).coords))
            edges.append(dict(a=a["uid"], b=c["uid"], ns=axis, trace=trace, ways=refs))
            start = end

(root / "data/branches.json").write_text(b.canonical(survey), encoding="utf8")

# Resolve cardinal directions in the platform's own frame. Pick the departure
# end facing the next part of the mapped route, except at a two-port bend.
byid = {s["uid"]: s for s in S}
ports = {s["uid"]: {} for s in S}
for e in edges:
    a, c = e["a"], e["b"]
    ports[a][2 * e["ns"] + 1] = c
    ports[c][2 * e["ns"]] = a


def micro(s, vertical):
    pos = xy(s["coord"])
    exits = ports[s["uid"]]
    main = (2, 3) if vertical else (0, 1)

    def arm(port):
        if port not in exits:
            return 0
        if main[0] not in exits:
            return -1
        if main[1] not in exits:
            return 1
        return 1 if xy(byid[exits[port]]["coord"])[int(vertical)] > pos[int(vertical)] else -1

    s.update(
        micro=True,
        vertical=vertical,
        northArm=arm(1 if vertical else 2),
        southArm=arm(0 if vertical else 3),
    )


# East/south offsets in 1:10 blocks. The Kirsi and Aardla source centres are
# just eight blocks apart. Keep both platforms and divide the displacement.
adjust = {
    "Tallinn": (0, 0, True),
    "Lilleküla": (-12, -8, True),
    "Kitseküla": (24, -19, False),
    "Tondi": (10, 6, True),
    "Järve": (-50, -10, False),
    "Tallinn-Väike": (0, 55, True),
    "Tartu": (-25, 0, True),
    "Kirsi": (50, 10, True),
    "Aardla": (-50, 0, True),
    "Puka": (0, 0, True),
    "Valga · J": (0, 0, False),
    "Vilnius · J": (0, 0, False),
    "Turmantas": (0, 112, True),
    "Kopli kaubajaam": (0, 0, False),
    "EE · 156": (0, 0, True),
    "Vaivara": (0, 0, False),
    "Utena": (0, 0, True),
    "Alytus": (0, 0, False),
    "Pakruojis": (0, 0, False),
}
for name, (dx, dz, vertical) in adjust.items():
    s = sites[name]
    x, z = xy(s["coord"])
    s["build"] = ll((x + dx, z + dz))
    micro(s, vertical)
for s in S:
    if "/branch-" in s["uid"]:
        micro(s, min(ports[s["uid"]]) >= 2)
for e in edges:
    a, c = byid[e["a"]], byid[e["b"]]
    if xy(c["build"])[e["ns"]] - xy(a["build"])[e["ns"]] <= 130:
        print("short", a["name"], c["name"])
packs = [
    dict(
        country=t,
        stations=[s for s in S if s["country"] == t],
        airports=[a for a in doc["airports"] if a["country"] == t],
        links=[],
    )
    for t in doc["countries"]
]
plan, groups = b.assemble(packs, edges, manifest["hubs"], doc["prime"])
print(plan["revision"], len(plan["links"]), groups)
(root / "data/network.json").write_text(b.canonical(plan), encoding="utf8")
