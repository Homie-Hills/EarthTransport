"""Validate and export a staged Baltic preview. Unexplored sites remain explicit."""

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import shapely as sh
import portals

root = Path(__file__).resolve().parents[1]
out = root / "results"
out.mkdir(exist_ok=True)


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def lab(name):
    path = Path(os.environ["LOCALAPPDATA"]) / "VintageStoryLab" / name
    return path / read(path / "session.json")["world"] / "FullCheck"


def package(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist() if not n.endswith("/")}


base = lab("BalticPrecision")


def result(name):
    return read(base / (name + ".json"))


def table(name):
    return list(csv.DictReader((base / "audit" / (name + ".csv")).open(encoding="utf-8-sig")))


D = result("catalog")
S, A, L = D["stations"], D["airports"], D["links"]
assert D == read(root / "data/network.json")
p = result("progress")
assert p["final"] and result("lookup") == dict(checkedQueries=1800, revision=D["revision"])
old = read(lab("RegionalProof") / "progress.json")
records = {r["Key"]: r for r in p["railSites"] + p["airports"]}
index = {r["id"]: r for r in result("index")}
oldlines = set()
for r in old["railSites"]:
    if r["state"] != "Placed":
        continue
    if r["Nodes"]:
        oldlines.add(r["Key"])
    assert all(r[k] == records[r["Key"]][k] for k in ("X", "Y", "Z", "Nodes", "Name", "state")), r["Key"]
for r in old["airports"]:
    assert all(r[k] == records[r["Key"]][k] for k in ("X", "Y", "Z", "Length", "state")), r["Key"]
scope = out / "pilot.txt"
subprocess.run([sys.executable, str(root / "tests/scope.py"), str(out), "Report"], check=True)
jobs = scope.read_text(encoding="ascii").splitlines()
for k in list(jobs):
    if k.startswith("L"):
        e = L[int(k[1:])]
        jobs.extend(["S" + str(e["a"]), "S" + str(e["b"])])
jobs = set(jobs)
missing = [j for j in sorted(jobs) if records.get(index[j]["key"], {}).get("state") != "Placed"]
rows = table("sections")
routes = result("routes")


def checked(i):
    r = rows[i]
    return (
        r["status"] == "Placed"
        and r["unmatched_edges"] == "0"
        and r["gaps"] == "0"
        and all(routes[k]["ok"] for k in (2 * i, 2 * i + 1))
    )


failed = [r["id"] for i, r in enumerate(rows) if r["status"] == "Placed" and not checked(i)]
target = [r for r in rows if r["id"] in jobs]
samples = []
trace = result("traces")
paths = result("audit/actual")
for r in target:
    if r["id"] not in paths:
        continue
    line = sh.LineString(paths[r["id"]])
    pts = sh.line_interpolate_point(line, np.linspace(0, line.length, 1 + int(np.ceil(line.length / 4))))
    samples.extend(sh.distance(pts, sh.LineString(trace[r["key"]])))
offsets = {
    "samples": len(samples),
    "median": float(np.median(samples)),
    "mean": float(np.mean(samples)),
    "p95": float(np.percentile(samples, 95)),
    "max": float(max(samples)),
}
summary = result("audit/summary")
smoke = lab("PrecisionFreshC")
fresh = read(smoke / "progress.json")
assert read(smoke / "catalog.json") == D and fresh["final"] and fresh["total"] == fresh["placed"] == 29
motion = read(lab("PrecisionMotionC") / "motion.json")
fresh_names = {n["Name"] for n in read(smoke/"graph.json")}
assert {"LT · Pakruojis F", "EE · Vaivara F"} <= fresh_names
assert (
    motion["final"]
    and not motion["error"]
    and len(motion["trips"]) == 2
    and all(t["seen"] == t["segments"] for t in motion["trips"])
)
file = "earthtransport_0.6.0.zip"
package_data = package(root / "dist" / file)
assert set(package_data) == {
    "EarthTransport.dll",
    "assets/game/lang/worldconfig-en.json",
    "worldconfig.json",
    "modinfo.json",
}
assert package_data == package(base.parent / "Mods" / file) == package(smoke.parent / "Mods" / file)
runways = result("runways")
badstrips = [k for k, m in runways["materials"].items() if set(m) & {"game:air", "missing"}]
review = dict(
    revision=D["revision"],
    dll=hashlib.sha256(package_data["EarthTransport.dll"]).hexdigest(),
    smoke=fresh["placed"],
    freshExits=portals.check(smoke),
    pilotExits=portals.check(base),
    pilotJobs=len(jobs),
    unplaced=missing,
    originalSections=len(oldlines),
    pilotSections=len(target),
    checkedPilot=sum(checked(int(r["id"][1:])) for r in target),
    offsets={k: round(v, 1) for k, v in offsets.items()},
    checkedTotal=sum(map(checked, range(len(L)))),
    failedSections=failed,
    saved=summary["saved_blocks"],
    sampledAirports=len(runways["materials"]),
    badRunways=badstrips,
    runwaySamples=runways["samples"],
)
print(json.dumps(review))
assert not missing and not failed and not badstrips
assert review["saved"]["matching_coordinates"] and review["saved"]["missing_in_use"] == 0
assert len(runways["materials"]) == summary["airports"]["Placed"]
assert review["checkedTotal"] >= len(oldlines) + len(target)
live = {q["text"]: q["answer"] for q in result("live")}
for end in ["Tartu", "Mažeikiai", "Turmantas", "Joniškis", "Rokiškis"]:
    for src, dst in [("Rīga Centrālā", end), (end, "Rīga Centrālā")]:
        assert " → " in live[src + " > " + dst], (src, dst)
for pair in ("Valga > Antsla", "Valga > Tartu", "Tallinn > Tondi", "Vilnius > Oro uostas"):
    assert " → " in live[pair], pair
for k in ["lookup", "runways", "live", "blocks", "audit/summary", "audit/connectivity"]:
    shutil.copyfile(base / (k + ".json"), out / (Path(k).name + ".json"))
for p in (base / "audit").glob("*.csv"):
    shutil.copyfile(p, out / p.name)
shutil.copyfile(lab("PrecisionMotionC") / "motion.json", out / "motion.json")
(out / "review.json").write_text(json.dumps(review, indent=2), encoding="utf8")
