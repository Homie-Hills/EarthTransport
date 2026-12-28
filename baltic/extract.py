"""Collect source features and national boundaries from Geofabrik extracts."""

import hashlib
import json
import sys
from pathlib import Path

import osmium as o

root = Path(sys.argv[1]) / "baltic"
for tag, country in [("EE", "estonia"), ("LT", "lithuania")]:
    src = root / (country + ".pbf")
    fp = o.FileProcessor(str(src)).with_locations().with_areas()
    fp.with_filter(
        o.filter.TagFilter(
            ("ISO3166-1", tag),
            ("building", "train_station"),
            *[("railway", k) for k in ["rail", "narrow_gauge", "station", "halt", "stop", "yard"]],
            *[("aeroway", k) for k in ["airstrip", "runway", "aerodrome"]],
        )
    )
    rows = []
    areas = []
    boundary = None
    for t in fp:
        if t.is_node():
            coords = [(t.location.lon, t.location.lat)]
        elif t.is_way():
            coords = [(n.lon, n.lat) for n in t.nodes if n.location.valid()]
        elif t.is_area() and not t.from_way():
            if t.tags.get("ISO3166-1") == tag and t.tags.get("admin_level") == "2":
                boundary = json.loads(o.geom.GeoJSONFactory().create_multipolygon(t))
            elif t.tags.get("aeroway") == "aerodrome" or t.tags.get("railway") == "station":
                areas.append(
                    [
                        "r" + str(t.orig_id()),
                        dict(t.tags),
                        json.loads(o.geom.GeoJSONFactory().create_multipolygon(t)),
                    ]
                )
            continue
        else:
            continue
        if coords:
            rows.append([t.type_str() + str(t.id), dict(t.tags), coords])
    meta = dict(
        date=fp.header.get("osmosis_replication_timestamp"),
        sha256=hashlib.file_digest(src.open("rb"), "sha256").hexdigest(),
    )
    print(tag, len(rows), len(areas), bool(boundary), meta, flush=True)
    (root / (tag + ".json")).write_text(
        json.dumps(dict(meta=meta, rows=rows, areas=areas, boundary=boundary))
    )
