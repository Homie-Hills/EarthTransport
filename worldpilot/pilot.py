"""Isolated 1:10 network for checking other regions with the European pipeline."""

import argparse
import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
import shapely as sh
from sources import DATA, ROOT, regions

sys.path.insert(0, str(ROOT.parent / "adaptive"))
import extract as spans
import layout
import rail
import topology
from shapely.geometry import box

LV = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/BuildLV"
OUT = ROOT / ".work"
OUT.mkdir(exist_ok=True)


def rows(name):
    with (LV / name).open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


# Include a large, measured, land-based airport from each extract.
def airports():
    choices = {}
    for a in rows("airports.csv"):
        region = next((tag for tag in regions if tag in (a["iso_region"], a["iso_country"])), None)
        if not region or a["type"] not in ("large_airport", "medium_airport"):
            continue
        choices[a["ident"]] = (region, a)
    longest = {}
    for r in rows("runways.csv"):
        code = r["airport_ident"]
        if code not in choices or r["closed"] == "1" or not r["length_ft"]:
            continue
        tag, a = choices[code]
        m = int(float(r["length_ft"]) * 0.3048)
        if not all(
            r.get(end + "_" + dim + "_deg") for end in ("le", "he") for dim in ("longitude", "latitude")
        ):
            continue
        if tag in longest and longest[tag]["meters"] >= m:
            continue

        def delta(dim, runway=r):
            return abs(float(runway["le_" + dim + "_deg"]) - float(runway["he_" + dim + "_deg"]))

        coord = [float(a["longitude_deg"]), float(a["latitude_deg"])]
        longest[tag] = {
            "name": a["name"],
            "country": tag,
            "coord": coord,
            "build": coord,
            "code": code,
            "uid": tag + "/air/" + code,
            "kind": a["type"],
            "length": max(250, min(400, round(m / 10))),
            "axis": delta("longitude") > delta("latitude"),
            "meters": m,
            "surface": r["surface"],
        }
        if code == "VHHH":
            # The airport reference point is between runways. Centre the native
            # east-west strip on the surveyed thresholds of the selected runway.
            # Preserve the ARP for location metadata and the permanent cell key.
            ends = [
                [float(r[end + "_" + dim + "_deg"]) for dim in ("longitude", "latitude")]
                for end in ("le", "he")
            ]
            longest[tag].update(
                build=[round((a + b) / 2, 7) for a, b in zip(*ends)],
                runway=r["le_ident"] + "/" + r["he_ident"],
                thresholds=ends,
            )
    return longest


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


def update_airport():
    """Apply the VHHH placement to the isolated catalogue without recompiling rail."""
    catalog = json.loads((OUT / "network.json").read_bytes())
    revised = airports()["HK"]
    (site,) = (t for t in catalog["airports"] if t["uid"] == "HK/air/VHHH")
    if revised["uid"] != site["uid"] or revised["coord"] != site["coord"]:
        raise ValueError("Airport reference changed. Recompile the pilot catalogue.")
    site.update(revised)
    catalog.pop("revision", None)
    catalog["revision"] = hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
    save("network.json", catalog)
    print(site["code"], site["runway"], site["build"], catalog["revision"][:12])


def main(audit=ROOT / "results" / "audit.json"):
    stats = {}
    stations = []
    links = []
    structures = []
    names = set()
    air = airports()
    for tag in regions:
        doc = json.loads((DATA / (tag + ".json")).read_bytes())
        rows = doc["rows"]
        latitudes = [c[0][1] for _, t, c in rows if t.get("railway") == "rail"]
        factor = math.cos(math.radians(np.median(latitudes)))
        graph, sites, omitted, _ = rail.rail_graph(
            doc, box(-180, -90, 180, 90), tag, [], longitude_factor=factor
        )
        isolated = list(nx.isolates(graph))
        for i in isolated:
            graph.remove_node(i)
            sites.pop(i)
        stats[tag] = {
            "snapshot": doc["meta"],
            "factor": round(factor, 5),
            "named": len(sites),
            "components": nx.number_connected_components(graph),
            "isolated": len(isolated),
            "excluded": dict(Counter(e[2].split(" as ")[0].split(" transfer")[0] for e in omitted)),
        }
        if not graph:
            continue
        topology.forks(graph, sites)
        seg = topology.split(graph, sites)
        for i, t in sites.items():
            t["uid"] = tag + "/" + (t["ref"] or str(i))
            if t["name"] in names:
                t["name"] += " · " + t["uid"]
            names.add(t["name"])
        edges = layout.place(sites, seg, [], iterations=600, check_cycles=True)
        g = nx.Graph([(u, v) for u, v, *_ in seg])
        assert set(g) == set(sites) and nx.number_connected_components(g) == stats[tag]["components"]
        for group in nx.connected_components(g):
            hub = min(group, key=lambda i: (sites[i]["kind"] != "station", -g.degree(i), sites[i]["uid"]))
            for i in group:
                sites[i]["hub"] = sites[hub]["uid"]
        indices = {}
        for s in sites.values():
            indices[s["uid"]] = len(stations)
            s["sid"] = 8000001 + len(stations)
            stations.append(s)
        tagged = {
            ref: (spans.classify(t), list(map(spans.xy, c)), t) for ref, t, c in rows if spans.classify(t)
        }
        raw = {
            ref: sh.LineString(list(map(rail.xy, c)))
            for ref, t, c in rows
            if t.get("railway") in ("rail", "narrow_gauge") and len(c) > 1
        }
        errors = []
        count = Counter()
        for e in edges:
            e["a"] = indices[e["a"]]
            e["b"] = indices[e["b"]]
            trace = list(spans.segments(map(spans.xy, e["trace"])))
            for left, right, kind, refs in spans.spans(trace, e["ways"], tagged):
                path = spans.clip(trace, left, right)
                if len(path) >= 2:
                    structures.append([len(links), kind, path])
                    count["tunnels" if kind == 1 else "bridges"] += 1
            track = sh.MultiLineString([raw[ref] for ref in e["ways"] if ref in raw])
            guide = sh.LineString(list(map(rail.xy, e["trace"])))
            pts = sh.get_coordinates(sh.segmentize(guide, 10))
            errors.extend(sh.distance(sh.points(pts), track).tolist())
            links.append(e)
        stats[tag].update(
            links=len(edges),
            errors_p95_max=[round(float(x), 2) for x in np.percentile(errors, [95, 100])],
            **count,
        )
        print(tag, stats[tag]["named"], len(edges), count, stats[tag]["errors_p95_max"], flush=True)
    for i, (tag, f) in enumerate(air.items()):
        f.update(
            cell=[
                int((1900670.5777778 + 11133.15555556 * f["coord"][0]) // 2560),
                int((1001984 - 11132.62222222 * f["coord"][1]) // 2560),
            ],
            sid=9000000 + i,
        )
        stats[tag]["airport"] = f["code"]
    assert len({s["uid"] for s in stations}) == len(stations)
    assert len({tuple(a["cell"]) for a in air.values()}) == len(air)
    catalog = {
        "stations": stations,
        "links": links,
        "airports": list(air.values()),
        "countries": list(regions),
        "prime": [],
    }
    catalog["revision"] = hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
    save("network.json", catalog)
    save("structures.json", structures)
    save("facilities.json", [])
    (ROOT / "results").mkdir(exist_ok=True)
    audit.write_text(
        json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--airports-only", action="store_true", help="Update VHHH in the local pilot catalogue"
    )
    if parser.parse_args().airports_only:
        update_airport()
    else:
        main()
