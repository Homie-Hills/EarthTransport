"""Build Baltic packs from cached extracts. Coordinates are longitude, latitude."""

import collections
import csv
import math
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import shapely as sh
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import substring

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "regional"))
import bundle as b

out = root / "data"
out.mkdir(exist_ok=True)
src = Path(sys.argv[1])
old = b.read(b.DATA / "network.json")
manifest = b.read(b.DATA / "manifest.json")


def save(file, obj):
    (out / file).write_text(b.canonical(obj), encoding="utf8")


def xy(p):
    return ((p[0] - 24) * 11133.1555555556, (57 - p[1]) * 11132.6222222222)


def ll(p):
    return [round(24 + p[0] / 11133.1555555556, 7), round(57 - p[1] / 11132.6222222222, 7)]


def dist(a, b):
    return math.hypot(0.55 * (a[0] - b[0]), a[1] - b[1])


def proj(p):
    return (0.55 * p[0], p[1])


def center(c):
    return xy(LineString(c).centroid.coords[0] if len(c) > 1 else c[0])


d = math.dist
fixed = {
    s["ref"]: s
    for s in old["stations"]
    if s["name"] in ("Robeža 3", "Robeža 4", "Robeža 5", "Robeža 8", "Valga")
}


def graph(tag, data, border):
    G = nx.Graph()
    stops = []
    aer = []
    rwy = []
    excluded = []
    for i, t, c in data["rows"] + [(i, t, [shape(g).centroid.coords[0]]) for i, t, g in data["areas"]]:
        k = t.get("railway")
        if t.get("aeroway") and not k:
            inactive = any(t.get(key) == "yes" for key in ("abandoned", "closed", "disused", "demolished"))
            if (inactive or t.get("runway") == "displaced_threshold" or t.get("aerodrome") == "water"
                    or t.get("aerodrome:type") in ("seaplane","heliport")):
                continue
        if k in ("rail", "narrow_gauge") and "crane" not in (t.get("usage"), t.get("service")):
            pts = [xy(p) for p in c]
            for a, bp in zip(pts, pts[1:]):
                if a != bp:
                    G.add_edge(
                        a,
                        bp,
                        w=dist(a, bp) * (1.8 if t.get("service") else 1),
                        service=bool(t.get("service")),
                        ref=i,
                        usage=t.get("usage"),
                        gauge=k,
                    )
        elif (
            (k in ("station", "halt", "stop", "yard") or i == "w314873532")
            and t.get("name")
            and sh.intersects_xy(border, *ll(p := center(c)))
        ):
            if "end_date" in t or t.get("disused:railway") == (k or "station"):
                excluded.append([i, t["name"], "inactive"])
                continue
            title = {
                "w314873532": "Rokiškis",
                "w285420908": "Visaginas",
                "n7412245567": "Elektrinių traukinių depas-2",
                "n7412245568": "Elektrinių traukinių depas-2",
            }.get(i, t["name"])
            title = title.removesuffix(" raudteejaam").replace("Tauragės Geležinkelio stotis", "Tauragė")
            stops.append(({"stop": 2, "yard": 1}.get(k, 0), i, title, p, k or "station"))
        elif t.get("aeroway") in ("aerodrome", "airstrip") and sh.intersects_xy(
            border, *ll(p := center(c))
        ):
            aer.append((t.get("name"), p, i))
        elif t.get("aeroway") == "runway" and len(c) > 1 and sh.intersects_xy(border, *ll(p := center(c))):
            line = LineString(list(map(xy, c)))
            if line.is_ring:
                pts = list(line.minimum_rotated_rectangle.exterior.coords)
                a, z = max(zip(pts, pts[1:]), key=lambda ab: dist(*ab))
            else:
                a, z = line.coords[0], line.coords[-1]
            rwy.append((dist(a, z), p, i, abs(a[0] - z[0]) > abs(a[1] - z[1]), t.get("surface", "")))
    stations = {}
    ends = []
    for ref, s in fixed.items():
        if (s["country"] == "EE") != (tag == "EE"):
            continue
        u = xy(s["build"])
        assert u in G, s
        stations[u] = dict(s, p=xy(s["coord"]))
    outside = set(u for u in G if not sh.intersects_xy(border, *ll(u)) and u not in stations)
    for a, z, e in G.edges(data=True):
        if (a in outside) == (z in outside) or e["service"]:
            continue
        u = z if a in outside else a
        if min(dist(u, n) for n in stations) < 250 or any(dist(u, v) < 80 for v, _ in ends):
            continue
        ends.append((u, e["ref"]))
    G.remove_nodes_from(outside)
    nodes = list(G)
    tree = cKDTree([proj(p) for p in nodes])
    for _, i, title, p, k in sorted(stops):
        if i in fixed:
            continue
        a = min(
            (nodes[j] for j in tree.query(proj(p), k=50)[1]),
            key=lambda u: dist(p, u) + 12 * all(e["service"] for e in G[u].values()),
        )
        if dist(a, p) > 65:
            excluded.append([i, title, "no nearby mapped rail", round(dist(a, p))])
            continue
        s = next(
            (v for v in stations.values() if title == v["name"] and dist(p, v["p"]) < 200), stations.get(a)
        )
        if s:
            if title != s["name"]:
                s.setdefault("aliases", []).append(title)
            continue
        if dist(a, p) > 22:
            print("offset", title, round(dist(a, p)))
        stations[a] = dict(name=title, p=p, ref=i, kind=k)
    for u, i in ends:
        if min(dist(u, n) for n in stations) > 80:
            stations[u] = dict(name=f"{tag} · border {i[1:]}", p=u, ref=i, kind="border")
    for a in stations:
        for n in tree.query_ball_point(proj(a), r=9):
            v = nodes[n]
            if (
                v != a
                and not G.has_edge(a, v)
                and {e["gauge"] for e in G[a].values() if e["gauge"]} & {e["gauge"] for e in G[v].values()}
            ):
                G.add_edge(a, v, w=dist(a, v), ref="platform", gauge=None)
    for group in nx.connected_components(G):
        keys = group & stations.keys()
        if not keys:
            continue
        print(tag, len(group), len(keys), sorted(stations[n]["name"] for n in keys)[:14])
        if len(keys) == 1:
            s = stations.pop(next(iter(keys)))
            excluded.append([s["ref"], s["name"], "isolated track, no second stop"])
    print("excluded", excluded)
    lengths, paths = nx.multi_source_dijkstra(G, list(stations), weight="w")
    options = {}
    for a, z, attr in G.edges(data=True):
        if a not in paths:
            continue
        s, t = paths[a][0], paths[z][0]
        if s == t:
            continue
        w = lengths[a] + lengths[z] + attr["w"]
        key = tuple(sorted((s, t)))
        if w < options.get(key, (math.inf,))[0]:
            options[key] = (w, paths[a] + paths[z][::-1])
    H = nx.Graph()
    H.add_nodes_from(stations)
    for w, p in sorted(options.values()):
        a, z = p[0], p[-1]
        if nx.has_path(H, a, z) and nx.shortest_path_length(H, a, z, weight="w") < w * 1.45:
            continue
        H.add_edge(a, z, w=w, path=p)
    name = lambda u: stations[u]["name"]
    if tag == "EE":
        # These adjacent platforms serve different branches from Tartu.
        stops = {name(u): u for u in H}
        H.remove_edge(stops["Kirsi"], stops["Aardla"])
        real = nx.subgraph_view(G, filter_edge=lambda i, j: G[i][j]["ref"] != "platform")
        for title in ["Kirsi", "Aardla"]:
            a, z = stops["Tartu"], stops[title]
            H.add_edge(a, z, path=nx.shortest_path(real, a, z, weight="w"))
    for a in H:
        if H.degree(a) > 4:
            print(name(a), "->", [(name(v), int(v[0] - a[0]), int(v[1] - a[1])) for v in H[a]])
    return G, H, stations, aer, rwy, excluded


