"""Bulk depot screening for the Central European expansion of the 0.8 save."""

import argparse
import csv
import hashlib
import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import networkx as nx
import numpy as np
import osmium as osm
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "europe/data"
CACHE = Path("D:/VintageModding/EarthTransport/central")
REGIONS = {"PL": ("PL",), "DE": ("SN", "BB"), "CZ": ("CZ",), "SK": ("SK",)}
TAGS = ("turntable", "rail", "narrow_gauge", "roundhouse", "engine_shed", "depot")
sys.path.insert(0, str(ROOT.parent))
from complete.scan import classify


def load(path):
    with path.open(encoding="utf8") as stream:
        return json.load(stream)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def collect(paths):
    """Read the small transport extracts. Merge overlapping German rail graphs by OSM ID."""
    graph = nx.Graph()
    coords, equipment = {}, {}
    for path in paths:
        objects = osm.FileProcessor(path, osm.osm.NODE | osm.osm.WAY).with_locations()
        tags = osm.filter.TagFilter(
            *(("railway", tag) for tag in TAGS),
            ("building", "roundhouse"),
            ("building", "engine_shed"),
        )
        for obj in objects.with_filter(tags):
            if "end_date" in obj.tags or any(
                obj.tags.get(k) == "yes"
                for k in (
                    "abandoned",
                    "disused",
                    "construction",
                    "closed",
                    "demolished",
                )
            ):
                continue
            kind = obj.tags.get("railway") or obj.tags.get("building")
            if kind in ("rail", "narrow_gauge"):
                if obj.is_node() or "crane" in (
                    obj.tags.get("service"),
                    obj.tags.get("usage"),
                ):
                    continue
                ids = [n.ref for n in obj.nodes]
                coords.update((n.ref, (n.lon, n.lat)) for n in obj.nodes)
                graph.add_edges_from(
                    ((i, j) for i, j in pairwise(ids) if i != j),
                    way=obj.id,
                    gauge=obj.tags.get("gauge", kind),
                    service=obj.tags.get("service") in ("siding", "spur", "yard"),
                )
            else:
                pts = (
                    [(obj.location.lon, obj.location.lat)]
                    if obj.is_node()
                    else [(n.lon, n.lat) for n in obj.nodes]
                )
                if pts:
                    ref = obj.type_str() + str(obj.id)
                    centre = [
                        round((min(v) + max(v)) / 2, 7) for v in zip(*pts, strict=True)
                    ]
                    equipment[ref] = {"kind": kind, "ref": ref, "coord": centre}
    if not graph:
        raise ValueError(f"No usable rail ways in {paths}")
    places = list(equipment.values())
    tracks = classify(graph, coords, places)
    return {
        "places": places,
        "switches": [coords[n] for n in graph if graph.degree(n) >= 3],
        "sidings": [row[:3] for row in tracks if row[3]],
    }


def evidence(cache, country):
    regions = REGIONS[country]
    paths = [cache / f"{r}-transport.osm.pbf" for r in regions]
    manifests = [cache / f"{r}.json" for r in regions]
    inputs = {
        p.name: digest(p)
        for p in (*paths, *manifests, Path(__file__), ROOT.parent / "complete/scan.py")
    }
    target = cache / f"{country}-depots.json"
    if target.exists():
        data = load(target)
        if data.get("inputs") == inputs:
            return data
    sources = {p.stem: load(p)["meta"] for p in manifests}
    data = dict(inputs=inputs, sources=sources, **collect(paths))
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
    temp.replace(target)
    return data


def xyz(rows):
    """Earth-centred coordinates in metres. Distances stay local even near regional seams."""
    if not rows:
        return np.empty((0, 3))
    lon, lat = np.radians(np.asarray(rows, dtype=float)[:, :2]).T
    return 6378137 * np.column_stack(
        (np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat))
    )


def assign(sites, places, reserved):
    """Give a piece of equipment to just one nearest stop, including across borders."""
    found = [[] for _ in sites]
    if not places:
        return found
    # Process areas before tagged centre nodes. Old references always take precedence.
    ordered = reserved + sorted(
        places, key=lambda obj: (obj["ref"][0] != "w", obj["ref"])
    )
    points = xyz([p["coord"] for p in ordered])
    trees = cKDTree(points)
    stations = cKDTree(xyz([s["coord"] for s in sites]))
    distances, indices = stations.query(points)
    kept = set()
    seen = set()
    for i, obj in enumerate(ordered):
        key = (obj["kind"], obj["ref"])
        if key in seen:
            continue
        seen.add(key)
        if any(
            j in kept and ordered[j]["kind"] == obj["kind"]
            for j in trees.query_ball_point(points[i], 25)
        ):
            continue
        kept.add(i)
        if i >= len(reserved) and distances[i] <= 1100:
            found[indices[i]].append(dict(obj, metres=round(float(distances[i]))))
    return found


