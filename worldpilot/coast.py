"""Preflight a constrained runway against a measured Earth height and water grid.
The winning proposal still has to pass the normal in-game VP Airfields survey.
"""

import csv
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
LOCAL = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport"
X0 = 1900670.5777777778
Z0 = 1001984
BX = 4007936 / 360
BZ = 1001936 / 90


def runways(code):
    with (LOCAL / "BuildLV/runways.csv").open(encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            if row["airport_ident"] != code or row["closed"] == "1":
                continue
            ends = np.array(
                [
                    [float(row[e + "_" + dim + "_deg"]) for dim in ("longitude", "latitude")]
                    for e in ("le", "he")
                ]
            )
            lon, lat = ends.mean(axis=0)
            axis = abs(ends[0, 0] - ends[1, 0]) >= abs(ends[0, 1] - ends[1, 1])
            yield (
                row["le_ident"] + "/" + row["he_ident"],
                round(lon * BX + X0),
                round(Z0 - lat * BZ),
                axis,
                round(float(row["length_ft"]) * 0.03048),
                ends.tolist(),
            )


def fit(data, code):
    x, z, width, height = map(int, np.frombuffer(data, dtype="<i4", count=4))
    grid = np.frombuffer(data, dtype="<i2", offset=16).reshape(height, width)
    if (grid == 0).any():
        raise ValueError("Missing measurements")
    choices = []
    for axis in (True, False):
        options = [r for r in runways(code) if r[3] == axis]
        if not options:
            continue
        a = grid if axis else grid.T
        u0, v0 = (x, z) if axis else (z, x)
        # Native Medium, 28 wide with apron. Protect both 20-block overruns.
        depth, strip = 110, 22

        def count(q, depth=depth):
            acc = q.cumsum(axis=0, dtype="i4")
            return acc[depth:] - acc[:-depth]

        # Prefer dry, stable sites with some clearance below the native limits.
        dry = count(a < 0) <= depth // 20
        for y in range(max(3, int(a[a > 0].min())), int(a.max()) + 1):
            ok = dry & (count((a > 0) & (np.abs(a - y) > 10)) <= depth // 20)
            change = np.diff(np.pad(ok.astype("i1"), ((0, 0), (1, 1))), axis=1)
            for (i, lo), (_, hi) in zip(np.argwhere(change == 1), np.argwhere(change == -1)):
                if hi - lo < 140:
                    continue
                for ident, rx, rz, _, maxlen, thresholds in options:
                    target = rx if axis else rz
                    length = int(min(hi - lo - 40, maxlen))
                    start = int(np.clip(target - u0 - length // 2, lo + 20, hi - 20 - length))
                    mid = u0 + start + length // 2
                    window = a[i + 1 : i + depth + 1, start : start + length]
                    valid = window[window > 0]
                    if not len(valid) or int(np.partition(valid, len(valid) // 2)[len(valid) // 2]) != y:
                        continue
                    for side in (1, -1):
                        cross = v0 + int(i) + 1 + (strip if side == 1 else depth - 1 - strip)
                        cx, cz = (mid, cross) if axis else (cross, mid)
                        dist = float(np.hypot(cx - rx, cz - rz))
                        if dist > maxlen * 0.30:
                            continue
                        score = length - dist - float((window < 0).mean()) * length
                        choices.append(
                            (
                                score,
                                {
                                    "code": code,
                                    "runway": ident,
                                    "thresholds": thresholds,
                                    "axis": axis,
                                    "side": side,
                                    "length": length,
                                    "level": y,
                                    "offset": round(dist, 2),
                                    "x": cx,
                                    "z": cz,
                                    "build": [(cx - X0) / BX, (Z0 - cz) / BZ],
                                },
                            )
                        )
    if not choices:
        raise ValueError("No safe runway proposal")
    return max(choices, key=lambda k: k[0])[1]


if __name__ == "__main__":
    profile = LOCAL / "ScaleLab/VintageStoryLab" / sys.argv[1]
    code = "VHHH"
    source = (
        profile
        / json.loads((profile / "session.json").read_bytes())["world"]
        / "DemandTest"
        / (code + ".bin")
    )
    data = source.read_bytes()
    record = fit(data, code)
    record["gridSHA256"] = hashlib.sha256(data).hexdigest()
    print(record)
    (ROOT / "results" / (code + ".json")).write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