def airfields(tag, aer, rwy):
    # Fixed-wing sites, use closed records to identify inactive sites for exclusion
    air = []
    for a in csv.DictReader(open(src / "airports.csv", encoding="utf-8-sig")):
        if a["iso_country"] != tag or a["type"] in ("heliport", "balloonport", "seaplane_base"):
            continue
        p = xy((float(a["longitude_deg"]), float(a["latitude_deg"])))
        air.append(dict(name=a["name"], p=p, code=a["ident"], kind=a["type"], ref=[]))
    for n, p, i in aer:
        a = min(air, key=lambda s: dist(p, s["p"]))
        if dist(a["p"], p) < 165:
            a["ref"].append(i)
        else:
            air.append(dict(name=n, p=p, code=i, kind="airstrip", ref=[i]))
    for length, p, i, axis, surface in sorted(rwy, reverse=True):
        a = min(air, key=lambda s: dist(p, s["p"]))
        if dist(p, a["p"]) > 180:
            if length < 26:
                continue
            a = dict(name="Runway " + i, p=p, code=i, kind="runway", ref=[])
            air.append(a)
        if "axis" not in a:
            a.update(axis=axis, surface=surface, meters=round(length * 10))
        a["ref"].append(i)
    for r in csv.DictReader(open(src / "runways.csv", encoding="utf-8-sig")):
        a = next((a for a in air if a["code"] == r["airport_ident"]), None)
        if not a or not r["length_ft"]:
            continue
        length = round(int(r["length_ft"]) * 0.3048)
        if length <= a.get("meters", 0):
            continue
        if r["le_longitude_deg"] and r["he_longitude_deg"]:
            a["axis"] = abs(float(r["le_longitude_deg"]) - float(r["he_longitude_deg"])) > abs(
                float(r["le_latitude_deg"]) - float(r["he_latitude_deg"])
            )
        a.update(meters=length, surface=r["surface"])
    for a in air:
        a["axis"] = a.get("axis", False)
        a["length"] = max(250, min(400, round(a.get("meters", 0) / 10)))
        a["coord"] = ll(a["p"])
    print("air", len(air), collections.Counter(a["kind"] for a in air))
    return [a for a in air if a["kind"] != "closed"]


