"""Build a portable offline atlas from the planned catalogue and archived 0.8 checks."""

import argparse
import csv
import itertools
import json
import math
from pathlib import Path

from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent
PILOT = ROOT.parent / "europe"


def read(path):
    return json.loads(path.read_bytes())


def rows(name):
    with (PILOT / "results" / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def outlines(folder):
    land = read(ROOT.parent / "precision/data/land.json")
    land.update(read(PILOT / "data/land.json"))
    land.update(read(folder / "land.json"))
    for tag, obj in land.items():
        geom = shape(obj).simplify(0.0015)
        parts = [geom] if geom.geom_type == "Polygon" else geom.geoms
        yield (
            tag,
            [
                [[round(x, 5), round(y, 5)] for x, y in ring.coords]
                for poly in parts
                for ring in (poly.exterior, *poly.interiors)
            ],
        )


def atlas_data(folder):
    plan = read(folder / "network.json")
    old = read(PILOT / "data/network.json")
    review = read(PILOT / "results/review.json")
    if review["revision"] != old["revision"]:
        raise ValueError("0.8 review does not match its catalogue")
    known = {}
    for key, filename in (("stations", "sites"), ("airports", "airfields")):
        for site, row in zip(old[key], rows(filename), strict=True):
            if site["name"] == row["name"] and row["status"] == "Placed":
                known[site["uid"]] = site
    verified = {}
    for edge, row in zip(old["links"], rows("sections"), strict=True):
        a, b = [old["stations"][edge[k]] for k in ("a", "b")]
        if (a["name"], b["name"]) != (row["station_a"], row["station_b"]):
            raise ValueError(f"0.8 section mismatch {row['id']}")
        if row["status"] == "Placed" and row["forward"] == row["backward"] == "True" and row["gaps"] == "0":
            verified[a["uid"], b["uid"]] = edge
    inventory = {d["uid"]: d for d in read(folder / "facilities.json")}
    previous = read(PILOT / "data/facilities.json")
    places = []
    surveys = read(folder / "surveys.json") if (folder / "surveys.json").exists() else {}
    for t in plan["stations"] + plan["airports"]:
        site = {k: t[k] for k in ("name", "country", "build", "kind", "code", "aliases") if k in t}
        move = surveys.get(t.get("code"))
        if move:
            lon, lat = t["build"]
            site["build"] = [lon + move["x"] / 11133.15555556, lat - move["z"] / 11132.62222222]
        site["tested"] = t == known.get(t["uid"])
        if t["uid"] in inventory:
            candidate = inventory[t["uid"]]
            label = "Turntable" if candidate["table"] else "Reversing triangle"
            status = "Candidate for survey"
            if site["tested"] and candidate in previous:
                if t["name"] in review["ready"]:
                    status = "Tested in 0.8"
                elif t["name"] in review["skipped"]:
                    status = "0.8 " + review["skipped"][t["name"]]
            source = candidate.get("reference")
            detail = (
                f"{source['ref']} · {source['metres']} m from station"
                if source
                else f"{candidate['branches']} branches · {candidate['sidingMetres']:,} m of sidings"
            )
            site["depot"] = [label, candidate["basis"], detail, status]
        places.append(site)
    links = []
    for edge in plan["links"]:
        a, b = edge["a"], edge["b"]
        prior = verified.get((plan["stations"][a]["uid"], plan["stations"][b]["uid"]))
        tested = places[a]["tested"] and places[b]["tested"] and prior == edge
        trace = edge["trace"]
        length = sum(
            math.hypot((p[0] - q[0]) * 11133.15556, (p[1] - q[1]) * 11132.62222)
            for p, q in itertools.pairwise(trace)
        )
        links.append([a, b, int(tested), round(length, 1), [[round(v, 5) for v in p] for p in trace]])
    return {"places": places, "links": links, "land": dict(outlines(folder)), "revision": plan["revision"]}


def render(folder):
    template = (ROOT / "atlas.html.in").read_text(encoding="utf8")
    embedded = json.dumps(atlas_data(folder), separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return template.replace("__ATLAS_DATA__", embedded.replace("<", r"\u003c"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=ROOT / "data")
    cli.add_argument("--output", type=Path, default=ROOT / "Central.html")
    args = cli.parse_args()
    args.output.write_text(render(args.data), encoding="utf8")
    print(args.output, args.output.stat().st_size, "bytes")