def measure(sites, data):
    positions = xyz([s["coord"] for s in sites])
    counts = cKDTree(xyz(data["switches"])).query_ball_point(
        positions, 850, return_length=True
    )
    track = data["sidings"]
    nearby = cKDTree(xyz(track)).query_ball_point(positions, 850)
    return [
        (int(n), round(math.fsum(track[i][2] for i in ids)))
        for n, ids in zip(counts, nearby, strict=True)
    ]


def decision(site, ports, features, branches, metres):
    mapped = [p for p in features if p["kind"] in ("turntable", "triangle")]
    ref = min(mapped, key=lambda p: (p["metres"], p["ref"]), default=None)
    kind, basis = "", "none"
    if ref:
        kind, basis = ref["kind"], "mapped"
    elif (
        len(ports) == 1
        and site["kind"] in ("station", "yard")
        and branches >= 40
        and metres >= 15000
    ):
        kind, basis = "triangle", "inferred"
    fits = not site.get("micro") and (len(ports) == 1 or ports in ("ES", "NW"))
    status = "no qualifying evidence"
    candidate = None
    if kind:
        status = "no free standard exit"
        if fits:
            status = "survey"
            candidate = {
                "name": site["name"],
                "uid": site["uid"],
                "table": kind == "turntable",
                "side": 1,
                "basis": basis,
                "reference": ref,
                "branches": branches,
                "sidingMetres": metres,
            }
    row = {
        "country": site["country"],
        "name": site["name"],
        "kind": site["kind"],
        "ports": ports,
        "branchNodes": branches,
        "sidingMetres": metres,
        "facility": kind,
        "basis": basis,
        "source": " ".join(p["ref"] for p in features),
        "decision": status,
    }
    return row, candidate


def screen(doc, scans):
    stations = doc["stations"]
    for key in ("uid", "name", "ref"):
        values = [s[key] for s in stations if s.get(key)]
        if len(values) != len(set(values)):
            raise ValueError(
                f"Duplicate station {key}. Keep existing identities and qualify new names."
            )
    ports = {s["uid"]: set() for s in stations}
    for link in doc["links"]:
        for end, directions in (("a", "ES"), ("b", "WN")):
            uid = stations[link[end]]["uid"]
            port = directions[link["ns"]]
            if port in ports[uid]:
                raise ValueError(f"Duplicate exit {port} at {uid}")
            ports[uid].add(port)
    ports = {uid: "".join(sorted(v)) for uid, v in ports.items()}
    sites = [s for s in stations if s["kind"] not in ("loop", "border")]
    by_uid = {s["uid"]: s for s in sites}
    old = {s["name"]: s for s in load(BASE / "network.json")["stations"]}
    with (BASE / "screening.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    inventory = load(BASE / "facilities.json")
    inherited = {d["uid"] for d in inventory}
    previous = set()
    for row in rows:
        original = old[row["name"]]
        uid = original["uid"]
        previous.add(uid)
        if by_uid.get(uid) != original:
            raise ValueError(f"Changed or missing inherited site {uid}")
        # 0.8's Białystok yard extends south. The Central patch preserves its
        # original north-south orientation as east and west lines are added.
        lateral = uid == "PL/n3298971170" and ports[uid] in ("NW", "EN", "ENW")
        if uid in inherited and ports[uid] != row["ports"] and not lateral:
            raise ValueError(
                f"Changed depot exits at {row['name']}: {row['ports']} -> {ports[uid]}"
            )
        row["ports"] = ports[uid]

    new = [i for i, s in enumerate(sites) if s["uid"] not in previous]
    sources = load(BASE / "extracts.json")
    sources["PL-20"] = sources.pop("PL")
    counts, places = {}, []
    for country in sorted({sites[i]["country"] for i in new}):
        data = scans(country)
        sources.update(data["sources"])
        places.extend(data["places"])
        indices = [i for i in new if sites[i]["country"] == country]
        counts.update(
            zip(indices, measure([sites[i] for i in indices], data), strict=True)
        )
    reserved = [d["reference"] for d in inventory if d["reference"]]
    matches = assign(sites, places, reserved)
    for i in new:
        site = sites[i]
        row, candidate = decision(site, ports[site["uid"]], matches[i], *counts[i])
        rows.append(row)
        if candidate:
            inventory.append(candidate)
    return inventory, rows, sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument(
        "--scan-only",
        choices=REGIONS,
        nargs="+",
        help="Prepare regional caches before network assembly",
    )
    args = parser.parse_args()
    if args.scan_only:
        for country in args.scan_only:
            data = evidence(args.cache, country)
            print(
                country,
                len(data["places"]),
                "features",
                len(data["switches"]),
                "branching nodes",
                flush=True,
            )
        return
    out = ROOT / "data"
    inventory, rows, sources = screen(
        load(out / "network.json"), lambda tag: evidence(args.cache, tag)
    )
    for name, data in (("facilities", inventory), ("extracts", sources)):
        (out / f"{name}.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
        )
    with (out / "screening.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(
        len(rows),
        "named sites screened,",
        len(inventory),
        "depot candidates including inherited sites",
    )
    for item in inventory:
        print(item["name"], item["basis"], "turntable" if item["table"] else "triangle")


if __name__ == "__main__":
    main()
