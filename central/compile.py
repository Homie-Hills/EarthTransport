"""Compile the national PL pack and chosen cross-border extensions on the retained 0.8 IDs."""

import argparse
import contextlib
import csv
import io
import math
import os
import runpy
import sys
from pathlib import Path

import layout
import networkx as nx
import shapely as sh
import topology
from rail import ll, rail_graph, xy
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "europe/data"
CACHE = Path("D:/VintageModding/EarthTransport/central")
LV = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/BuildLV"
# The older compiler imports the cache path from argv.
with contextlib.redirect_stdout(io.StringIO()):
    argv = sys.argv
    sys.argv = [__file__, str(LV)]
    try:
        c = runpy.run_path(str(ROOT.parent / "baltic/compile.py"))
    finally:
        sys.argv = argv
b = c["b"]
read = b.read

CORRIDORS = {
    "SN": ("DE", "DE-SN", "Zgorzelec", "Dresden Hbf", (13.6, 50.9, 15.1, 51.45)),
    "BB": ("DE", "DE-BB", "Rzepin", "Frankfurt (Oder)", (14.4, 52.23, 14.9, 52.5)),
    "CZ": ("CZ", "CZ", "Chałupki", "Ostrava hlavní nádraží", (18.15, 49.8, 18.48, 50.02)),
    "SK": ("SK", "SK", "Zwardoń", "Žilina", (18.63, 49.15, 19.03, 49.56)),
}


def fields(data, shape_, tag, lines=None):
    # Reuse the same eligibility, surface and runway rules as the Baltic pack.
    subset = {
        "rows": [r for r in data["rows"] if r[1].get("aeroway")],
        "areas": [r for r in data["areas"] if r[1].get("aeroway")],
    }
    aer = []
    rwy = []
    for ref, t, corners in subset["rows"] + [
        (ref, t, [shape(g).centroid.coords[0]]) for ref, t, g in subset["areas"]
    ]:
        if any(t.get(x) == "yes" for x in ("abandoned", "closed", "disused", "demolished")):
            continue
        if (
            t.get("runway") == "displaced_threshold"
            or t.get("aerodrome") in ("water", "heliport")
            or t.get("aerodrome:type") in ("seaplane", "heliport")
        ):
            continue
        p = c["center"](corners)
        if not sh.intersects_xy(shape_, *ll(p)):
            continue
        if t.get("aeroway") in ("aerodrome", "airstrip"):
            aer.append((t.get("name"), p, ref))
        if t.get("aeroway") == "runway" and len(corners) > 1:
            line = sh.LineString(list(map(xy, corners)))
            if line.is_ring and line.minimum_rotated_rectangle.geom_type == "Polygon":
                pts = list(line.minimum_rotated_rectangle.exterior.coords)
                a, z = max(zip(pts, pts[1:]), key=lambda x: c["dist"](*x))
            else:
                a, z = line.coords[0], line.coords[-1]
            rwy.append((c["dist"](a, z), p, ref, abs(a[0] - z[0]) > abs(a[1] - z[1]), t.get("surface", "")))
    candidates = c["airfields"](tag, aer, rwy)
    # The Earth projection stretches longitudes. Apply the 12.5 km search
    # radius in the local ground frame for each foreign corridor.
    scale = math.cos(math.radians(shape_.centroid.y))
    if lines is not None:
        lines = sh.LineString([(x * scale, y) for x, y in lines.coords])
    return [
        a
        for a in candidates
        if "(disused)" not in (a["name"] or "").lower()
        and sh.intersects_xy(shape_, *a["coord"])
        and (lines is None or lines.distance(sh.Point(a["p"][0] * scale, a["p"][1])) <= 1250)
    ]


