"""Measure planned train routes against mapped OSM line segments in EE and LT."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import shape

root = Path(__file__).resolve().parents[1]
src = Path(sys.argv[1]) / "baltic"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


doc = read(root / "data/network.json")
results = {}
for tag in ["EE", "LT"]:
    data = read(src / (tag + ".json"))
    assert data["meta"]["sha256"] == read(root / "data/sources.json")[tag]["sha256"]
    border = shape(data["boundary"])
    sh.prepare(border)

    def project(p):
        return (p[0] * 111320 * math.cos(math.radians(59 if tag == "EE" else 55)), p[1] * 111320)

    lines = [
        sh.LineString([project(p) for p in e["trace"]])
        for e in doc["links"]
        if any(doc["stations"][e[k]]["country"] == tag for k in ("a", "b"))
    ]
    index = sh.STRtree(lines)
    results[tag] = {}
    for usage in ["main", "branch"]:
        samples = []
        for ref, t, c in data["rows"]:
            if (
                t.get("railway") not in ("rail", "narrow_gauge")
                or t.get("service")
                or t.get("usage") != usage
            ):
                continue
            for p, q in zip(c, c[1:]):
                length = math.dist(project(p), project(q))
                count = max(1, math.ceil(length / 50))
                for j in range(count):
                    pt = [a + (b - a) * (j + 0.5) / count for a, b in zip(p, q)]
                    if sh.intersects_xy(border, *pt):
                        samples.append((*project(pt), length / count))
        x, y, w = np.asarray(samples).T
        pts = sh.points(x, y)
        nearest = index.nearest(pts)
        distances = sh.distance(pts, index.geometries.take(nearest))
        results[tag][usage] = {
            "mapped_track_km": round(w.sum() / 1000, 1),
            "percent_within_150m": round(100 * w[distances <= 150].sum() / w.sum(), 2),
        }
out = root / "results"
out.mkdir(exist_ok=True)
(out / "coverage.json").write_text(json.dumps(results, indent=2), encoding="utf8")
print(results)
