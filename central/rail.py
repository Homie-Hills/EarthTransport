"""Extract station-to-station paths without materialising a path for each OSM vertex."""

import math
from collections import Counter, defaultdict

import networkx as nx
import numpy as np
import shapely as sh
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree


def xy(p):
    return ((p[0] - 24) * 11133.1555555556, (57 - p[1]) * 11132.6222222222)


def ll(p):
    return [round(24 + p[0] / 11133.1555555556, 7), round(57 - p[1] / 11132.6222222222, 7)]


def centre(c):
    return c[0] if len(c) == 1 else sh.LineString(c).centroid.coords[0]


def rail_graph(data, border, tag, old, *, longitude_factor=0.62):
    ids = {}
    edges = {}
    stops = []
    aero = []
    omitted = []
    excluded = set()
    seen = set()
    for ref, t, c in data["rows"] + [
        (ref, t, [sh.geometry.shape(g).centroid.coords[0]]) for ref, t, g in data["areas"]
    ]:
        if ref in seen:
            continue
        seen.add(ref)
        k = t.get("railway")
        if t.get("aeroway") and not k:
            aero.append([ref, t, c])
            continue
        if k not in ("rail", "narrow_gauge", "station", "stop", "halt", "yard"):
            continue
        if (
            any(t.get(f) == "yes" for f in ("abandoned", "disused", "construction", "demolished", "closed"))
            or "end_date" in t
            or t.get("disused:railway") == k
        ):
            if t.get("name") and k in ("station", "halt", "yard"):
                omitted.append([ref, t["name"], "inactive"])
            continue
        if k in ("rail", "narrow_gauge"):
            if "crane" in (t.get("usage"), t.get("service")):
                continue
            service = bool(t.get("service"))
            pts = [ids.setdefault(tuple(pt), len(ids)) for pt in c]
            for a, b in zip(pts, pts[1:]):
                if a != b:
                    edges[min(a, b), max(a, b)] = (ref, service, k)
        elif t.get("name"):
            p = centre(c)
            if not sh.intersects_xy(border, *p):
                continue
            if t.get("station") in ("subway", "light_rail", "monorail", "tram") or (
                k == "stop"
                and t.get("train") != "yes"
                and any(t.get(x) == "yes" for x in ("subway", "tram", "light_rail"))
            ):
                omitted.append([ref, t["name"], "urban transit"])
                continue
            stops.append((dict(station=0, halt=1, yard=2, stop=3)[k], ref, t["name"].strip(), p, k))
    coords = np.array(list(ids))
    lands = sh.intersects_xy(border, coords[:, 0], coords[:, 1])
    pos = (coords - [24, 57]) * [11133.1555555556, -11132.6222222222]
    metric = pos * [longitude_factor, 1]
    tree = cKDTree(metric)
    kinds = defaultdict(set)
    trunk = set()
    for (a, b), (_, service, gauge) in edges.items():
        kinds[a].add(gauge)
        kinds[b].add(gauge)
        if not service:
            trunk.update((a, b))
    byref = {s["ref"]: s for s in old if s["country"] == tag and s["ref"]}
    names = defaultdict(list)
    sites = {}
    for _, ref, name, p, k in sorted(stops, key=lambda s: (s[1] not in byref, s[0], s[1])):
        px = xy(p)
        mp = (px[0] * longitude_factor, px[1])
        options, indices = tree.query(mp, k=min(len(pos), 30))
        candidates = [
            (distance + 12 * (u not in trunk), int(u), distance)
            for distance, u in zip(options, indices)
            if lands[u]
        ]
        if not candidates or (near := min(candidates))[2] > 65:
            omitted.append([ref, name, "no nearby rail"])
            continue
        _, v, distance = near
        same = next((i for i in names[name.casefold()] if math.dist(metric[i], mp) < 185), None)
        if k == "stop" and same is None:
            # A platform and its parent halt can have different disambiguators.
            # Merge only when both the base name and physical platform agree.
            label = name.partition(" (")[0].casefold()
            same = next(
                (
                    u
                    for u in tree.query_ball_point(mp, 25)
                    if u in sites and sites[u]["name"].partition(" (")[0].casefold() == label
                ),
                None,
            )
        if same is not None or v in sites:
            other = sites[v if same is None else same]
            if name != other["name"] and name not in other.get("aliases", []):
                other.setdefault("aliases", []).append(name)
            omitted.append([ref, name, "same platform as " + other["ref"]])
            continue
        sites[v] = dict(name=name, kind=k, p=px, ref=ref, country=tag)
        if ref in byref:
            sites[v]["old"] = byref[ref]
        names[name.casefold()].append(v)
    for v in sites:
        for u in tree.query_ball_point(metric[v], 9):
            if v != u and lands[u] and (kinds[v] & kinds[u]):
                edges.setdefault((min(u, v), max(u, v)), ("", False, "platform"))
    del kinds, tree, trunk
    pair = np.asarray(list(edges), dtype=np.int32)
    pair = pair[lands[pair].all(axis=1)]
    a, b = pair.T
    wt = np.linalg.norm(metric[a] - metric[b], axis=1)
    wt *= np.fromiter((1.8 if edges[int(u), int(v)][1] else 1.0 for u, v in pair), float)
    g = csr_matrix((np.r_[wt, wt], (np.r_[a, b], np.r_[b, a])), shape=(len(coords),) * 2)
    costs, prev, source = dijkstra(g, indices=list(sites), min_only=True, return_predecessors=True)
    valid = (source[a] != source[b]) & (source[a] >= 0) & (source[b] >= 0)
    best = {}
    for u, v, w in zip(a[valid], b[valid], wt[valid]):
        x, y = sorted([int(source[u]), int(source[v])])
        distance = float(costs[u] + w + costs[v])
        if (x, y) not in best or best[x, y][0] > distance:
            best[x, y] = (distance, int(u), int(v))
    H = nx.Graph()
    H.add_nodes_from(sites)

    def to_source(v):
        path = [v]
        while prev[v] >= 0:
            v = int(prev[v])
            path.append(v)
        return path

    for w, u, v in sorted(best.values()):
        i, j = int(source[u]), int(source[v])
        if j in nx.single_source_dijkstra_path_length(H, i, cutoff=w * 1.45, weight="w"):
            continue
        path = to_source(u)[::-1] + to_source(v)
        refs = [edges[min(r, s), max(r, s)][0] for r, s in zip(path, path[1:])]
        if not any(refs):
            omitted.append([sites[j]["ref"], sites[j]["name"], "platform transfer to " + sites[i]["name"]])
            continue
        H.add_edge(i, j, w=w, path=[tuple(pos[n]) for n in path], ways=refs, start=i)
    print(
        tag,
        len(ids),
        "vertices",
        len(sites),
        "sites",
        H.size(),
        "links",
        Counter(dict(H.degree()).values()),
        flush=True,
    )
    return H, sites, omitted, aero


def path_from(H, u, v):
    e = H[u][v]
    return (e["path"], e["ways"]) if e["start"] == u else (e["path"][::-1], e["ways"][::-1])


def connect(H, u, v, path, ways):
    assert len(path) == len(ways) + 1 and u != v and not H.has_edge(u, v)
    H.add_edge(u, v, path=path, ways=ways, w=sh.LineString(path).length, start=u)