def split(tag, G, H, stations):
    nodes = list(stations)
    segments = []
    for _, _, e in sorted(H.edges(data=True), key=lambda e: (e[2]["path"][0], e[2]["path"][-1])):
        path = e["path"]
        src = LineString(path).simplify(1.5)
        breaks = [0]

        def divide(a, b):
            section = substring(src, a, b)
            x, y, X, Y = section.bounds
            chord = LineString([section.coords[0], section.coords[-1]])
            error = section.hausdorff_distance(chord)
            if b - a > 460 and (b - a > 1100 or (X - x) * (Y - y) > 280000 or error > 75):
                candidates = []
                for ratio in [0.5, 0.45, 0.55, 0.4, 0.6, 0.35, 0.65]:
                    at = a + (b - a) * ratio
                    u = src.interpolate(at).coords[0]
                    sep = min(d(u, v) for v in nodes)
                    if sep > 170 and min(at - a, b - at) > 190:
                        candidates.append((min(25, chord.distance(Point(u))) - abs(0.5 - ratio) * 70, at))
                if candidates:
                    cut = max(candidates)[1]
                    divide(a, cut)
                    divide(cut, b)
                    return
            breaks.append(b)

        divide(0, src.length)
        refs = sorted(set(G[a][b]["ref"] for a, b in zip(path, path[1:]) if G[a][b]["ref"] != "platform"))
        prev = e.get("anchor", path[0])
        for lo, hi in zip(breaks, breaks[1:]):
            curr = path[-1]
            if hi < src.length:
                curr = src.interpolate(hi).coords[0]
                stations[curr] = dict(p=curr, name=tag + " · " + str(len(nodes) + 1), kind="loop", ref="")
                nodes.append(curr)
            coords = list(substring(src, lo, hi).coords)
            segments.append((nodes.index(prev), nodes.index(curr), coords, refs))
            prev = curr
    return nodes, segments


