"""Local switch geometry only. No assumptions about vehicle length or clearance."""

import csv
import itertools
import json
from pathlib import Path
import sys

import networkx as nx


def test(folder):
    def read(k):
        return json.loads((folder / (k + ".json")).read_text(encoding="utf8"))

    names = {s["name"] for s in read("catalog")["stations"] if s["kind"] not in ("border", "loop")}
    rows = read("progress")["railSites"]
    graph = read("graph")
    tracks = nx.Graph()
    for n in graph:
        u = tuple(n["pos"])
        tracks.add_node(u, name=n["Name"])
        for v in n["edges"]:
            tracks.add_edge(u, tuple(v))
    for r in rows:
        if r["state"] == "Placed" and r["Nodes"]:
            tracks.remove_edges_from(itertools.pairwise(map(tuple, r["Nodes"])))
    # An ordered rail edge represents a fixed locomotive facing. Moving in reverse
    # follows a permitted transition backwards without flipping the locomotive.
    orientations = nx.Graph()
    for n in graph:
        u = tuple(n["pos"])
        for previous, options in zip(n["edges"], n["turns"], strict=True):
            a = tuple(previous)
            if not tracks.has_edge(a, u):
                continue
            for option in options:
                v = tuple(option)
                if tracks.has_edge(u, v) and a != v:
                    orientations.add_edge((a, u), (u, v))
    component = {edge: i for i, group in enumerate(nx.connected_components(orientations)) for edge in group}
    results = []
    for members in nx.connected_components(tracks):
        stations = {tracks.nodes[p].get("name") for p in members} & names
        if not stations:
            continue
        assert len(stations) == 1, stations
        yard = tracks.subgraph(members)
        can_flip = any(
            (a, b) in component and component[a, b] == component.get((b, a)) for a, b in yard.edges
        )
        results.append(
            dict(name=stations.pop(), nodes=len(members), cycles=len(nx.cycle_basis(yard)), turn=can_flip)
        )
    assert len(results) == sum(r["state"] == "Placed" and r["Name"] in names for r in rows)
    return sorted(results, key=lambda r: r["name"])


if __name__ == "__main__":
    rows = test(Path(sys.argv[1]))
    print(
        "Named stations",
        len(rows),
        "with cycles",
        sum(r["cycles"] > 0 for r in rows),
        "with facing reversal",
        sum(r["turn"] for r in rows),
    )
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0])
            w.writeheader()
            w.writerows(rows)
