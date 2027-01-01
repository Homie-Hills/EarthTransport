"""Validate a marked-berth run and optionally export only the measurements."""

import argparse
import json
import math
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[1] / "data" / "ports.json"
POSE = ("x", "y", "z", "dx", "dz")
PASS = ("ok", "launched", "boardOut", "cleared", "returned", "boardIn")
FAIL = ("aground", "onBottom")
REAL = ("startX", "startY", "startZ", "launchOffset", "distance", "maxSideDrift", "maxTravel")
YARD = ("Width", "Depth", "Side", "Front", "Style", "Stacks", "Warehouse", "Crane")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def index(rows, allowed):
    result = {}
    for row in rows:
        key = row["id"]
        if key not in allowed or key in result:
            raise ValueError(f"Unknown or duplicate port ID {key!r}")
        result[key] = row
    return result


def check(condition, why):
    if not condition:
        raise ValueError(why)


def numeric(row, key):
    x = row[key]
    check(type(x) in (int, float) and math.isfinite(x), f"Invalid {key}")
    return x


def group_berths(rows, catalogue, majors):
    """A port owns its primary ID, then consecutively numbered commercial berths."""
    groups = {key: [] for key in catalogue}
    for row in rows:
        key = row["id"]
        if key in catalogue:
            groups[key].append(key)
            continue
        base, _, suffix = key.rpartition("-")
        check(base in majors and suffix.isdecimal() and int(suffix) >= 2,
              f"Unknown berth {key!r}")
        groups[base].append(key)
    for base, ids in groups.items():
        if ids:
            expected = [base] + [f"{base}-{i}" for i in range(2, len(ids) + 1)]
            check(set(ids) == set(expected), f"Missing or duplicate berth at {base}")
            groups[base] = expected
    return groups


def footprints(p):
    """Recompute the half-open reservations from coordinates and apron dimensions."""
    x, z, dx, dz, length = (p[k] for k in ("x", "z", "dx", "dz", "length"))
    def rect(u0, u1, v0, v1):
        xs = [x + u * dx - v * dz for u in (u0, u1) for v in (v0, v1)]
        zs = [z + u * dz + v * dx for u in (u0, u1) for v in (v0, v1)]
        return min(xs), min(zs), max(xs) + 1, max(zs) + 1
    areas = {
        "Deck": rect(1 - length, 0, -2, 2),
        "Approach": rect(-30, 4, 3, 13),
        "Basin": rect(5, 36, -9, 23),
    }
    for name, bounds in areas.items():
        check(all(p[name][f"Item{i}"] == v for i, v in enumerate(bounds, 1)),
              f"Invalid {name} at {p['id']}")
    yard = p.get("Yard")
    if yard is not None:
        check(all(type(yard[k]) is int for k in YARD[:6])
              and all(type(yard[k]) is bool for k in YARD[6:]), "Invalid yard metadata")
        width, depth, side, front = (yard[k] for k in YARD[:4])
        check(width > 0 and depth > 0 and side in (-1, 1) and yard["Stacks"] >= 0
              and 1 - length <= front - depth + 1 <= front <= 0, "Invalid apron geometry")
        areas["Yard"] = rect(front - depth + 1, front, side * 3, side * (width + 2))
    return areas


def clearances(ports):
    areas = []
    for port in ports:
        for name, (x0, z0, x1, z1) in footprints(port).items():
            tag = port["id"] + "/" + name
            for other, a, b, c, d in areas:
                check(x0 >= c or z0 >= d or x1 <= a or z1 <= b, f"{tag} overlaps {other}")
            areas.append((tag, x0, z0, x1, z1))
    return areas