def junctions(H, stations):
    # Fold shared approaches into one corridor before making intermediate sites.
    for city, straight, branch, offset in [
        ("Valga", "Antsla", "Sangaste", 199),
        ("Koidula", "Piusa", "Orava", 445),
        ("Kužiai", "Pavenčiai", "Kuršėnai", 456),
        ("Panevėžys", "Taruškos", "Karsakiškis", 394),
        ("Voveriškiai", "Šiauliai", "Gubernija", 245),
        ("Vilnius", "Paneriai", "Oro uostas", 200),
    ]:
        lookup = {s["name"]: u for u, s in stations.items()}
        if city not in lookup:
            continue
        u, v, w = [lookup[s] for s in (city, straight, branch)]

        def path(a):
            p = H[u][a]["path"]
            return p if p[0] == u else p[::-1]

        main, spur = path(v), path(w)
        i = min(range(1, len(main) - 1), key=lambda j: abs(d(u, main[j]) - offset))
        fork = main[i]
        j = min(range(1, len(spur) - 1), key=lambda j: d(fork, spur[j]))
        assert d(fork, spur[j]) < 100 and d(fork, u) > 140, (city, d(fork, spur[j]), d(fork, u))
        stations[fork] = dict(name=city + " · J", p=fork, kind="loop", ref="")
        H.remove_edge(u, v)
        H.remove_edge(u, w)
        H.add_edge(u, fork, path=main[: i + 1])
        H.add_edge(fork, v, path=main[i:])
        # Follow the branch back to its last common vertex, or the neighbouring parallel track.
        H.add_edge(fork, w, path=spur[j:], anchor=fork)


