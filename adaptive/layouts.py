"""Build scale-specific portal assignments from the 1:10 source graph.
Signed IDs retain the exact traced geometry through intermediate stops.
"""

import hashlib
import json
import math
import sys
from pathlib import Path

import networkx as nx
import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "central"))
import layout
import rail

src = here.parent / "west/data"


def load(name):
    return json.loads((src / name).read_bytes())


data = load("network.json")
stations, links = data["stations"], data["links"]
depots = {t["uid"] for t in load("facilities.json")}
g0 = nx.Graph()
for i, e in enumerate(links):
    g0.add_edge(e["a"], e["b"], route=[i + 1], start=e["a"])
assert len(g0) == len(stations) and g0.number_of_edges() == len(links)


def flip(path):
    return [-i for i in reversed(path)]


def project(scale):
    print("Scale", scale, flush=True)
    xz = np.array([rail.xy(t["coord"]) for t in stations]) * 10 / scale
    graph = g0.copy()
    groups = {i: [i] for i in range(len(stations))}

    def distance(u, v):
        return math.dist(xz[u], xz[v])

    def route(u, v):
        edge = graph[u][v]
        return edge["route"] if edge["start"] == u else flip(edge["route"])

    def priority(i):
        t = stations[i]
        return (
            t["uid"] in depots,
            t["uid"] == t["hub"],
            t["kind"] in ("station", "yard"),
            t["kind"] not in ("loop", "border"),
            g0.degree(i) != 2,
            -i,
        )

    def combine(u, v):
        groups[u].extend(groups.pop(v))
        graph.remove_node(v)

    # Within a station district remove redundant paths only if a short
    # local alternative exists at this scale. Never drop a cut edge.
    protected = {i for i, s in enumerate(stations) if s["uid"] in depots}
    for u, v in graph.edges:
        graph[u][v]["length"] = distance(u, v)
    for gap, u, v in sorted(((distance(u, v), u, v) for u, v in graph.edges), reverse=True):
        if gap > 225 or u in protected or v in protected or min(graph.degree(u), graph.degree(v)) <= 1:
            continue
        old = graph[u][v].copy()
        graph.remove_edge(u, v)
        if v not in nx.single_source_dijkstra_path_length(graph, u, cutoff=325, weight="length"):
            graph.add_edge(u, v, **old)
    for gap, u, v in sorted((distance(u, v), u, v) for u, v in graph.edges):
        if gap > 104:
            break
        if not graph.has_edge(u, v) or u in protected or v in protected:
            continue
        if graph.degree(u) + graph.degree(v) > 6 or set(graph[u]) & set(graph[v]):
            continue
        if graph.degree(u) == graph.degree(v) == 1:
            continue
        if priority(v) > priority(u):
            u, v = v, u
        if max(distance(u, k) for k in groups[v]) > 105:
            continue
        for w in list(graph[v]):
            if w != u:
                graph.add_edge(u, w, start=u, route=route(u, v) + route(v, w))
        combine(u, v)
    # Remove intermediate stopping points on the same line before merging any junction.
    # Endpoints and forks remain in their true order. Never merge disconnected services.
    for i in sorted(graph, key=priority):
        if graph.degree(i) != 2 or stations[i]["uid"] in depots:
            continue
        a, b = sorted(graph[i], key=lambda j: (distance(i, j), j))
        if distance(a, i) > 140 or graph.has_edge(a, b):
            continue
        if distance(a, b) > 1100:
            continue
        if (
            priority(i) > priority(a)
            and graph.degree(a) == 2
            and not graph.has_edge(i, next(v for v in graph[a] if v != i))
        ):
            continue
        path = route(a, i) + route(i, b)
        graph.add_edge(a, b, start=a, route=path)
        combine(a, i)
    # Co-locate closely spaced branch points only when the resulting site has
    # a unique native portal for every arm. Preserve cycles and all terminals.
    for gap, u, v in sorted((distance(u, v), u, v) for u, v in graph.edges):
        if gap > 108:
            break
        if not graph.has_edge(u, v) or graph.degree(u) + graph.degree(v) > 6:
            continue
        if graph.degree(u) == 1 or graph.degree(v) == 1 or set(graph[u]) & set(graph[v]):
            continue
        if priority(v) > priority(u):
            u, v = v, u
        if stations[v]["uid"] in depots or stations[u]["uid"] in depots:
            continue
        for w in list(graph[v]):
            if w != u:
                graph.add_edge(u, w, start=u, route=route(u, v) + route(v, w))
        combine(u, v)
    # Retain the most useful name of a shared site. The original geographic
    # junction remains its anchor even where the alias came from a halt.
    chosen = {i: max(members, key=priority) for i, members in groups.items()}
    rows = {
        i: {"uid": i, "p": xz[i], "kind": stations[j]["kind"], "name": stations[j]["name"]}
        for i, j in chosen.items()
    }
    segments = [(u, v, [], route(u, v)) for u, v in graph.edges]
    layout.ll = lambda p: rail.ll(np.array(p) * scale / 10)
    assignments = layout.place(rows, segments, [], iterations=600, check_cycles=True, compact=True)
    edges = []
    for e, (u, v, _, path) in zip(assignments, segments):
        if e["a"] != u:
            path = flip(path)
        edges.append([chosen[e["a"]], chosen[e["b"]], int(e["ns"]), path])
    sites = []
    for i, j in chosen.items():
        s = rows[i]
        sites.append(
            [
                j,
                s["build"],
                int(s.get("vertical", 0)),
                s.get("northArm", 0),
                s.get("southArm", 0),
                sorted(set(groups[i]) - {j}),
            ]
        )
    assert sorted(k for j, *_, group in sites for k in [j] + group) == list(range(len(stations)))
    print("represented source traces", len({abs(k) for *_, path in edges for k in path}))
    assert nx.number_connected_components(graph) == nx.number_connected_components(g0)
    payload = {"scale": scale, "source": data["revision"], "sites": sites, "edges": edges}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    (here / "data" / f"layout-{scale}.json").write_bytes(raw)
    print("Saved", scale, len(rows), len(edges), hashlib.sha256(raw).hexdigest()[:10], flush=True)


if __name__ == "__main__":
    for scale in map(int, sys.argv[1:] or [25, 50, 100]):
        project(scale)