def verify(p, s, refs):
    """The charter launches 4 + half the 6.6-block beam from the actor."""
    pid = p["id"]
    check(p["source"] in refs, "Unknown source")
    check(s["port"]["id"] == pid == s["id"], "Mismatched port ID")
    for k in POSE:
        check(type(p[k]) is int and p[k] == s["port"][k], f"Wrong {k}")
    x, y, z, dx, dz = (p[k] for k in POSE)
    check(abs(dx) + abs(dz) == 1, "Invalid pier orientation")
    check(type(p["length"]) is int and p["length"] >= 30, "Short pier")
    check(-90 <= numeric(p, "bankLat") <= 90 and -180 <= numeric(p, "bankLon") <= 180,
          "Invalid bank location")
    check(s["status"] == "passed" and not s.get("reason"), "Trial incomplete or failed")
    check(all(s[k] is True for k in PASS) and all(s[k] is False for k in FAIL),
          "Launch, movement, ladder or grounding check failed")
    check(s["turnChecks"] == 36 and type(s["ticks"]) is int and 0 < s["ticks"] <= 1200,
          "Invalid clearance sweep or tick count")
    for k in REAL:
        numeric(s, k)

    # The player stands 12 blocks from the end, 1 left of the centerline.
    # The keel is 7.3 blocks to the player's right, 6.3 from the centerline.
    target_x = x + .5 - 12 * dx - 6.3 * dz
    target_z = z + .5 - 12 * dz + 6.3 * dx
    gap = math.hypot(s["startX"] - target_x, s["startZ"] - target_z)
    check(gap <= .1 and abs(s["launchOffset"] - gap) < .001, "Missed marked berth")
    check(abs(s["startY"] - (y - .125)) < .01, "Incorrect waterline")
    check(30 <= s["maxTravel"] <= 35 and abs(s["distance"]) <= 1 and
          0 <= s["maxSideDrift"] <= 1, "Unexpected movement envelope")

    # Do not publish diagnostics, environment paths, player data or entity IDs.
    dock = {k: p[k] for k in ("id", "source", "bankLat", "bankLon", "length", *POSE)}
    clearance = p.get("clearance", 4)
    check(type(clearance) is int and clearance in (3, 4), "Invalid channel depth")
    check(p["length"] <= 320, "Pier exceeds combined survey limit")
    if clearance == 3:
        check(pid.startswith("wpi"), "Changed Baltic depth requirement")
        dock["clearance"] = 3
    # Validate the reported road endpoint and half-open rectangles separately
    # from the implementation in Berth.cs. Export only their numeric bounds.
    length = p["length"]
    envelope = {"RoadEnd": (x - length * dx, z - length * dz), **footprints(p)}
    if envelope.pop("Yard", None) is not None:
        dock["Yard"] = {k: p["Yard"][k] for k in YARD}
    for key, values in envelope.items():
        dock[key] = {f"Item{i}": value for i, value in enumerate(values, 1)}
        check(all(p[key][name] == value for name, value in dock[key].items()), f"Invalid {key}")
    check(p["BridgeFloorMinY"] == y + 30, "Wrong bridge clearance")
    dock["BridgeFloorMinY"] = y + 30
    trial = {k: s[k] for k in ("id", *PASS, *FAIL, *REAL, "ticks", "turnChecks")}
    trial.update(status="passed", port={k: dock[k] for k in ("id", *POSE)})
    return dock, trial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="HarborProbe directory")
    parser.add_argument("--out", type=Path, help="Separate directory for verified data")
    parser.add_argument("--baltic", action="store_true", help="Require all Baltic sites, including when new sites are absent")
    parser.add_argument("--ports", help="Comma-separated subset, default entire catalogue")
    parser.add_argument("--min-berths", type=int, default=1, help="Minimum per commercial port")
    parser.add_argument("--require-industry", action="store_true",
                        help="Require a warehouse, crane and cargo at each commercial port")
    args = parser.parse_args()
    definitions = read(CATALOGUE)["ports"]
    extra = read(CATALOGUE.parent / "baltic/ports.json")["ports"]
    rows = read(args.folder / "ports.json")
    baltic = any(row["id"].split("-")[0] in {p["id"] for p in extra} for row in rows)
    if baltic or args.baltic or args.ports:
        definitions += extra
    if args.ports and any(k.startswith("wpi") for k in args.ports.split(",")):
        definitions += read(CATALOGUE.parent / "world/ports.json")["ports"]
    if len({p["id"] for p in definitions}) != len(definitions):
        raise ValueError("Duplicate catalogue ID")
    catalogue = {p["id"]: {a["ref"] for a in p["candidates"]} for p in definitions}
    majors = {p["id"] for p in definitions if p["kind"] == "commercial"}
    expected = args.ports.split(",") if args.ports else list(catalogue)
    if len(set(expected)) != len(expected) or not set(expected) <= catalogue.keys() or args.min_berths < 1:
        parser.error("Unknown or duplicate requested ports")
    groups = group_berths(rows, catalogue, majors)
    ports = index(rows, {key for ids in groups.values() for key in ids})
    ships = index(read(args.folder / "ships.json"), ports)
    clearances(rows)
    verified = []
    errors = []
    for base in expected:
        ids = groups[base]
        if len(ids) < (args.min_berths if base in majors else 1):
            errors.append(f"{base} has only {len(ids)} berth(s)")
        if args.require_industry and base in majors:
            for feature in ("Warehouse", "Crane", "Stacks"):
                if not any((ports[key].get("Yard") or {}).get(feature) for key in ids):
                    errors.append(f"{base} missing {feature}")
        for key in ids:
            try:
                verified.append(verify(ports[key], ships[key], catalogue[base]))
            except (KeyError, ValueError, TypeError) as exc:
                errors.append(f"{key} failed ({exc})")
    if errors:
        raise SystemExit("\n".join(errors))
    if args.out:
        if args.out.resolve() in (args.folder.resolve(), CATALOGUE.parent):
            parser.error("Output must be separate from the original evidence and catalogue")
        args.out.mkdir(parents=True, exist_ok=True)
        for filename, rows in zip(("ports.json", "ships.json"), zip(*verified)):
            (args.out / filename).write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"{len(verified)} marked berths verified across {len(expected)} of {len(catalogue)} ports")


if __name__ == "__main__":
    main()