def assign(nodes, segments, stations, locked_axes=None):
    pos = np.array(nodes)
    lock = {i for i, u in enumerate(nodes) if stations[u]["ref"] in fixed}

    def move(i, j, delta):
        if i not in lock:
            pos[i] += delta * (1 if j in lock else 0.5)
        if j not in lock:
            pos[j] -= delta * (1 if i in lock else 0.5)

    for _ in range(24):
        for i, j in sorted(cKDTree(pos).query_pairs(172)):
            delta = pos[i] - pos[j]
            length = np.linalg.norm(delta)
            move(i, j, delta / length * (172 - length))
    ports = collections.defaultdict(list)
    incident = collections.defaultdict(list)
    cost = []
    upper = []
    constraints = []
    for q, (i, j, c, _) in enumerate(segments):
        delta = pos[j] - pos[i]
        incident[i].append(q)
        incident[j].append(q)
        for axis in (0, 1):
            sign = 1 if delta[axis] >= 0 else -1
            ports[i, axis, sign].append(q * 2 + axis)
            ports[j, axis, -sign].append(q * 2 + axis)
            v = abs(delta[axis])
            length = np.linalg.norm(delta)
            cost.append((1 - v / length) * 10 + max(0, 150 - v) * 0.75 + max(0, 85 - v) * 2)
            allowed = True
            for idx in (i, j):
                if idx in lock:
                    s = stations[nodes[idx]]
                    required = (locked_axes or {}).get(s["uid"], int(s["name"] in ["Robeža 3", "Robeža 4"]))
                    allowed = axis == required
            upper.append(int(allowed))
        constraints.append(({q * 2: 1, q * 2 + 1: 1}, 1, 1))
    for ids in ports.values():
        constraints.append(({i: 1 for i in ids}, 0, 1))
    for ids in incident.values():
        if len(ids) != 2:
            continue
        a, z = [i * 2 for i in ids]
        t = len(cost)
        cost.append(5)
        upper.append(1)
        for sign in [-1, 1]:
            constraints.append(({a: sign, z: -sign, t: -1}, -2, 0))
    rows, cols, vals = zip(*[(r, i, v) for r, (a, _, _) in enumerate(constraints) for i, v in a.items()])
    matrix = coo_matrix((vals, (rows, cols)), shape=(len(constraints), len(cost)))
    result = milp(
        cost,
        integrality=1,
        bounds=Bounds(0, upper),
        constraints=LinearConstraint(
            matrix, [a for _, a, _ in constraints], [z for _, _, z in constraints]
        ),
    )
    assert result.success, result.message
    axes = [int(result.x[2 * q + 1] > 0.5) for q in range(len(segments))]
    signs = [np.sign(pos[i, k] - pos[j, k]) or 1 for (i, j, _, _), k in zip(segments, axes)]

    # A compact crossing can still extend 152 blocks east of its nominal centre.
    # Reserve room for the measured exits, station survey drift and the route planner.
    def clearance(i, j, k):
        titles = {stations[nodes[v]]["name"] for v in (i, j)}
        if "Turmantas" in titles and "Robeža 3" in titles:
            return 218
        if not k and titles & {"Lilleküla", "Tartu"}:
            return 288
        if not k and any(len(incident[v]) >= 3 for v in (i, j)):
            return 204
        if k and titles & {"Lilleküla", "Tartu"}:
            return 185
        return 174

    limits = [clearance(i, j, k) for (i, j, _, _), k in zip(segments, axes)]
    for i, u in enumerate(nodes):
        title = stations[u]["name"]
        if title == "Turmantas":
            pos[i, 0] = stations[u]["p"][0]
        if title == "Tartu":
            pos[i, 0] -= 82
    for _ in range(50):
        for i, j in sorted(cKDTree(pos).query_pairs(162)):
            delta = pos[i] - pos[j]
            length = np.linalg.norm(delta)
            move(i, j, delta / length * (162 - length))
        for (i, j, _, _), k, sign, minimum in zip(segments, axes, signs, limits):
            margin = (pos[i, k] - pos[j, k]) * sign
            if margin < minimum:
                move(i, j, np.eye(2)[k] * sign * (minimum - margin))
    for i, u in enumerate(nodes):
        s = stations[u]
        s.update(coord=ll(s.pop("p")), build=ll(pos[i]))
        if len(incident[i]) >= 3:
            s["compact"] = True
    links = []
    for (i, j, c, refs), k in zip(segments, axes):
        if pos[i, k] > pos[j, k]:
            i, j, c = j, i, c[::-1]
        assert pos[j, k] - pos[i, k] > 131
        links.append(
            dict(
                a=stations[nodes[i]]["uid"],
                b=stations[nodes[j]]["uid"],
                ns=k,
                trace=list(map(ll, c)),
                ways=refs,
            )
        )
    print(
        "max shifts",
        sorted((round(d(s["build"], s["coord"]) * 11133), s["name"]) for s in stations.values())[-8:],
    )
    return links


def fieldbox(a, x, y):
    l = a["length"] / 2 + 58
    w, h = (l, 145) if a["axis"] else (145, l)
    return box(x - w, y - h, x + w, y + h)


def place(air, railzone, border, protected):
    for a in air:
        x, y = a.pop("p")
        if not a["name"]:
            a["name"] = "Airstrip " + a["code"]
        for r in range(0, 1300, 10):
            for theta in range(0, 360, 15 if r else 360):
                X, Y = x + r * math.cos(math.radians(theta)), y + r * math.sin(math.radians(theta))
                if not sh.intersects_xy(border, *ll((X, Y))):
                    continue
                zone = fieldbox(a, X, Y)
                if not railzone.intersects(zone) and not any(z.intersects(zone) for z in protected):
                    protected.append(zone)
                    a.update(build=ll((X, Y)), shift=r)
                    break
            if "build" in a:
                break
        assert "build" in a, a


