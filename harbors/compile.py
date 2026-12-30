"""Compile Latvian harbor search anchors from the original railway OSM extract.

Run with Python 3.12, osmium 4.4.0 and shapely 2.2.0. No network calls.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import osmium as osm
import shapely as sh

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "data" / "ports.json"
# Port identity, central berth, second approach and search radius in metres.
# Source references anchor the two approaches. Never guess a position on
# a missing feature or use a port polygon's centroid in the shipping lane.
PORTS = (
    ("riga", "Rīga", "commercial", "n1295489842", "w262118879", 1800),
    ("liepaja", "Liepāja", "commercial", "n11901187354", "n11901187347", 1750),
    ("ventspils", "Ventspils", "commercial", "n4310530796", "n11891964090", 1900),
    ("skulte", "Skulte", "regional", "w143413790", "w143413782", 650),
    ("mersrags", "Mērsrags", "regional", "w1248075970", "w935754694", 650),
    ("salacgriva", "Salacgrīva", "regional", "n3956867160", "w27425787", 600),
    ("pavilosta", "Pāvilosta", "marina", "n1169782489", "w4222726", 450),
    ("roja", "Roja", "regional", "n1571210815", "w935568595", 520),
    ("jurmala", "Jūrmala", "marina", "w1431962378", "w935935999", 1100),
    ("engure", "Engure", "marina", "w233181589", "w935754689", 420),
    ("kuivizi", "Kuiviži", "marina", "n1836363317", "w1038013586", 420),
)


def xy(p):
    # Constant local metric around 57 N, for ranking on the Latvian coast only.
    lon, lat = p
    return (lon - 23) * 60600, (lat - 57) * 111320


def category(tags):
    if tags.get("seamark:type") == "berth":
        return 4
    if tags.get("amenity") == "ferry_terminal":
        return 3
    if tags.get("man_made") == "pier":
        return 2
    if tags.get("seamark:type") == "harbour" or tags.get("leisure") == "marina":
        return 1
    return 0


def extract(path):
    # Keep no OSM tags in the runtime data, only the object ID and coordinates.
    features, coast, rivers = {}, [], []
    factory = osm.geom.WKBFactory()
    rows = osm.FileProcessor(path).with_areas().with_filter(osm.filter.TagFilter(
        ("seamark:type", "berth"), ("seamark:type", "harbour"),
        ("man_made", "pier"), ("man_made", "breakwater"),
        ("amenity", "ferry_terminal"), ("leisure", "marina"),
        ("natural", "coastline"), ("water", "river"), ("waterway", "riverbank"),
    ))
    for row in rows:
        t = row.tags
        if row.is_area():
            if t.get("water") == "river" or t.get("waterway") == "riverbank":
                river = sh.from_wkb(factory.create_multipolygon(row))
                for part in river.geoms:
                    if part.area > 0.00001:
                        rivers.append(sh.transform(part, lambda x, y: xy((x, y)), interleaved=False))
            continue
        if row.is_relation():
            continue
        if row.is_way() and t.get("natural") == "coastline":
            coast.append(sh.LineString([xy((n.lon, n.lat)) for n in row.nodes]))
        rank = category(t)
        if not rank and t.get("natural") != "coastline" and t.get("man_made") != "breakwater":
            continue
        location = row.location if row.is_node() else row.nodes[0].location
        # Breakwater geometry may be drawn from either end. Prefer the
        # point closest to the actual port when considering spillover sites.
        mole = t.get("man_made") == "breakwater"
        if mole and row.is_way() and not row.is_closed():
            other = row.nodes[-1].location
            mole = (other.lon, other.lat)
        else:
            mole = None
        ref = row.type_str() + str(row.id)
        features[ref] = ((location.lon, location.lat), rank, mole)

    # Narrow canals and ornamental ponds are poor substitutes for a port.
    # This only estimates width. The in-game survey must still find depth,
    # maneuvering room, a usable bank and unobstructed ship clearance.
    broad = [p.buffer(-65) for p in rivers if p.is_valid]
    return features, sh.STRtree(coast + [p for p in broad if not p.is_empty])


def compile_ports(features, water):
    ports = []
    for pid, name, kind, first, outer, radius in PORTS:
        chosen = [first, outer]
        center, entrance = (xy(features[r][0]) for r in chosen)
        nearby, coords = {}, {r: features[r][0] for r in chosen}
        for ref, (point, rank, mole) in features.items():
            if not rank and not mole:
                continue
            if mole:
                point = min((point, mole), key=lambda p: math.dist(xy(p), center))
            pos = xy(point)
            if min(math.dist(pos, center), math.dist(pos, entrance)) > radius:
                continue
            if not water.query(sh.Point(pos), predicate="dwithin", distance=170).size:
                continue
            coords[ref] = point
            nearby[ref] = (pos, rank)

        # Select geographically distinct alternatives, keeping real berths
        # ahead of proxy markers at breakwater roots when both are available.
        while len(chosen) < 6:
            scores = []
            for ref, (pos, rank) in nearby.items():
                spread = min(math.dist(pos, xy(coords[r])) for r in chosen)
                if spread >= max(100, radius * 0.20):
                    scores.append((rank > 0, min(spread, 1500) * (1 + 0.2 * rank), ref))
            if not scores:
                break
            chosen.append(max(scores)[2])

        candidates = [
            dict(lon=coords[r][0], lat=coords[r][1], ref=r)
            for r in chosen
        ]
        ports.append(dict(id=pid, name=name, kind=kind, candidates=candidates))
    return dict(ports=ports)


def validate(data):
    refs, seen = set(), []
    if len({p["id"] for p in data["ports"]}) != len(PORTS):
        raise ValueError("Missing or duplicate port ID")
    for p in data["ports"]:
        if not 3 <= len(p["candidates"]) <= 6:
            raise ValueError(f"Insufficient berth options for {p['name']}")
        for c in p["candidates"]:
            pos = xy((c["lon"], c["lat"]))
            if not (20.9 < c["lon"] < 24.5 and 56.4 < c["lat"] < 57.9):
                raise ValueError(f"Off the Latvian coast: {c['ref']}")
            if c["ref"] in refs or any(math.dist(pos, s) < 100 for s in seen):
                raise ValueError(f"Duplicate or crowded candidates near {c['ref']}")
            refs.add(c["ref"])
            seen.append(pos)
    print(f"{len(data['ports'])} ports, {len(refs)} distinct candidates")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("latvia_pbf", type=Path)
    parser.add_argument("--check", action="store_true", help="Verify without overwriting")
    args = parser.parse_args()
    manifest = HERE.parent / "latvia" / "inputs.sha256"
    expected = next(line.split()[0] for line in manifest.read_text().splitlines()
                    if line.split()[-1] == "latvia.pbf")
    with args.latvia_pbf.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != expected:
            parser.error("Expected the latvia.pbf snapshot from latvia/inputs.sha256")
    data = compile_ports(*extract(args.latvia_pbf))
    validate(data)
    rendered = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != rendered:
            parser.error(f"{OUTPUT} differs from compiled data")
    else:
        OUTPUT.write_text(rendered, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
