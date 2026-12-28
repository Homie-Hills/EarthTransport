"""Pin the successful native airfield surveys to their original IDs and source points."""

import hashlib
import math
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "regional"))
import bundle as b

doc = b.read(root.parent / "precision/data/network.json")
assert doc.pop("revision") == "253aaa3c6d44e48deacd4e88a1f31a0a66fd2c465be8dd554f34d6d1d7cf1217"
survey = b.read(root / "results/Fields.json")
assert survey["final"] and survey["placed"] == len(doc["airports"])
changed = []
for site in survey["sites"]:
    t = doc["airports"][site["i"]]
    assert t["cell"] == list(map(int, site["Key"].split(",")))
    if not any(r["current"] == site["i"] and r["state"] == "Placed" for r in survey["attempts"]):
        continue
    x, z = site["CenterX"], site["CenterZ"]
    lon, lat = t["build"]
    dx = x - round(1900670.57777778 + lon * 11133.15555556)
    dz = z - round(1001984 - lat * 11132.622222222)
    if (dx, dz, site["AxisX"]) == (0, 0, t["axis"]):
        continue
    assert (site["x"], site["z"]) == (x, z)
    build = [round((x - 1900670.57777778) / 11133.15555556, 7), round((1001984 - z) / 11132.622222222, 7)]
    changed.append(dict(uid=t["uid"], dx=dx, dz=dz, old=t["build"], new=build))
    t.update(build=build, axis=site["AxisX"], shift=round(math.dist(t["coord"], build) * 11133))
doc["revision"] = hashlib.sha256(b.canonical(doc).encode()).hexdigest()
(root / "data/network.json").write_text(b.canonical(doc), encoding="utf8")
(root / "data/surveys.json").write_text(b.canonical(changed), encoding="utf8")
print("Updated", len(changed), doc["revision"])
