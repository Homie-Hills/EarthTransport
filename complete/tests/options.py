"""Nearby runway surveys for the unplayed Baltic and European test profiles."""

import json
import math
import sys
from pathlib import Path

import shapely as sh

lab = Path(sys.argv[1])
root = Path(__file__).resolve().parents[2]


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


assert all((lab / flag).exists() for flag in ("large-batch", "unplayed-lab-copy"))
catalog = read(lab / "catalog.json")
assert catalog["revision"] == read(lab / "lookup.json")["revision"]
land = read(root / "precision/data/land.json")
if "PL" in catalog["countries"]:
    land.update(read(root / "europe/data/land.json"))
records = {s["Key"]: s for s in read(lab / "progress.json")["airports"]}
index = {s["id"]: s for s in read(lab / "index.json")}
options = {}
previous = read(lab / "fields.json") if (lab / "fields.json").exists() else {}
tried = {(o["current"], o["CenterX"], o["CenterZ"], o["AxisX"]) for o in previous.get("attempts", [])}


def geo(x, z):
    return (x - 1900670.57777778) / 11133.15555556, (1001984 - z) / 11132.622222222


for i, a in enumerate(catalog["airports"]):
    site = index[f"A{i}"]
    rec = records.get(site["key"])
    if "attempts" in previous:
        rec = next((a for a in previous["sites"] if a["i"] == i), rec)
    if not rec or rec["state"] not in ("Rejected", "Skipped"):
        continue
    assert a["country"] in land
    area = sh.geometry.shape(land[a["country"]])
    axis = a["axis"]
    cx, cz = site["x"], site["z"]
    x0 = round(1900670.57777778 + a["coord"][0] * 11133.15555556)
    z0 = round(1001984 - a["coord"][1] * 11132.622222222)
    points = []
    if rec["state"] == "Skipped":
        points.append(dict(x=cx, z=cz, axis=axis))
    for r in (0, 80, 145, 225, 325, 440, 550):
        for ang in range(0, 360, 45 if r else 360):
            x = x0 + round(r * math.cos(math.radians(ang)))
            z = z0 + round(r * math.sin(math.radians(ang)))
            if math.dist((cx, cz), (x, z)) < 55:
                continue
            w, h = a["length"] // 2 + 30, 80
            if not axis:
                w, h = h, w
            if area.covers(sh.box(*geo(x - w, z + h), *geo(x + w, z - h))):
                points.append(dict(x=x, z=z, axis=axis))
    # Reserve alternate orientations for a second pass or islands where the
    # projected runway has very few land candidates in its original direction.
    if len(points) < 8 or any(o[0] == i for o in tried):
        for r in (0, 80, 145, 225, 325, 440, 550):
            for ang in range(0, 360, 30 if r else 360):
                x = x0 + round(r * math.cos(math.radians(ang)))
                z = z0 + round(r * math.sin(math.radians(ang)))
                w, h = 80, a["length"] // 2 + 30
                if not axis:
                    w, h = h, w
                if area.covers(sh.box(*geo(x - w, z + h), *geo(x + w, z - h))):
                    points.append(dict(x=x, z=z, axis=not axis))
    options[i] = [o for o in points if (i, o["x"], o["z"], o["axis"]) not in tried]
(lab / "options.json").write_text(json.dumps(options), encoding="utf8")
print("Candidates per airfield", {k: len(v) for k, v in options.items()})