def build():
    packs = [b.lvpack()]
    joins = []
    hubs = manifest["hubs"].copy()
    connector = b.read(b.DATA / "valga.json")
    joins.append(
        dict(a="LV/w766328486", b="EE/n7804437999", ns=0, trace=connector["trace"], ways=connector["ways"])
    )
    protected = [fieldbox(a, *xy(a["build"])) for a in old["airports"]]
    cells = {tuple(a["cell"]) for a in old["airports"]}
    names = {s["name"] for s in old["stations"] if s["country"] == "LV"}
    ids = b.read(out / "ids.json") if (out / "ids.json").exists() else {}
    # Numbered loops and crossing corrections are tied to these particular inputs.
    original = b.read(out / "sources.json") if (out / "sources.json").exists() else {}
    cells.update(tuple(v[1]) for k, v in ids.items() if "/air/" in k)
    meta = {}
    borders = {}
    for tag, base in [("EE", 1000000), ("LT", 2000000)]:
        data = b.read(src / "baltic" / (tag + ".json"))
        if tag in original and data["meta"]["sha256"] != original[tag]["sha256"]:
            raise ValueError(
                f"{tag} source changed. Review fork positions and reconcile permanent IDs first."
            )
        border = shape(data["boundary"])
        sh.prepare(border)
        borders[tag] = sh.geometry.mapping(border.simplify(0.003))
        G, H, stations, aer, rwy, excluded = graph(tag, data, border)
        meta[tag] = dict(**data["meta"], excluded=excluded)
        junctions(H, stations)
        nodes, segments = split(tag, G, H, stations)
        local = [s for s in stations.values() if s.get("country") != "LV"]

        def number(prefix):
            return 1 + max(
                [base]
                + [v[0] for k, v in ids.items() if k.startswith(tag + "/") and ("/air/" in k) == prefix]
            )

        ids["EE/n7804437999"] = [1000001]
        for s in local:
            if s["name"] in names:
                s["aliases"] = [s["name"]]
                s["name"] += " (" + tag + ")"
            names.add(s["name"])
            uid = tag + "/" + (s["ref"] or s["name"])
            if uid not in ids:
                ids[uid] = [number(False)]
            s.update(uid=uid, sid=ids[uid][0])
            if s["name"] == "Gavys":
                hubs.append(uid)
            for k in ["country", "hub"]:
                s.pop(k, None)
        links = assign(nodes, segments, stations)
        cross = [e for e in links if e["a"][:2] != e["b"][:2]]
        joins.extend(cross)
        air = airfields(tag, aer, rwy)
        trace = sh.MultiLineString([list(map(xy, e["trace"])) for e in old["links"] + links])
        zone = sh.union_all(
            [trace.buffer(72, quad_segs=2)]
            + [Point(xy(s["build"])).buffer(120, quad_segs=2) for s in local]
        )
        sh.prepare(zone)
        place(air, zone, border, protected)
        for a in air:
            uid = tag + "/air/" + a["code"]
            if uid not in ids:
                lon, lat = a["build"]
                x = int((1900670.5777778 + 11133.15555556 * lon) // 2560)
                z = int((1001984 - 11132.62222222 * lat) // 2560)
                while (x, z) in cells:
                    x += 10000
                cells.add((x, z))
                ids[uid] = [number(True), [x, z]]
            a.update(uid=uid, sid=ids[uid][0], cell=ids[uid][1])
        pack = dict(country=tag, stations=local, airports=air, links=[e for e in links if e not in cross])
        packs.append(pack)
        print(tag, len(local), len(links), len(air), "cross", len(cross))
    doc, groups = b.assemble(packs, joins, hubs, manifest["prime"])
    print(doc["revision"], groups, len(doc["links"]))
    for p in packs[1:]:
        save(p["country"] + ".json", p)
    save("ids.json", ids)
    save("sources.json", meta)
    save("borders.json", borders)
    save("manifest.json", dict(joins=joins, hubs=hubs, prime=manifest["prime"]))
    save("network.json", doc)


if __name__ == "__main__":
    build()
