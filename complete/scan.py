"""Local railway evidence. No station-by-station queries or additional downloads."""

import hashlib
import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import networkx as nx
import osmium as osm


def scan(tag, source, output):
    fp = osm.FileProcessor(str(source)).with_locations()
    places = []
    graph = nx.Graph()
    coords = {}
    kinds = ("turntable", "rail", "narrow_gauge", "roundhouse", "engine_shed", "depot")
    for item in fp.with_filter(
        osm.filter.TagFilter(
            *[("railway", k) for k in kinds], ("building", "roundhouse"), ("building", "engine_shed")
        )
    ):
        if item.is_relation() or any(
            item.tags.get(k) == "yes" for k in ("abandoned", "disused", "construction")
        ):
            continue
        kind = item.tags.get("railway") or item.tags.get("building")
        if item.is_node():
            pts = [(item.location.lon, item.location.lat)]
        else:
            pts = [(p.lon, p.lat) for p in item.nodes]
        if not pts:
            continue
        if kind in ("rail", "narrow_gauge"):
            if item.is_node() or "crane" in (item.tags.get("usage"), item.tags.get("service")):
                continue
            ids = [p.ref for p in item.nodes]
            coords.update(zip(ids, pts, strict=True))
            for u, v in pairwise(ids):
                if u != v:
                    graph.add_edge(
                        u,
                        v,
                        way=item.id,
                        service=item.tags.get("service") in ("siding", "spur", "yard"),
                        gauge=item.tags.get("gauge", kind),
                    )
        else:
            centre = [round((min(k) + max(k)) / 2, 7) for k in zip(*pts, strict=True)]
            places.append(dict(kind=kind, coord=centre, ref=item.type_str() + str(item.id)))

    tracks = classify(graph, coords, places)
    points = [coords[n] for n in graph if graph.degree(n) >= 3]
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    result = dict(
        places=places,
        tracks=tracks,
        switches=points,
        date=fp.header.get("osmosis_replication_timestamp"),
        sha256=digest,
    )
    print(
        tag, len(tracks), len(points), len(places), sum(p["kind"] == "triangle" for p in places), flush=True
    )
    (output / (tag + "-depots.json")).write_text(json.dumps(result), encoding="utf8")


def classify(graph, coords, places):
    """Measure yard track and record same-gauge triangles with three usable tails."""

    def vector(u, v):
        x, y = coords[u]
        lon, lat = coords[v]
        return (lon - x) * 111320 * math.cos(math.radians(y)), (lat - y) * 111320

    # Collapse degree-two vertices, then require three physically usable corners.
    # A straight crossing or a passing loop alone cannot reverse an engine.
    chain = nx.Graph()
    tracks = []
    for u, v, e in graph.edges(data=True):
        length = math.hypot(*vector(u, v))
        e["length"] = length
        tracks.append(
            [
                *(round((x + y) / 2, 7) for x, y in zip(coords[u], coords[v], strict=True)),
                round(length, 1),
                e["service"],
            ]
        )
    for u in graph:
        if graph.degree(u) != 3:
            continue
        for n in graph[u]:
            path = [u, n]
            length = graph[u][n]["length"]
            while graph.degree(path[-1]) == 2 and length < 1200:
                a, b = path[-2:]
                c = next(i for i in graph[b] if i != a)
                length += graph[b][c]["length"]
                path.append(c)
            if 40 < length < 1200 and graph.degree(path[-1]) == 3 and path[-1] > u:
                chain.add_edge(u, path[-1], path=path)
    for u in chain:
        for v in chain[u]:
            if v <= u:
                continue
            for w in chain[u].keys() & chain[v].keys():
                if w <= v:
                    continue
                ways = triangle_ways(graph, chain, vector, u, v, w)
                if ways:
                    places.append(
                        dict(
                            kind="triangle",
                            coord=[sum(z) / 3 for z in zip(coords[u], coords[v], coords[w], strict=True)],
                            ref="n" + str(u),
                            nodes=[u, v, w],
                            ways=sorted(ways),
                        )
                    )
    return tracks


def triangle_ways(graph, chain, vector, u, v, w):
    ways = set()
    gauges = set()

    def away(i, j):
        path = chain[i][j]["path"]
        for a, b in pairwise(path):
            ways.add(graph[a][b]["way"])
            gauges.add(graph[a][b]["gauge"])
        return path[1] if path[0] == i else path[-2]

    def angle(i, j, k):
        a, b = vector(i, j), vector(i, k)
        return math.degrees(
            math.atan2(abs(a[0] * b[1] - a[1] * b[0]), sum(x * y for x, y in zip(a, b, strict=True)))
        )

    def corner(i, j, k):
        a, b = away(i, j), away(i, k)
        tails = set(graph[i]) - {a, b}
        if len(tails) != 1:
            return False
        tail = tails.pop()
        return angle(i, a, b) < 55 and min(angle(i, tail, t) for t in (a, b)) > 125

    if all(corner(*abc) for abc in [(u, v, w), (v, w, u), (w, u, v)]) and len(gauges) == 1:
        return ways
    return None


if __name__ == "__main__":
    cache = Path(sys.argv[1])
    poland = Path(sys.argv[2])
    output = Path(sys.argv[3]) if len(sys.argv) > 3 else poland
    output.mkdir(parents=True, exist_ok=True)
    for tag, source in [
        ("LV", cache / "latvia.pbf"),
        ("LT", cache / "baltic/lithuania.pbf"),
        ("EE", cache / "baltic/estonia.pbf"),
        ("PL", poland / "podlaskie.pbf"),
    ]:
        scan(tag, source, output)
