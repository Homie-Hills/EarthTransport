"""Make a reusable Poland transport extract without indexing every Poland node in memory."""

import hashlib
import json
import sys
from pathlib import Path

import osmium as osm

root = Path(sys.argv[1])
source = root / "podlaskie.pbf"
target = root / "podlaskie-transport.osm.pbf"
tags = [
    ("ISO3166-1", "PL"),
    ("ISO3166-2", "PL-20"),
    ("building", "train_station"),
    *(("railway", v) for v in ("station", "halt", "yard", "stop", "rail", "narrow_gauge")),
    *(("aeroway", v) for v in ("aerodrome", "runway", "airstrip")),
]
fp = osm.FileProcessor(str(source))
meta = dict(date=fp.header.get("osmosis_replication_timestamp"))
with source.open("rb") as stream:
    meta["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
print(meta, flush=True)
with osm.BackReferenceWriter(str(target), ref_src=str(source), overwrite=True) as writer:
    for item in fp.with_filter(osm.filter.TagFilter(*tags)):
        if item.is_relation() and item.tags.get("type") not in ("multipolygon", "boundary"):
            continue
        writer.add(item)
print("Extracted references", target.stat().st_size, flush=True)

polygons = {}
areas = []
rows = []
for item in (
    osm.FileProcessor(str(target)).with_locations().with_areas().with_filter(osm.filter.TagFilter(*tags))
):
    if item.is_node():
        coords = [(item.location.lon, item.location.lat)]
    elif item.is_way():
        coords = [(n.lon, n.lat) for n in item.nodes]
    elif item.is_area() and not item.from_way():
        geom = json.loads(osm.geom.GeoJSONFactory().create_multipolygon(item))
        if item.tags.get("admin_level") in ("2", "4") and item.tags.get("boundary") == "administrative":
            polygons[item.tags.get("ISO3166-2") or item.tags.get("ISO3166-1")] = geom
        elif item.tags.get("aeroway") == "aerodrome" or item.tags.get("railway") == "station":
            areas.append(["r" + str(item.orig_id()), dict(item.tags), geom])
        continue
    else:
        continue
    if coords:
        rows.append([item.type_str() + str(item.id), dict(item.tags), coords])
print(len(rows), len(areas), list(polygons))
with (root / "PL.json").open("w", encoding="utf8") as out:
    json.dump(dict(rows=rows, areas=areas, polygons=polygons, meta=meta), out, ensure_ascii=False)
