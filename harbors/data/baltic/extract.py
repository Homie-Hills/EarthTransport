"""Inspect port features from the pinned Geofabrik extracts."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {"EE": "estonia.pbf", "LT": "lithuania.pbf"}
KINDS = {
    ("seamark:type", "berth"): "berth", ("amenity", "ferry_terminal"): "ferry",
    ("seamark:type", "harbour"): "harbour", ("man_made", "pier"): "pier",
    ("leisure", "marina"): "marina", ("man_made", "breakwater"): "breakwater",
    ("man_made", "quay"): "quay", ("waterway", "dock"): "dock",
    ("industrial", "port"): "port", ("man_made", "crane"): "crane",
    ("seamark:type", "crane"): "crane", ("building", "warehouse"): "warehouse",
    ("man_made", "silo"): "silo",
}


def extract(directory, code):
    import osmium
    path = directory / NAMES[code]
    sources = json.loads((HERE.parents[2] / "baltic/data/sources.json").read_text())
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sources[code]["sha256"]:
            raise ValueError(f"Unexpected extract for {code}")
    rows = osmium.FileProcessor(path).with_locations().with_filter(osmium.filter.TagFilter(*KINDS))
    for obj in rows:
        if obj.is_relation():
            continue
        if obj.is_node():
            points = [(obj.location.lon, obj.location.lat)]
        else:
            points = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
            if len(points) > 1 and points[0] == points[-1]:
                points.pop()
        if not points:
            continue
        lon, lat = [round(sum(p) / len(p), 7) for p in zip(*points)]
        kind = next(v for k, v in KINDS.items() if obj.tags.get(k[0]) == k[1])
        record = dict(ref=obj.type_str()+str(obj.id), kind=kind, lon=lon, lat=lat)
        for key, name in (("name","name"),("seamark:harbour:category","category"),("crane:type","model")):
            if obj.tags.get(key):
                record[name] = obj.tags[key]
        if len(points) > 1:
            record["ends"] = [points[0],points[-1]]
        yield record