def place_fields(old, S, links, areas, air, number):
    known = {a["code"].casefold() for a in old["airports"]}
    cells = {tuple(a["cell"]) for a in old["airports"]}
    reserved = [c["fieldbox"](a, *xy(a["build"])) for a in old["airports"]]
    protected = [sh.LineString(list(map(xy, e["trace"]))) for e in old["links"] + links]
    protected += [sh.Point(xy(s["build"])) for s in old["stations"] + S]
    index = sh.STRtree(protected)
    saved = []
    for tag, sites in air.items():
        for a in sorted(sites, key=lambda a: (-a["length"], a["code"])):
            uid = tag + "/air/" + a["code"]
            if a["code"].casefold() in known:
                continue
            p = a.pop("p")
            occupied = sh.STRtree(reserved)
            for r in range(0, 1601, 10):
                for t in range(0, 360, 20 if r else 360):
                    X, Y = p[0] + r * math.cos(math.radians(t)), p[1] + r * math.sin(math.radians(t))
                    if not sh.intersects_xy(areas[tag], *ll((X, Y))):
                        continue
                    zone = c["fieldbox"](a, X, Y)
                    if len(index.query(zone, predicate="dwithin", distance=90)):
                        continue
                    if len(occupied.query(zone, predicate="intersects")):
                        continue
                    reserved.append(zone)
                    a.update(build=ll((X, Y)), shift=r)
                    break
                if "build" in a:
                    break
            if "build" not in a:
                raise ValueError(a)
            lon, lat = a["build"]
            x = int((1900670.5777778 + 11133.15555556 * lon) // 2560)
            z = int((1001984 - 11132.62222222 * lat) // 2560)
            while (x, z) in cells:
                x += 10000
            cells.add((x, z))
            known.add(a["code"].casefold())
            a.update(country=tag, cell=[x, z], uid=uid, sid=number(uid))
            saved.append(a)
    return saved


def run(args):
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    old = read(BASE / "network.json")
    stations = old["stations"]
    data = read(args.cache / ("PL.json" if not args.pilot else "../europe/PL.json"))
    border = shape(data["polygons"]["PL-20" if args.pilot else "PL"])
    sh.prepare(border)
    areas = {"PL": border}
    H, S, omissions, _ = rail_graph(data, border, "PL", stations)
    print(
        "Inherited contacts",
        [
            (v["name"], [S[j]["name"] for j in H[i] if "old" not in S[j]])
            for i, v in S.items()
            if "old" in v and any("old" not in S[j] for j in H[i])
        ],
        flush=True,
    )
    air = {"PL": fields(data, border, "PL")}
    for code in args.regions:
        tag, iso, begin, end, box = CORRIDORS[code]
        other = read(args.cache / (code + ".json"))
        area = shape(other["polygons"][iso])
        sh.prepare(area)
        areas[tag] = area if tag not in areas else areas[tag].union(area)
        sh.prepare(areas[tag])
        _, route = topology.extend(H, S, data, other, code, tag, area, begin, end, box)
        lines = sh.LineString(list(map(xy, route.coords)))
        air.setdefault(tag, []).extend(fields(other, area, tag, lines))
    del data
    topology.anchor(H, S, stations)
    hubs = sorted(set(t["hub"] for t in stations))
    islands = []
    for group in sorted(nx.connected_components(H), key=lambda g: -len(g)):
        if any("old" in S[i] for i in group):
            continue
        if len(group) == 1:
            i = next(iter(group))
            s = S.pop(i)
            H.remove_node(i)
            omissions.append([s["ref"], s["name"], "isolated track with no second station"])
        else:
            h = min(group, key=lambda k: (S[k]["kind"] != "station", -H.degree(k), S[k]["ref"]))
            islands.append(h)
    print(
        "Separate groups",
        len(islands),
        "largest",
        [(S[i]["name"], len(nx.node_connected_component(H, i))) for i in islands[:8]],
        flush=True,
    )
    topology.forks(H, S)
    segments = topology.split(H, S)
    ids = read(out / "ids.json") if (out / "ids.json").exists() else {}
    nextid = max([4000000, *ids.values()])

    def number(uid):
        nonlocal nextid
        if uid not in ids:
            nextid += 1
            ids[uid] = nextid
        return ids[uid]

    names = {s["name"] for s in stations}
    new = []
    for i, s in S.items():
        if "old" in s:
            continue
        name = s["name"]
        if name in names:
            s.setdefault("aliases", []).append(name)
            name += " (" + s["country"] + ")"
            if name in names:
                name += " " + s["ref"]
        names.add(name)
        key = s["ref"] or s["kind"] + "-" + "-".join(map(str, ll(s["p"])))
        uid = s["country"] + "/" + key
        s.update(name=name, uid=uid, sid=number(uid))
        new.append(s)
    hubs.extend(S[i]["uid"] for i in islands)
    links = layout.place(S, segments, stations)
    print("Planning airfields", flush=True)
    airports = place_fields(old, new, links, areas, air, number)
    packs = []
    for tag in sorted(set(old["countries"]) | set(areas)):
        packs.append(
            dict(
                country=tag,
                stations=[s for s in stations + new if s["country"] == tag],
                airports=[a for a in old["airports"] + airports if a["country"] == tag],
                links=[],
            )
        )
    edges = [dict(e, a=stations[e["a"]]["uid"], b=stations[e["b"]]["uid"]) for e in old["links"]]
    short = {
        frozenset((S[u]["uid"], S[v]["uid"])): e["crossing"]
        for u, v, e in H.edges(data=True)
        if "crossing" in e
    }
    plan, groups = b.assemble(packs, edges + links, hubs, old["prime"], direct_crossings=short)
    assert plan["stations"][: len(stations)] == stations
    assert plan["airports"][: len(old["airports"])] == old["airports"]
    assert [e for e in plan["links"] if max(e["a"], e["b"]) < len(stations)] == old["links"]
    land = read(ROOT.parent / "baltic/data/borders.json")
    land.update({tag: sh.geometry.mapping(v.simplify(0.002)) for tag, v in areas.items()})
    for f, obj in [("network", plan), ("land", land), ("ids", ids)]:
        (out / (f + ".json")).write_text(b.canonical(obj), encoding="utf8")
    with (out / "omissions.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["ref", "name", "reason"])
        writer.writerows(omissions)
    print(
        "Plan",
        plan["revision"],
        len(new),
        "new sites",
        len(links),
        "new links",
        len(airports),
        "new airfields",
        len(groups),
        "groups",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    parser.add_argument("--regions", nargs="*", default=list(CORRIDORS))
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    if args.pilot and args.out == ROOT / "data":
        parser.error("specify a separate --out for pilot")
    run(args)
