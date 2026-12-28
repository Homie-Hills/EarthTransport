"""Release checks and country-level accuracy from a restarted, measured world."""

import csv
import hashlib
import json
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import shapely as sh

base = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(base / "precision/tests"))
from turning import test

if not __debug__:
    raise RuntimeError("Run review.py without -O so all checks execute")

old, lab = map(Path, sys.argv[1:3])
pilot = lab.parent.parent.name == "EuropePilot"
target = base / ("europe" if pilot else "complete")
out = target / "results"
archive = base / (
    "europe/dist/earthtransport_0.8.0.zip" if pilot else "complete/dist/earthtransport_0.7.1.zip"
)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def package(path):
    with zipfile.ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist() if not name.endswith("/")}


def placed(folder):
    p = read(folder / "progress.json")
    assert p["final"]
    return {r["Key"]: r for r in p["railSites"] + p["airports"] if r["state"] == "Placed"}


def graph(folder):
    return {tuple(n["pos"]): set(map(tuple, n["edges"])) for n in read(folder / "graph.json")}


def bridge_end(snapshot, centre, tip, entry):
    if snapshot[centre] == {tip, entry} and snapshot[tip] == {centre}:
        assert snapshot[entry] & {centre, tip} == {centre}
        return centre
    assert snapshot[centre] == {tip} and snapshot[tip] == {centre, entry}
    assert snapshot[entry] & {centre, tip} == {tip}
    return tip


def by_key(folder):
    keys = {entry["id"]: entry["key"] for entry in read(folder / "index.json")}
    return {keys[k]: v for k, v in read(folder / "audit/actual.json").items()}


def passed(folder):
    return {
        (r["kind"], r["a"], r["b"])
        for r in read(folder / "routes.json")
        if r["ok"] and r["kind"] in ("section", "journey")
    }


def stats(values):
    a = np.asarray(values)
    assert a.size
    return {
        k: round(float(v), 2)
        for k, v in zip(
            ("median", "mean", "p95", "max", "within20_pct"),
            (np.median(a), a.mean(), np.percentile(a, 95), a.max(), 100 * (a <= 20).mean()),
            strict=True,
        )
    }


