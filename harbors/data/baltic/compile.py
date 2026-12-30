"""Regenerate EE/LT survey anchors and procedural terminal targets."""
import argparse
import importlib.util
import json
import math
from pathlib import Path

from extract import HERE, NAMES, extract

spec = importlib.util.spec_from_file_location("industry", HERE.parent / "industry/compile.py")
industry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(industry)

# The first two references mark separate opportunities in each port. In
# narrow channels, the second is near the open coast wherever possible.
ROSTER = [
    ("EE", "tallinn", "Tallinn", "commercial", "n421693998", "w117934390", 850),
    ("EE", "muuga", "Muuga", "commercial", "n6647120547", "w135248784", 1400),
    ("EE", "paldiski", "Paldiski", "commercial", "n3042008678", "n9272061050", 900),
    ("EE", "parnu", "Pärnu", "regional", "w1472093295", "w709318843", 950),
    ("EE", "kuivastu", "Kuivastu", "regional", "n30300975", "w1116340947", 450),
    ("EE", "virtsu", "Virtsu", "regional", "n30304996", "w1334801704", 480),
    ("LT", "klaipeda", "Klaipėda", "commercial", "n412686570", "w251336467", 1650),
    ("LT", "sventoji", "Šventoji", "regional", "w1462585769", "w233601165", 660),
    ("LT", "nida", "Nida", "marina", "n833694698", "w598847197", 650),
]
RANK = {"berth": 5, "ferry": 5, "quay": 4, "pier": 3, "harbour": 2, "marina": 2, "breakwater": 1}


def distance(a, b):
    scale = math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    return 111320 * math.hypot((a["lon"] - b["lon"]) * scale, a["lat"] - b["lat"])


def select(rows, first, second, radius):
    chosen = [rows[first], rows[second]]
    nearby = [f for f in rows.values() if f["kind"] in RANK
              and min(distance(f, a) for a in chosen) <= radius]
    while len(chosen) < 6:
        options = []
        for row in nearby:
            gap = min(distance(row, anchor) for anchor in chosen)
            if gap >= max(85, 0.18 * radius):
                options.append((min(gap, 1200) * (1 + 0.2 * RANK[row["kind"]]), row["ref"]))
        if not options:
            break
        chosen.append(rows[max(options)[1]])
    return chosen


def compile_ports(sources):
    ports, profiles, evidence = [], [], []
    for cc, key, name, kind, first, second, radius in ROSTER:
        rows = sources[cc]
        selected = select(rows, first, second, radius)
        candidates = [{k: row[k] for k in ("lon", "lat", "ref")} for row in selected]
        port = dict(id=key, name=name, kind=kind, country=cc, candidates=candidates)
        ports.append(port)
        record = dict(id=key, anchors=selected)
        if kind == "commercial":
            features = [f for f in rows.values() if f["kind"] in industry.TAGS.values()
                        and min(distance(f, c) for c in candidates) <= 1250]
            # Project longitude to the local scale before applying the shared
            # terminal density, direction and cargo rules based on Latvia.
            center = candidates[0]
            ratio = math.cos(math.radians(center["lat"])) * 111320 / 60600

            def projected(f):
                return dict(f, lon=center["lon"] + (f["lon"] - center["lon"]) * ratio)
            targets, report = industry.profile(dict(port, candidates=list(map(projected, candidates))),
                                                list(map(projected, features)))
            profiles.append(targets)
            report["features"] = [rows[f["ref"]] for f in report["features"]]
            record.update(report)
        evidence.append(record)
    return {"ports": ports, "industry": profiles, "evidence": evidence}


def validate(records):
    ports = records["ports"]
    if len({p["id"] for p in ports}) != len(ROSTER):
        raise ValueError("Duplicate or missing port")
    refs = set()
    for p in ports:
        if not p["id"].isascii() or not p["id"].isalpha() or not p["id"].islower():
            raise ValueError("Invalid port identifier")
        if not 2 <= len(p["candidates"]) <= 6:
            raise ValueError("Missing alternative survey site")
        bounds = (23.3, 25.1, 58.3, 59.6) if p["country"] == "EE" else (20.9, 21.2, 55.2, 56.1)
        for i, c in enumerate(p["candidates"]):
            if not bounds[0] < c["lon"] < bounds[1] or not bounds[2] < c["lat"] < bounds[3]:
                raise ValueError(f"Unexpected coordinate {c}")
            if c["ref"] in refs or any(distance(c, a) < 85 for a in p["candidates"][:i]):
                raise ValueError(f"Duplicate or crowded survey point {c}")
            refs.add(c["ref"])
    print(f"{len(ports)} ports, {len(refs)} anchors, {len(records['industry'])} terminal profiles")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Geofabrik snapshot directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    records = compile_ports({cc: {f["ref"]: f for f in extract(args.directory, cc)} for cc in NAMES})
    validate(records)
    for name, rows in records.items():
        path = HERE / (name + ".json")
        data = json.dumps(dict(ports=rows), ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if data != path.read_text(encoding="utf8"):
                raise ValueError(f"Mismatch in {path}")
        else:
            path.write_text(data, encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
