"""Make an offline comparison from actual VS-Lab station-to-station samples."""

import base64
import json
import sys
from pathlib import Path

import numpy as np
from regression import lines_by_name
from report import profile_dir, read

root = Path(__file__).resolve().parent
profile = sys.argv[1]
baseline = lines_by_name("WestWorldA")
final = lines_by_name(profile)
folder = profile_dir("WestTerrainLocalSurveyA")
source = folder / read(folder / "session.json")["world"] / "DemandTest/VHHH.bin"
x, z, width, height = map(int, np.fromfile(source, dtype="<i4", count=4))
grid = np.fromfile(source, dtype="<i2", offset=16)
site = read(root / "results/VHHH.json")
surface = base64.b64encode(np.maximum(0, grid).astype("u1")).decode("ascii")


def line(name):
    return {"old": baseline[name]["nodes"], "new": final[name]["nodes"], "guide": final[name]["trace"]}


data = {
    "tas": line("Hall's Creek"),
    "hk": line("元朗 Yuen Long"),
    "site": site,
    "w": width,
    "h": height,
    "x": x,
    "z": z,
    "grid": surface,
}
html = (
    (root / "map.in.html")
    .read_text(encoding="utf8")
    .replace("__DATA__", json.dumps(data, separators=(",", ":")))
)
(root / "Terrain.html").write_text(html, encoding="utf8")
