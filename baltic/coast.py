"""Use coastlines rather than the territorial sea for the atlas."""

import json
import sys
from pathlib import Path

import osmium as o
import shapely as sh
from shapely.geometry import LineString, Point, mapping, shape
from shapely.ops import polygonize

root = Path(__file__).resolve().parent
src = Path(sys.argv[1])
out = {}
for tag, country, capital in [
    ("LT", "lithuania", (25.3, 54.7)),
    ("EE", "estonia", (24.74, 59.44)),
    ("LV", "latvia", (24.1, 56.95)),
]:
    boundary = shape(
        json.loads((src / "72594.json").read_text())
        if tag == "LV"
        else json.loads((src / "baltic" / (tag + ".json")).read_text())["boundary"]
    )
    pbf = src / "latvia.pbf" if tag == "LV" else src / "baltic" / (country + ".pbf")
    lines = [boundary.boundary]
    for w in (
        o.FileProcessor(str(pbf)).with_locations().with_filter(o.filter.TagFilter(("natural", "coastline")))
    ):
        if w.is_way() and len(w.nodes) > 1:
            lines.append(LineString([(pt.lon, pt.lat) for pt in w.nodes]))
    polygons = [
        p
        for p in polygonize(sh.union_all(lines))
        if p.area > 0.00008 and boundary.covers(p.representative_point())
    ]
    land = max((p for p in polygons if p.contains(Point(capital))), key=lambda p: p.area)
    sea = max((p for p in polygons if p != land), key=lambda p: p.area)
    result = sh.union_all([p for p in polygons if p != sea]).simplify(0.0025)
    print(tag, len(polygons), round(land.area, 3), round(sea.area, 3), round(result.area, 3), result.bounds)
    out[tag] = mapping(result)
(root / "data/land.json").write_text(json.dumps(out, separators=(",", ":")))
