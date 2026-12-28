"""Map OSM equipment first. Infer a wye only for a substantial end-of-line yard."""

import csv
import json
import math
import sys
from pathlib import Path

from scipy.spatial import cKDTree

root = Path(__file__).resolve().parent
cache = Path(sys.argv[1])
radius = 850


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def write(p, data):
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")


def choose(doc, out):
    out.mkdir(exist_ok=True)
    S = doc["stations"]
    ports = [set() for s in S]
    for e in doc["links"]:
        ports[e["a"]].add("ES"[e["ns"]])
        ports[e["b"]].add("WN"[e["ns"]])
    decisions = []
    candidates = []
    sources = {}
    for tag in doc["countries"]:
        data = load(cache / (tag + "-depots.json"))
        ids = [i for i, s in enumerate(S) if s["country"] == tag and s["kind"] not in ("loop", "border")]
        lat0 = sum(S[i]["coord"][1] for i in ids) / len(ids)

        def local(p, lat0=lat0):
            return ((p[0] - 24) * 111320 * math.cos(math.radians(lat0)), (p[1] - lat0) * 111320)

        stops = cKDTree([local(S[i]["coord"]) for i in ids])
        switches = cKDTree([local(p) for p in data["switches"]])
        tracks = cKDTree([local(p) for p in data["tracks"]])
        features = {i: [] for i in ids}
        sources[tag] = {key: data[key] for key in ("date", "sha256")}
        # Assign to a single nearest named site. Merge a tagged centre and its outline.
        for obj in sorted(data["places"], key=lambda o: (o["ref"][0] != "w", o["ref"])):
            distance, index = stops.query(local(obj["coord"]))
            if distance > 1100:
                continue
            nearby = features[ids[index]]
            if any(
                r["kind"] == obj["kind"] and math.dist(local(r["coord"]), local(obj["coord"])) < 25
                for r in nearby
            ):
                continue
            nearby.append(dict(obj, metres=round(distance)))
        for i in ids:
            t = S[i]
            pos = local(t["coord"])
            branches = len(switches.query_ball_point(pos, radius))
            rows = [data["tracks"][j] for j in tracks.query_ball_point(pos, radius)]
            sidings = round(sum(r[2] for r in rows if r[3]))
            links = ports[i]
            nearby = features[i]
            evidence = sorted(
                (p for p in nearby if p["kind"] in ("triangle", "turntable")), key=lambda p: p["metres"]
            )
            fit = not t.get("micro") and (len(links) == 1 or links == {"E", "S"} or links == {"W", "N"})
            basis = "none"
            kind = ""
            if evidence:
                kind = evidence[0]["kind"]
                basis = "mapped"
            elif (
                len(links) == 1 and t["kind"] in ("station", "yard") and branches >= 40 and sidings >= 15000
            ):
                kind = "triangle"
                basis = "inferred"
            why = "no qualifying evidence"
            if kind:
                why = "no free standard exit"
                if fit:
                    why = "survey"
                    candidates.append(
                        dict(
                            name=t["name"],
                            uid=t["uid"],
                            table=kind == "turntable",
                            side=1,
                            basis=basis,
                            reference=evidence[0] if evidence else None,
                            branches=branches,
                            sidingMetres=sidings,
                        )
                    )
            decisions.append(
                dict(
                    country=tag,
                    name=t["name"],
                    kind=t["kind"],
                    ports="".join(sorted(links)),
                    branchNodes=branches,
                    sidingMetres=sidings,
                    facility=kind,
                    basis=basis,
                    source=" ".join(p["ref"] for p in nearby),
                    decision=why,
                )
            )
    write(out / "facilities.json", candidates)
    write(out / "extracts.json", sources)
    with (out / "screening.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=decisions[0])
        writer.writeheader()
        writer.writerows(decisions)
    print(len(decisions), "sites screened", [(v["name"], v["basis"]) for v in candidates])
    return candidates


if __name__ == "__main__":
    baltic = choose(load(root / "data/network.json"), root / "data")
    eu = root.parent / "europe/data"
    if (eu / "network.json").is_file():
        extended = choose(load(eu / "network.json"), eu)
        assert extended[: len(baltic)] == baltic