def rows(name):
    with (lab / "audit" / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


release = package(archive)
assert set(release) == {
    "modinfo.json",
    "EarthTransport.dll",
    "worldconfig.json",
    "assets/game/lang/worldconfig-en.json",
}
assert release == package(lab.parent / "Mods" / archive.name)
doc = read(lab / "catalog.json")
assert doc == read(target / "data/network.json")
lookup = read(lab / "lookup.json")
assert lookup["checkedQueries"] == 1800 and lookup["revision"] == doc["revision"]
summary = read(lab / "audit/summary.json")
assert summary["generation_complete"]
s, a, links = (doc[k] for k in ("stations", "airports", "links"))
named = sum(t["kind"] not in ("loop", "border") for t in s)
assert summary["native"]["both_directions"] == summary["checked_links"] == len(links)
assert summary["native"]["reachable_with_changes"] == named
assert sum(summary["connected_with_transfers"].values()) == named
assert not summary["reported_gaps"]
assert summary["saved_blocks"]["matching_coordinates"] and not summary["saved_blocks"]["missing"]
before, now = placed(old), placed(lab)
assert len(now) == len(s) + len(a) + len(links)
assert before.keys() <= now.keys()
for key, r in before.items():
    for prop in ("X", "Y", "Z", "Name", "Length", "Nodes"):
        assert r.get(prop) == now[key].get(prop), (key, prop)
initial, current = graph(old), graph(lab)
asymmetric = [(u, v) for u, adj in current.items() for v in adj if u not in current.get(v, ())]
depots = read(out / "Audit.json")["results"]
# A 180-degree rotation interchanges the two physical bridge nodes.
# Compare both orientations only if the same approach is attached in both
# snapshots and no other rail enters or leaves either bridge node.
swaps = {}
rotated = []
for depot in depots:
    if not depot["Table"]:
        continue
    x, z = depot["centre"]
    ex, ez = depot["nodes"][6]
    assert (x - ex) ** 2 + (z - ez) ** 2 == 15**2
    (centre,) = (v for v in current if v[0] == x and v[2] == z)
    y = centre[1]
    tip = (x + 1, y, z)
    entry = (ex, y, ez)

    attached = bridge_end(current, centre, tip, entry)
    if centre in initial and bridge_end(initial, centre, tip, entry) != attached:
        swaps.update({centre: tip, tip: centre})
        rotated.append(depot["Name"])

missing = [
    (u, v)
    for u, adj in initial.items()
    for v in adj
    if swaps.get(v, v) not in current.get(swaps.get(u, u), ())
]
assert initial.keys() <= current.keys()
assert not missing and not asymmetric, (len(missing), len(asymmetric), missing[:3], asymmetric[:3])
lost = passed(old) - passed(lab)
assert not lost, sorted(lost)[:5]
live = {r["text"]: r["answer"] for r in read(lab / "live.json")}
trips = {(r["a"], r["b"]) for r in read(lab / "routes.json") if r["kind"] == "journey"}
assert len(trips) == summary["native"]["journey"]["total"]
if pilot:
    for stop in ("Trakiszki", "Suwałki", "Augustów", "Białystok"):
        trips.update({("Vilnius", stop), (stop, "Vilnius")})
for start, end in sorted(trips):
    answer = live[f"{start} > {end}"]
    assert answer.startswith(start + " → ") and " → " + end + " · " in answer and " blocks" in answer, (
        start,
        end,
        answer,
    )
previous, actual = by_key(old), by_key(lab)
changed = [k for k in previous if previous[k] != actual[k]]
assert not changed, changed[:5]
runways = read(lab / "runways.json")
assert set(runways["materials"]) == set(map(str, range(len(a))))
assert all(m and not set(m) & {"game:air", "missing"} for m in runways["materials"].values())
inventory = {t["name"]: t for t in read(target / "data/facilities.json")}
status = read(out / "Install.json")["results"][0]
assert status.keys() == inventory.keys()
assert all(v == "ready" or v.startswith("skipped: ") for v in status.values())
ready = {n for n in status if status[n] == "ready"}
assert ready and {r["Name"] for r in depots} == ready
drives = read(out / "Drive.json")["results"]
assert {r["Name"] for r in drives} == ready
for drive in drives:
    assert not drive.get("failure"), drive
    assert drive["rotation"] >= 170 and drive["visits"][-1] == "returned"
    assert drive["waterUsed"] > 0 and drive["coalUsed"] > 0
    assert drive["Table"] == inventory[drive["Name"]]["table"]
    if drive["Table"]:
        assert drive["turns"] == 4 and drive["delta"] >= 179
    else:
        assert "side tail" in drive["visits"]
if not pilot:
    retired = read(out / "Retire.json")["results"]
    assert len(retired) == 4 and sum(r["closed"] for r in retired) == 88
positions = {(x, z) for x, y, z in current}
for r in depots:
    assert not r.get("failure") and r["waterBefore"] > 0 and r["coalBefore"] > 0
    assert all(tuple(p) in positions for p in r["nodes"])
turns = test(lab)
assert {r["Name"] for r in depots if not r["Table"]} <= {t["name"] for t in turns if t["turn"]}
with (out / "turning.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    w = csv.DictWriter(stream, fieldnames=[*turns[0], "facility", "basis", "status"])
    w.writeheader()
    for t in turns:
        t["facility"] = next(
            ("turntable" if d["Table"] else "triangle" for d in depots if d["Name"] == t["name"]), ""
        )
        t["basis"] = inventory.get(t["name"], {}).get("basis", "")
        t["status"] = status.get(t["name"], "")
        w.writerow(t)

traces = read(lab / "traces.json")
sites, fields, sections = (rows(k) for k in ("sites", "airfields", "sections"))
samples = {country: [] for country in doc["countries"]}
sections_by_country = Counter()
for edge, row in zip(links, sections, strict=True):
    countries = {s[i]["country"] for i in (edge["a"], edge["b"])}
    country = next(c for c in ("PL", "EE", "LT", "LV") if c in countries)
    sections_by_country[country] += 1
    track = sh.LineString(actual[row["key"]])
    trace = sh.LineString(traces[row["key"]])
    pts = sh.line_interpolate_point(track, np.linspace(0, track.length, 1 + int(np.ceil(track.length / 4))))
    samples[country].extend(sh.distance(pts, trace))
areas = {}
for tag in samples:
    stations = [
        float(r["mapped_offset"])
        for t, r in zip(s, sites, strict=True)
        if t["country"] == tag and t["kind"] not in ("loop", "border")
    ]
    air = [float(r["mapped_offset"]) for t, r in zip(a, fields, strict=True) if t["country"] == tag]
    areas[tag] = dict(
        named=len(stations),
        airfields=len(air),
        sections=sections_by_country[tag],
        track=stats(samples[tag]),
        stations=stats(stations),
        airports=stats(air) if air else None,
    )
report = dict(
    revision=doc["revision"],
    dll=hashlib.sha256(release["EarthTransport.dll"]).hexdigest(),
    named=named,
    sites=len(s),
    sections=len(links),
    airfields=len(a),
    previousSections=len(previous),
    changedLines=changed,
    lostEdges=len(missing),
    reversedBridges=rotated,
    lostRoutes=len(lost),
    confirmedItineraries=len(trips),
    facilities=len(depots),
    native=summary["native"],
    saved=summary["saved_blocks"],
    runwaySamples=runways["samples"],
    areas=areas,
    ready={n: inventory[n]["basis"] for n in sorted(ready)},
    skipped={k: v for k, v in status.items() if k not in ready},
)
for file in (
    "sections.csv",
    "sites.csv",
    "airfields.csv",
    "summary.json",
    "journeys.csv",
    "connectivity.json",
):
    shutil.copyfile(lab / "audit" / file, out / file)
for file in ("runways.json", "live.json"):
    shutil.copyfile(lab / file, out / file)
(out / "review.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(report)
