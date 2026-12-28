"""Check the Slovak extraction or a joined plan against the dated OSM snapshot.

From EarthTransport use python -B west/sk/audit.py [--network west/data/network.json].
All checks operate on the source traces, before in-game track placement.
"""

import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "central"))
import layout
import normalize
import rail
import topology


def national(data, area):
    H, S, omitted, _ = rail.rail_graph(data, area, "SK", [])
    normalize.apply(data, H, S, omitted)
    for v in list(nx.isolates(H)):
        print("Isolated", S[v]["name"])
        H.remove_node(v)
        del S[v]
    topology.forks(H, S)
    segments = topology.split(H, S)
    for index, s in enumerate(S.values()):
        s["uid"] = index
    return list(S.values()), layout.place(S, segments, [])


def metric(geometry):
    # Local equirectangular approximation near 48.7 N. Lengths count each
    # parallel track separately. They are not timetable or unique route-km.
    return sh.transform(geometry, lambda p: (p - [19.5, 48.7]) * [73600, 111200])


def coverage(rows, area, traces):
    eligible = {}
    for ref, tags, points in rows:
        if tags.get("railway") not in ("rail", "narrow_gauge") or len(points) < 2:
            continue
        if tags.get("service") or tags.get("usage") not in (
            "main",
            "branch",
            "tourism",
        ):
            continue
        if "end_date" in tags or tags.get("disused:railway") == tags["railway"]:
            continue
        if any(
            tags.get(k) == "yes"
            for k in ("abandoned", "disused", "construction", "closed")
        ):
            continue
        eligible[ref] = (tags["usage"], sh.LineString(points))
    usage, geometries = zip(*eligible.values())
    lines = np.array(geometries)
    cut = ~sh.covers(area, lines)
    lines[cut] = sh.intersection(lines[cut], area)
    parts, source = sh.get_parts(lines, return_index=True)
    lines = metric(parts)
    lengths = sh.length(lines)
    counts = np.ceil(lengths / 50).astype(int)
    ids = np.repeat(np.arange(len(lines)), counts)
    weights = lengths[ids] / counts[ids]
    midpoints = np.arange(len(ids)) + 0.5 - (np.cumsum(counts) - counts)[ids]
    samples = sh.line_interpolate_point(lines[ids], midpoints * weights)
    index = sh.STRtree(metric(traces))
    pairs, distances = index.query_nearest(
        samples, return_distance=True, all_matches=False
    )
    assert np.array_equal(pairs[0], np.arange(len(samples)))
    missed = np.bincount(
        source[ids], weights=weights * (distances > 150), minlength=len(usage)
    )
    total = np.bincount(source, weights=lengths, minlength=len(usage))
    for kind in sorted(set(usage)):
        mask = np.array(usage) == kind
        length = total[mask].sum()
        gap = missed[mask].sum()
        print(
            f"{kind} {length / 1000:.1f} track-km, {gap / 1000:.1f} km beyond 150 m, "
            f"{100 * (1 - gap / length):.2f}% within 150 m"
        )
    refs = list(eligible)
    print(
        "Largest gaps by way (m)",
        [(refs[i], round(missed[i])) for i in np.argsort(-missed)[:8]],
    )


