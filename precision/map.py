"""Build the static, offline atlas. Only export measured positions for placed sites."""

import csv
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


doc = read(root / "data/network.json")
land = read(root / "data/land.json")


def geo(x, z):
    return [round((x - 1900670.57777778) / 11133.15555556, 7), round((1001984 - z) / 11132.622222222, 7)]


def trim(row, keys):
    return {key: row[key] for key in keys.split() if key in row}


network = dict(stations=[], airports=[], links=[], journeys={})
for kind in ("stations", "airports"):
    for t in doc[kind]:
        network[kind].append(trim(t, "name coord build kind country aliases axis code length"))
for t in doc["links"]:
    network["links"].append(trim(t, "a b trace"))
if len(sys.argv) > 1:
    lab = Path(sys.argv[1])
    audit = lab / "audit"
    from tests.turning import test as inspect_yards

    turns = {r["name"]: r for r in inspect_yards(lab)}
    for site in network["stations"]:
        if site["name"] in turns:
            site["turn"] = turns[site["name"]]["turn"]
    assert read(lab / "catalog.json") == doc

    def rows(name):
        return list(csv.DictReader((audit / (name + ".csv")).open(encoding="utf-8-sig")))

    for kind, name in [("stations", "sites"), ("airports", "airfields")]:
        for t, r in zip(network[kind], rows(name), strict=True):
            if r["status"] == "Placed":
                t.update(build=geo(int(r["x"]), int(r["z"])), placed=True)
            elif r["status"] not in ("Planned", "Pending"):
                t["failure"] = r["status"]
    actual = read(audit / "actual.json")
    routes = read(lab / "routes.json") if (lab / "routes.json").exists() else []
    for i, (t, r) in enumerate(zip(network["links"], rows("sections"), strict=True)):
        if r["id"] in actual:
            t["actual"] = [geo(*pt) for pt in actual[r["id"]]]
            t["tested"] = bool(
                routes
                and all(routes[k]["ok"] for k in [2 * i, 2 * i + 1])
                and r["unmatched_edges"] == "0"
                and r["gaps"] == "0"
            )
    network["run"] = read(audit / "summary.json")["timestamp"]
    if routes:
        for q in read(lab / "live.json"):
            if " → " in q["answer"] and " > " in q["text"]:
                network["journeys"][q["text"]] = q["answer"]
for tag, geom in land.items():
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    land[tag] = [[[round(x, 5), round(y, 5)] for x, y in poly[0]] for poly in polys]


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False).replace("<", r"\u003c")


template = (root / "atlas.html.in").read_text(encoding="utf8")
(root / "Baltics.html").write_text(
    template.replace("__DATA__", encode(network)).replace("__LAND__", encode(land)), encoding="utf8"
)
print(sum(l.get("tested", False) for l in network["links"]), "tested sections")
