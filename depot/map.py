"""Build the offline atlas with map.py LAB [OUTPUT]. Use '-' for an untested preview."""

import csv
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
output = Path(sys.argv[2]) if len(sys.argv) > 2 else root


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


source = output if output.name in ("complete", "europe") else root.parent / "precision"
doc = read(source / "data/network.json")
land = read(root.parent / "precision/data/land.json")
if output.name == "europe":
    land.update(read(output / "data/land.json"))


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
if len(sys.argv) > 1 and sys.argv[1] != "-":
    lab = Path(sys.argv[1])
    audit = lab / "audit"
    assert read(lab / "catalog.json") == doc
    sys.path.insert(0, str(root.parent / "precision/tests"))
    from turning import test as inspect_yards

    turns = {r["name"]: r for r in inspect_yards(lab)}
    depots = {r["Name"]: r for r in read(output / "results/Audit.json")["results"]}
    plans = output / "data/facilities.json"
    evidence = {v["name"]: v for v in read(plans)} if plans.exists() else {}
    status = read(output / "results/Install.json")["results"][0]
    if evidence:
        assert evidence.keys() == status.keys()
        assert all(v == "ready" or v.startswith("skipped: ") for v in status.values())
        assert depots.keys() == {name for name, result in status.items() if result == "ready"}
    graph = read(lab / "graph.json")
    yards = {r["Name"]: r for r in read(lab / "progress.json")["railSites"] if r["Name"] in depots}
    for site in network["stations"]:
        if site["name"] in evidence:
            entry = evidence[site["name"]]
            site["evidence"] = dict(**entry, status=status[site["name"]])
        if site["name"] in turns:
            site["turn"] = turns[site["name"]]["turn"]
        if site["name"] in depots:
            yard = depots[site["name"]]
            s = yards[site["name"]]
            if evidence:
                assert yard["Table"] == site["evidence"]["table"]
            yard["platform"] = [
                [geo(x, z), geo(u, v)]
                for n in graph
                for x, _, z in [n["pos"]]
                if max(abs(x - s["X"]), abs(z - s["Z"])) <= 36
                for u, _, v in n["edges"]
                if (x, z) < (u, v) or max(abs(u - s["X"]), abs(v - s["Z"])) > 36
            ]
            site["yard"] = {**yard, "type": "Turntable" if yard["Table"] else "Reversing triangle"}
            for key in ("centre", "water", "coal", "control", "station"):
                if yard[key]:
                    site["yard"][key] = geo(*yard[key])
            for key in ("nodes", "switches"):
                site["yard"][key] = [geo(*p) for p in yard[key]]

    def rows(name):
        with (audit / (name + ".csv")).open(encoding="utf-8-sig") as stream:
            return list(csv.DictReader(stream))

    strips = {row["i"]: row for row in read(lab / "fields.json")["sites"] if row["state"] == "Placed"}
    for kind, name in [("stations", "sites"), ("airports", "airfields")]:
        for i, (t, r) in enumerate(zip(network[kind], rows(name), strict=True)):
            assert t["name"] == r["name"]
            if r["status"] == "Placed":
                t.update(build=geo(int(r["x"]), int(r["z"])), placed=True)
                if kind == "airports":
                    t.update(length=strips[i]["length"], axis=strips[i]["AxisX"])
            elif r["status"] not in ("Planned", "Pending"):
                t["failure"] = r["status"]
    actual = read(audit / "actual.json")
    routes = read(lab / "routes.json") if (lab / "routes.json").exists() else []
    for i, (t, r) in enumerate(zip(network["links"], rows("sections"), strict=True)):
        a, b = (network["stations"][t[k]]["name"] for k in ("a", "b"))
        assert (a, b) == (r["station_a"], r["station_b"])
        if r["id"] in actual:
            t["actual"] = [geo(*pt) for pt in actual[r["id"]]]
            pair = routes[2 * i : 2 * i + 2]
            t["tested"] = (
                r["status"] == "Placed"
                and len(t["actual"]) >= 2
                and [(q["a"], q["b"]) for q in pair if q["kind"] == "section" and q["ok"]] == [(a, b), (b, a)]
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
template = template.replace("__VERSION__", read(output / "modinfo.json")["version"])
if "PL" in land:
    template = template.replace("Baltic atlas", "Baltics + Poland").replace(
        "Search the Baltics", "Search the Baltics and Poland"
    )
(output / ("Europe.html" if "PL" in land else "Baltics.html")).write_text(
    template.replace("__DATA__", encode(network)).replace("__LAND__", encode(land)), encoding="utf8"
)
print(sum(l.get("tested", False) for l in network["links"]), "tested sections")
