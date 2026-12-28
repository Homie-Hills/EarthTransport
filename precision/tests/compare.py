"""Like-for-like audit of generated sections using permanent railway keys."""

import csv
import json
import math
import os
from pathlib import Path

import numpy as np
import shapely as sh

root = Path(__file__).resolve().parents[1]
out = root / "results"
previous = root.parent / "baltic/results"


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def load(name):
    base = Path(os.environ["LOCALAPPDATA"]) / "VintageStoryLab" / name
    f = base / read(base / "session.json")["world"] / "FullCheck"

    def rows(k):
        return list(csv.DictReader((f / "audit" / (k + ".csv")).open(encoding="utf-8-sig")))

    plan = read(f / "catalog.json")
    traces = read(f / "traces.json")
    actual = read(f / "audit/actual.json")
    sections = {}
    for row, e in zip(rows("sections"), plan["links"], strict=True):
        if row["status"] != "Placed":
            continue
        a, c = (plan["stations"][e[k]] for k in ["a", "b"])
        tag = "EE" if "EE" in (a["country"], c["country"]) else "LT"
        route = sh.LineString(actual[row["id"]])
        mapped = sh.LineString(traces[row["key"]])
        samples = sh.line_interpolate_point(
            route, np.linspace(0, route.length, math.ceil(route.length / 4) + 1)
        )
        sections[row["key"]] = dict(
            row=row,
            ids=(a["uid"], c["uid"]),
            tag=tag,
            trace=e["trace"],
            distances=sh.distance(samples, mapped),
        )
    return sections, {
        r["key"]: r
        for r in rows("sites")
        if r["status"] == "Placed" and r["kind"] not in ("loop", "border")
    }


def stats(arr):
    a = np.array(arr)
    return dict(
        samples=len(a),
        **{
            k: round(float(n), 2)
            for k, n in zip(
                ("median", "mean", "p95", "max", "within20pct"),
                (np.median(a), np.mean(a), np.percentile(a, 95), np.max(a), 100 * np.mean(a <= 20)),
            )
        },
    )


a, s = load("BalticPreview")
b, t = load("BalticPrecision")
pilot = set((previous / "pilot.txt").read_text().splitlines())
common = [k for k, v in a.items() if v["row"]["id"] in pilot]
assert len(common) == 56 and a.keys() <= b.keys() and s.keys() <= t.keys()
for k in a:
    assert a[k]["ids"] == b[k]["ids"] and a[k]["trace"] == b[k]["trace"]
    if k not in common:
        assert np.array_equal(a[k]["distances"], b[k]["distances"])
original = {
    r["key"]
    for r in csv.DictReader((root.parent / "regional/results/sites.csv").open(encoding="utf-8-sig"))
}
stops = sorted(s.keys() - original)
assert len(stops) == 25
groups = {
    "matched": common,
    "short": [k for k in common if float(a[k]["row"]["length"]) < 250],
    "long": [k for k in common if float(a[k]["row"]["length"]) >= 250],
    "additional": sorted(b.keys() - a.keys()),
}
for tag in ("EE", "LT"):
    groups[tag] = [k for k in common if a[k]["tag"] == tag]
audit = {}
for label, d, sites in [("before", a, s), ("after", b, t)]:
    result = {}
    for key, keys in groups.items():
        if not keys or (key == "additional" and d is a):
            continue
        result[key] = dict(sections=len(keys), **stats(np.concatenate([d[k]["distances"] for k in keys])))
    result["stations"] = stats([float(sites[k]["mapped_offset"]) for k in stops])
    audit[label] = result
audit["improved"] = sum(bool(a[k]["distances"].mean() > b[k]["distances"].mean()) for k in common)
audit["unchanged"] = sum(bool(np.array_equal(a[k]["distances"], b[k]["distances"])) for k in common)
audit["coverage"] = {"before": read(previous / "coverage.json"), "after": read(out / "coverage.json")}
(out / "comparison.json").write_text(json.dumps(audit, indent=2), encoding="utf8")
with (out / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    w = csv.writer(stream)
    w.writerow(["from", "to", "mean_before", "mean_after", "max_before", "max_after"])
    for k in sorted(common, key=lambda k: -a[k]["distances"].mean()):
        r = a[k]["row"]
        w.writerow(
            [r["station_a"], r["station_b"]] + [d[k]["row"][f] for f in ("mean", "max") for d in (a, b)]
        )
print(audit["after"])