def check_names(data, area, named):
    """Count every named station, stop, halt and yard inside the SK polygon."""
    lookup = defaultdict(list)
    for site in named.values():
        for name in [site["name"], *site.get("aliases", [])]:
            lookup[name.casefold()].append(rail.xy(site["coord"]))
    unmatched = {}
    nearby = set()
    exact = set()
    areas = [
        (ref, tags, [sh.geometry.shape(shape).centroid.coords[0]])
        for ref, tags, shape in data["areas"]
    ]
    for ref, tags, coords in data["rows"] + areas:
        if tags.get("railway") not in (
            "station",
            "stop",
            "yard",
            "halt",
        ) or not tags.get("name"):
            continue
        point = rail.centre(coords)
        if not sh.intersects_xy(area, *point):
            continue
        if ref in named:
            assert math.dist(rail.xy(point), rail.xy(named[ref]["coord"])) < 0.01
            exact.add(ref)
        elif any(
            math.dist(rail.xy(point), p) < 185 for p in lookup[tags["name"].casefold()]
        ):
            nearby.add(ref)
        else:
            unmatched[ref] = tags["name"]
    print(
        "Exact references",
        len(exact),
        "nearby names or aliases",
        len(nearby),
        "unmatched",
        unmatched,
    )
    assert exact == set(named)
    # December 2026 snapshot: funicular and stop, disconnected ČHZ,
    # isolated broad-gauge yard, inactive Bratislava-Filiálka.
    assert set(unmatched) == {
        "n30933044",
        "n10607631266",
        "n475488833",
        "n11130574947",
        "n12136649676",
    }


def check(data, area, stations, links, joined):
    graph = nx.Graph()
    crossings = Counter()
    traces = []
    tags = {ref: t for ref, t, _ in data["rows"]}
    sites = {i: s for i, s in enumerate(stations) if s["country"] == "SK"}
    named = {s["ref"]: s for s in sites.values() if s.get("ref")}
    indices = {s["ref"]: i for i, s in sites.items() if s.get("ref")}
    assert len(named) == sum(bool(s.get("ref")) for s in sites.values())
    check_names(data, area, named)
    graph.add_nodes_from(sites)
    for link in links:
        a, b = link["a"], link["b"]
        if a not in sites and b not in sites:
            continue
        traces.append(sh.LineString(link["trace"]))
        if a not in sites or b not in sites:
            crossings[stations[b if b not in sites else a]["country"]] += 1
            continue
        assert not graph.has_edge(a, b) and a != b and link["ways"]
        graph.add_edge(a, b, ways=link["ways"])
    # For a frontier segment, the entire unsplit way list may be cited,
    # including ways present only in the neighbouring country's cache.
    groups = sorted(nx.connected_components(graph), key=len, reverse=True)
    for component in groups:
        refs = {
            r
            for _, _, e in graph.subgraph(component).edges(data=True)
            for r in e["ways"]
        }
        gauges = [
            set(tags[r]["gauge"].split(";"))
            for r in refs
            if r in tags and tags[r].get("gauge")
        ]
        assert not gauges or set.intersection(*gauges), (
            "incompatible gauges in a Slovak component"
        )
    print(
        len(named),
        "named sites, group sizes including junctions",
        [len(g) for g in groups],
    )
    assert max(dict(graph.degree).values()) <= 4
    if joined:
        print("Cross-border links", dict(crossings))
        assert crossings == {"CZ": 7, "PL": 3}
    for standard, narrow in [
        ("n206244063", "n11926340505"),
        ("n9456331910", "n9456331911"),
    ]:
        assert not nx.has_path(graph, indices[standard], indices[narrow])
    for alias, ref in normalize.PLATFORMS.items():
        assert alias in named[ref]["aliases"]
    shifts = [
        math.dist(rail.xy(s["coord"]), rail.xy(s["build"])) for s in named.values()
    ]
    print(
        "Named station shift (blocks), median, p95, max",
        np.percentile(shifts, [50, 95, 100]).round(2),
    )
    coverage(data["rows"], area, traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cache = (
        Path(os.environ.get("LOCALAPPDATA", ".")) / "EarthTransport/BuildLV/west-cache"
    )
    parser.add_argument("--source", type=Path, default=cache / "SK.json")
    parser.add_argument("--network", type=Path)
    args = parser.parse_args()
    data = json.loads(args.source.read_bytes())
    area = sh.geometry.shape(data["polygons"]["SK"])
    sh.prepare(area)
    if args.network:
        plan = json.loads(args.network.read_bytes())
        stations, links = plan["stations"], plan["links"]
    else:
        stations, links = national(data, area)
    check(data, area, stations, links, args.network is not None)


if __name__ == "__main__":
    main()
