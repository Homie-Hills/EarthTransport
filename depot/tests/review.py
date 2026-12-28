"""Compare the original named stops, line geometry, usable tracks and native routes."""

import os
import sys
from pathlib import Path
import hashlib
import json
import zipfile
import shutil
import csv
from shapely.geometry import LineString, MultiPoint

root = Path(__file__).resolve().parents[1]
out = root / "results"
sys.path.insert(0, str(root.parent / "precision/tests"))
from turning import test as local_yards


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def lab(name):
    base = Path(os.environ["LOCALAPPDATA"]) / "VintageStoryLab" / name
    return base / read(base / "session.json")["world"] / "FullCheck"


before, now = lab("BalticPrecision"), lab("BalticDepotB")


def package(p):
    with zipfile.ZipFile(p) as z:
        return {n: z.read(n) for n in z.namelist() if not n.endswith("/")}


filename = "earthtransport_0.7.0.zip"
release = package(root / "dist" / filename)
assert set(release) == {
    "EarthTransport.dll",
    "worldconfig.json",
    "modinfo.json",
    "assets/game/lang/worldconfig-en.json",
}
assert release == package(now.parent / "Mods" / filename)
assert (
    read(before / "catalog.json")
    == read(now / "catalog.json")
    == read(root.parent / "precision/data/network.json")
)
assert read(before / "traces.json") == read(now / "traces.json")
assert read(before / "lookup.json") == read(now / "lookup.json")
a, b = [read(base / "progress.json") for base in (before, now)]
assert b["final"]


def placed(p):
    return {r["Key"]: r for r in p["railSites"] if r["state"] == "Placed"}


old, new = placed(a), placed(b)
assert old.keys() == new.keys()
for key, r in old.items():
    for k in ["Name", "X", "Y", "Z", "Nodes", "PortalW", "PortalE", "PortalN", "PortalS"]:
        assert new[key][k] == r[k], (key, k)


def tracks(base):
    graph = read(base / "graph.json")
    return {tuple(n["pos"]): {tuple(v) for v in n["edges"]} for n in graph}


initial, current = map(tracks, [before, now])
missing = [(p, v) for p in initial for v in initial[p] if v not in current.get(p, set())]
asymmetric = [(p, v) for p in current for v in current[p] if p not in current.get(v, set())]
assert not missing and not asymmetric, (len(missing), len(asymmetric))
routes0, routes = [read(base / "routes.json") for base in (before, now)]
lost = []
for r0, r in zip(routes0, routes, strict=True):
    assert all(r[k] == r0[k] for k in ["kind", "a", "b"])
    if r0["ok"] and not r["ok"]:
        lost.append((r["a"], r["b"]))
assert not lost, lost
summary = read(now / "audit/summary.json")
assert summary["native"]["both_directions"] == 545 and summary["checked_links"] == 545
assert summary["reported_gaps"] == 0 and summary["saved_blocks"]["matching_coordinates"]
assert summary["saved_blocks"]["missing"] == 0
assert read(before / "audit/actual.json") == read(now / "audit/actual.json")
run = read(now / "runways.json")
assert len(run["materials"]) == 65 and all(
    not set(x) & {"game:air", "missing"} for x in run["materials"].values()
)
expected = {"Saurieši", "Liepāja", "Skulte", "Alūksne"}
install = read(out / "Install.json")["results"][0]
assert set(install) == expected and set(install.values()) == {"ready"}
drive, audit = [read(out / (k + ".json"))["results"] for k in ("Drive", "Audit")]
for batch in [drive, audit]:
    assert {r["Name"] for r in batch} == expected
    assert all(not r.get("failure") for r in batch), batch
for r in drive:
    assert r["rotation"] >= 170 and r["visits"][-1] == "returned"
    assert r["fuel"] > 0 and r["water"] > 0 and r["waterUsed"] > 0 and r["coalUsed"] > 0
    if r["Table"]:
        assert r["turns"] == 4 and r["delta"] > 179
    else:
        assert "side tail" in r["visits"]
traces=read(now / "traces.json")
clearances={}
for r in audit:
    assert r["waterBefore"] > 0 and r["coalBefore"] > 0
    assert all(any(p[0] == x and p[2] == z for p in current) for x, z in r["nodes"])
    assert (r["Name"] in ("Liepāja", "Saurieši")) == r["Table"]
    # Include unbuilt sections, not just the nearest visible track.
    yard=MultiPoint(r["nodes"]).convex_hull
    key,= [k for k,v in old.items() if v["Name"]==r["Name"]]
    sid=key[1:].split('_')[0]
    others=[LineString(points) for k,points in traces.items() if sid not in k[1:].split('_')]
    clearance=min(yard.distance(line) for line in others)
    assert clearance>80, (r["Name"],clearance)
    clearances[r["Name"]]=round(clearance,1)
turns = local_yards(now)
assert {"Skulte", "Alūksne"} <= {r["name"] for r in turns if r["turn"]}
with (out / "turning.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    w = csv.DictWriter(stream, fieldnames=[*turns[0], "tested_facility"])
    w.writeheader()
    for t in turns:
        t["tested_facility"] = next(
            ("turntable" if r["Table"] else "triangle" for r in drive if r["Name"] == t["name"]), ""
        )
        w.writerow(t)
report = dict(
    dll=hashlib.sha256(release["EarthTransport.dll"]).hexdigest(),
    native=summary["native"],
    railNodesBefore=len(initial),
    railNodesAfter=len(current),
    lostEdges=len(missing),
    lostRouteChecks=len(lost),
    checksCompared=len(routes),
    clearanceToOtherTraces=clearances,
    unchangedOriginalGeometry=True,
    airports=len(run["materials"]),
    runwaySamples=run["samples"],
    save=summary["saved_blocks"],
    facilities=len(audit),
    liveRuns=len(drive),
)
for name in ["sections.csv", "sites.csv", "summary.json", "connectivity.json"]:
    shutil.copyfile(now / "audit" / name, out / name)
(out / "review.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(report)
