"""Generate small procedural port profiles from the pinned Latvia OSM extract."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAGS = {
    ("seamark:type", "berth"): "berth",
    ("industrial", "port"): "port",
    ("amenity", "ferry_terminal"): "ferry",
    ("man_made", "crane"): "crane",
    ("seamark:type", "crane"): "crane",
    ("building", "warehouse"): "warehouse",
    ("man_made", "silo"): "silo",
}
CARGO = {"tanker": "liquid", "timber": "timber", "container": "containers", "bulk": "bulk"}


def distance(a, b):
    return math.hypot((a["lon"] - b["lon"]) * 60600, (a["lat"] - b["lat"]) * 111320)


def extract(path, ports):
    import osmium

    rows = osmium.FileProcessor(path).with_locations().with_filter(osmium.filter.TagFilter(*TAGS))
    evidence = {port["id"]: [] for port in ports}
    for obj in rows:
        if obj.is_relation():
            continue
        if obj.is_node():
            lon, lat = obj.location.lon, obj.location.lat
        else:
            points = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
            if len(points) > 1 and points[0] == points[-1]:
                points.pop()
            if not points:
                continue
            lon, lat = [round(sum(coords) / len(coords), 7) for coords in zip(*points)]
        feature = dict(ref=obj.type_str() + str(obj.id), lon=lon, lat=lat)
        for port in ports:
            if min(distance(feature, c) for c in port["candidates"]) > 1250:
                continue
            kind = next(name for (k, v), name in TAGS.items() if obj.tags.get(k) == v)
            if kind == "berth" and (category := obj.tags.get("seamark:harbour:category")):
                feature["category"] = category
            if kind == "crane" and (model := obj.tags.get("crane:type")):
                feature["model"] = model
            evidence[port["id"]].append(dict(feature, kind=kind))
    return evidence


def preference(candidate, frontage, stores):
    # Each horizontal coordinate votes independently. A planner constrained
    # to an axis can ignore the offshore component after projecting to blocks.
    x = z = 0.0
    for f in frontage:
        dist = distance(f, candidate)
        if 25 <= dist <= 2000:
            weight = 1 / (dist * (250 + dist))
            x += (f["lon"] - candidate["lon"]) * 60600 * weight
            z -= (f["lat"] - candidate["lat"]) * 111320 * weight

    def direction(component):
        if abs(component) < max(1e-8, 0.1 * math.hypot(x, z)):
            return 0
        return 1 if component > 0 else -1
    # Weight falls to zero at one kilometre. Ferry facilities are useful
    # for orientation, but do not establish a commercial cargo terminal.
    points = {"crane": 10, "berth": 6, "port": 5, "warehouse": 1, "silo": 1, "ferry": 0}
    score = sum(points[f["kind"]] * max(0, 1000 - round(distance(f, candidate)))
                for f in frontage + stores)
    return dict(ref=candidate["ref"], dx=direction(x), dz=direction(z), score=score)


def profile(port, features):
    # Generic industrial features outside the vicinity of working waterfront
    # evidence can be unrelated city businesses. Limit this source of noise.
    base = [f for f in features if f["kind"] in ("port", "berth", "ferry")]

    def near(f, refs, radius):
        return any(distance(f, r) <= radius for r in refs)

    cranes = [f for f in features if f["kind"] == "crane" and
              (f.get("model") == "portal_crane" or near(f, base, 400))]
    frontage = base + cranes
    stores = [f for f in features if f["kind"] in ("warehouse", "silo") and near(f, frontage, 400)]
    berths = [b for b in base if b["kind"] == "berth"]
    warehouses = [s for s in stores if s["kind"] == "warehouse"]
    categories = Counter(b["category"] for b in berths if b.get("category") in CARGO)
    cargo = "mixed"
    if categories:
        label, count = categories.most_common(1)[0]
        if count >= 2 and count * 2 > categories.total():
            cargo = CARGO[label]
    bearings = [preference(c, frontage, stores) for c in port["candidates"]]

    def peak(rows):
        return max(sum(distance(c, r) <= 500 for r in rows) for c in port["candidates"])

    density = dict(berths=peak(berths), warehouses=peak(warehouses), cranes=peak(cranes))
    targets = dict(id=port["id"], berths=2 + (density["berths"] >= 8),
                   warehouses=1 + (density["warehouses"] >= 2 and len(warehouses) >= 8),
                   cranes=1 + (density["cranes"] >= 2),
                   stacks=min(5, 2 + int(math.log2(1 + len(stores)))),
                   cargo=cargo, mappedBerths=len(berths), mappedWarehouses=len(warehouses),
                   mappedCranes=len(cranes), dx=bearings[0]["dx"], dz=bearings[0]["dz"],
                   candidates=bearings)
    report = dict(id=port["id"], peak500m=density, cargoCategories=dict(categories),
                  features=sorted(frontage + stores, key=lambda f: (f["kind"], f["ref"])))
    return targets, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("latvia_pbf", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = HERE.parents[2] / "latvia" / "inputs.sha256"
    expected = next(line.split()[0] for line in manifest.read_text().splitlines()
                    if line.split()[-1] == "latvia.pbf")
    with args.latvia_pbf.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != expected:
            parser.error("Expected the latvia.pbf snapshot from latvia/inputs.sha256")
    ports = [p for p in json.loads((HERE.parent / "ports.json").read_text(encoding="utf-8"))["ports"]
             if p["kind"] == "commercial"]
    if not ports or len({p["id"] for p in ports}) != len(ports) or any(not p["candidates"] for p in ports):
        parser.error("Missing search candidates or duplicate commercial port IDs")
    features = extract(args.latvia_pbf, ports)
    profiles, evidence = [], []
    for p in ports:
        info, report = profile(p, features[p["id"]])
        profiles.append(info)
        evidence.append(report)
        print(p["id"], {k: info[k] for k in ("berths", "warehouses", "cranes", "stacks", "cargo")})
    for name, records in (("industry.json", profiles), ("evidence.json", evidence)):
        path = HERE / name
        rendered = json.dumps(dict(ports=records), ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if path.read_text(encoding="utf-8") != rendered:
                parser.error(f"{path} differs from compiled data")
        else:
            path.write_text(rendered, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
