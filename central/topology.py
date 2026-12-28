"""Connect mapped approaches, retain prior identities and separate long lines at real track points."""

import collections
import math

import networkx as nx
import shapely as sh
from rail import connect, ll, path_from, rail_graph, xy
from shapely.ops import substring


def align(p, q):
    return math.dist(p, q)


def extend(H, S, pl, foreign, region, tag, area, begin, end, box):
    # Allow shared tracks and station areas on either side of the border.
    combined = {"rows": [], "areas": []}
    bounds = sh.box(*box)
    sh.prepare(bounds)
    for d in (pl, foreign):
        combined["rows"].extend(
            r
            for r in d["rows"]
            if r[2]
            and box[0] - 0.15 <= r[2][0][0] <= box[2] + 0.15
            and box[1] - 0.15 <= r[2][0][1] <= box[3] + 0.15
        )
        combined["areas"].extend(d["areas"])
    g, t, _, aero = rail_graph(combined, bounds, tag, [])
    available = collections.defaultdict(list)
    for k, v in t.items():
        available[v["name"]].append(k)
    candidates = []
    for u in available[begin]:
        for v in available[end]:
            if nx.has_path(g, u, v):
                route = nx.shortest_path(g, u, v, weight="w")
                candidates.append((nx.path_weight(g, route, weight="w"), route))
    if not candidates:
        raise ValueError(
            (
                begin,
                end,
                "check corridor",
                sorted({v for v in available if v[:3] == begin[:3] or v[:3] == end[:3]})[:22],
            )
        )
    route = min(candidates)[1]
    byref = {s["ref"]: u for u, s in S.items() if s["ref"]}
    i = max(i for i, u in enumerate(route) if t[u]["ref"] in byref)
    route = route[i:]
    assert len(route) >= 2
    print(region, [t[u]["name"] for u in route], flush=True)
    # Split at an actual track vertex near the national boundary. Keep enough
    # distance to both terminals to accommodate the native station footprints.
    start = byref[t[route[0]]["ref"]]
    for i, (u, v) in enumerate(zip(route, route[1:])):
        path, ways = path_from(g, u, v)
        key = tag + "-" + t[v]["ref"]
        assert key not in S
        S[key] = t[v]
        if i == 0:
            at = next((j for j, q in enumerate(path) if sh.intersects_xy(area, *ll(q))), len(path) // 2)
            if sh.LineString(path).length < 365:
                assert 0 < at < len(path)
                connect(H, start, key, path, ways)
                H[start][key]["crossing"] = ll(path[at])
                start = key
                continue
            valid = [j for j in range(1, len(path) - 1) if any(ways[:j]) and any(ways[j:])]
            j = min(
                valid,
                key=lambda j: (
                    align(path[j], path[at])
                    + sum(3 * max(0, 178 - align(p, path[j])) for p in (path[0], path[-1]))
                ),
            )
            b = "frontier-" + region
            S[b] = dict(name="PL · " + region + " · border", kind="border", p=path[j], country="PL", ref="")
            connect(H, start, b, path[: j + 1], ways[:j])
            connect(H, b, key, path[j:], ways[j:])
        else:
            connect(H, start, key, path, ways)
        start = key
    return aero, sh.LineString([ll(t[u]["p"]) for u in route])


def anchor(H, S, base):
    # The original line represents all adjacent stops already. Additional exits
    # launch from an existing junction where the source track is shared.
    prior = {i for i, s in S.items() if "old" in s}
    for u, v in list(H.edges):
        if u in prior and v in prior:
            H.remove_edge(u, v)
    for i in list(prior):
        if S[i]["name"] != "Sokółka":
            continue
        target = next(s for s in base if s["name"] == "PL · 50")
        p = xy(target["build"])
        for v in list(H[i]):
            path, ways = path_from(H, i, v)
            at = min(range(len(path) - 1), key=lambda j: align(path[j], p))
            if align(path[at], p) > 35:
                raise ValueError(("Sokółka", S[v]["name"]))
            S["old-junction"] = dict(p=p, old=target, **target)
            H.remove_edge(i, v)
            connect(H, "old-junction", v, path[at:], ways[at:])
    for u in list(prior):
        if H.degree(u) == 0:
            H.remove_node(u)
            del S[u]


def forks(H, S):
    # Split paired approach paths on their shared track, starting with the
    # longest overlap. Preserve all named stops, including short dead ends.
    added = 0
    for iteration in range(12):
        changed = False
        for u in list(H.nodes):
            limit = 1 if u == "old-junction" else 4
            if H.degree(u) < 3 and H.degree(u) <= limit:
                continue
            pairs = []
            ns = list(H[u])
            for n, v in enumerate(ns):
                a, r = path_from(H, u, v)
                for w in ns[n + 1 :]:
                    b, s = path_from(H, u, w)
                    line = sh.LineString(b)
                    count = max(1, math.ceil(line.length / 20))
                    for j in range(1, len(a) - 1):
                        arm = align(a[j], a[0])
                        if arm < 125 or align(a[j], a[-1]) < 135:
                            continue
                        if line.distance(sh.Point(a[j])) > 7:
                            continue
                        k = min(range(len(b)), key=lambda k: align(a[j], b[k]))
                        if not 0 < k < len(b) - 1 or align(a[j], b[k]) > 9 or align(a[j], b[-1]) < 135:
                            continue
                        if not all((any(r[:j]), any(r[j:]), any(s[k:]))):
                            continue
                        pairs.append((arm - 2 * align(a[j], b[k]), v, w, j, k))
            if not pairs and H.degree(u) > limit:
                # A second lead from the same side is often an alternate in a
                # yard already linked via another path. Only drop a redundant edge.
                for v in sorted(ns, key=lambda v: H[u][v]["w"], reverse=True):
                    e = H[u][v].copy()
                    H.remove_edge(u, v)
                    if nx.has_path(H, u, v):
                        changed = True
                        break
                    H.add_edge(u, v, **e)
                else:
                    # Branch on an existing rail. Follow the same mapped way back
                    # to the fork if there are no matching vertices on both arms.
                    choices = []
                    for v in ns:
                        a, r = path_from(H, u, v)
                        for w in ns:
                            if w == v:
                                continue
                            b, s = path_from(H, u, w)
                            for j in range(1, len(a) - 1):
                                if align(a[j], a[-1]) < 110 or not any(r[:j]) or not any(r[j:]):
                                    continue
                                k = min(range(len(b) - 1), key=lambda k: align(a[j], b[k]))
                                choices.append(
                                    (abs(align(a[j], a[0]) - 168) + 3 * align(a[j], b[k]), v, w, j, k)
                                )
                    if not choices:
                        raise ValueError(("no junction", S[u]["name"], [S[i]["name"] for i in ns]))
                    _, v, w, j, k = min(choices, key=lambda r: r[0])
                    pairs = [(0, v, w, j, k)]
            if not pairs:
                continue
            _, v, w, j, k = max(pairs, key=lambda x: x[0])
            a, r = path_from(H, u, v)
            b, s = path_from(H, u, w)
            if align(a[j], b[k]) > 9 or not any(s[k:]):
                b = a[: j + 1][::-1] + b[1:]
                s = r[:j][::-1] + s
                k = 0
            H.remove_edge(u, v)
            H.remove_edge(u, w)
            added += 1
            ident = "fork-" + str(added)
            S[ident] = dict(
                p=a[j],
                country=S[u]["country"],
                ref="",
                name=S[u]["name"] + " · J" + str(added),
                kind="loop",
            )
            connect(H, u, ident, a[: j + 1], r[:j])
            connect(H, ident, v, a[j:], r[j:])
            connect(H, ident, w, b[k:], s[k:])
            changed = True
        if not changed:
            break
    assert max(dict(H.degree()).values()) <= 4
    print(added, "shared junctions")


def split(H, S):
    # Spatial hash avoids quadratic nearest-station scans on national extracts.
    buckets = collections.defaultdict(list)

    def cell(p):
        return math.floor(p[0] / 176), math.floor(p[1] / 176)

    def available(p):
        x, y = cell(p)
        return all(
            align(q, p) > 170
            for i in range(x - 1, x + 2)
            for j in range(y - 1, y + 2)
            for q in buckets[i, j]
        )

    for s in S.values():
        buckets[cell(s["p"])].append(s["p"])
    result = []
    for u, v in H.edges:
        path, ways = path_from(H, u, v)
        line = sh.LineString(path)
        if "crossing" not in H[u][v]:
            line = line.simplify(1.2)
        points = [0.0]

        def divide(lo, hi):
            if hi - lo > 450:
                part = substring(line, lo, hi)
                a, b, c, d = part.bounds
                chord = sh.LineString([part.coords[0], part.coords[-1]])
                if hi - lo > 1020 or (c - a) * (d - b) > 245000 or part.hausdorff_distance(chord) > 57:
                    options = []
                    for ratio in (0.5, 0.45, 0.55, 0.4, 0.6, 0.35, 0.65, 0.3, 0.7):
                        k = lo + ratio * (hi - lo)
                        if min(k - lo, hi - k) < 190:
                            continue
                        q = line.interpolate(k)
                        if available(q.coords[0]):
                            options.append((min(50, chord.distance(q)) - abs(0.5 - ratio) * 110, k))
                    if options:
                        at = max(options)[1]
                        mid = line.interpolate(at).coords[0]
                        buckets[cell(mid)].append(mid)
                        divide(lo, at)
                        divide(at, hi)
                        return
            points.append(hi)

        divide(0, line.length)
        start = u
        for a, b in zip(points, points[1:]):
            coords = list(substring(line, a, b).coords)
            last = v
            if b < line.length:
                tag = S[v]["country"] if S[u]["kind"] == "border" else S[u]["country"]
                last = "split-" + str(len(result))
                S[last] = dict(
                    name=tag + " · C" + str(len(result)), ref="", kind="loop", p=coords[-1], country=tag
                )
            result.append((start, last, coords, sorted(set(ways) - {""})))
            start = last
    return result
