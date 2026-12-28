"""Compare accepted baseline traces with same-seed placement and restart evidence.

Run after regression.py and verify_drive.py, e.g. python -B worldpilot/fit_report.py
WestTerrainLocalAutoRepairJ:RailTerrainLocalAutoRepairJ --out path.json.
Use BUILD:- for placement only. A preview never counts as verified steam.
Add --reference BUILD:DRIVE for same-seed comparisons of saved rail samples.
"""

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
sys.path.insert(0, str(ROOT.parent / "adaptive/tests"))
from live import profile_dir, read


def pair(a, b):
    return tuple(sorted((a, b)))


def catalog(folder):
    plan = read(folder / "network.json")
    spans = defaultdict(list)
    for i, kind, path in read(folder / "structures.json"):
        xy = [(16384 + (x + 169.25) * 4007936 / 360, 1001984 - y * 1001936 / 90) for x, y in path]
        spans[i].append((kind, xy))
    sites = plan["stations"]
    lookup = {}
    for i, e in enumerate(plan["links"]):
        a, b = sites[e["a"]], sites[e["b"]]
        key = ("n" if e["ns"] else "l") + f"{a['sid']}_{a['sid']}_{b['sid']}"
        lookup[pair(a["name"], b["name"])] = key, spans[i]
    return lookup


def distances(nodes, trace):
    if not nodes:
        return []
    return sh.distance(sh.points(np.asarray(nodes)[:, [0, 2]]), sh.LineString(trace)).tolist()


def stats(values):
    if not values:
        return None
    return {
        "nodes": len(values),
        "median_p95_max": np.percentile(values, [50, 95, 100]).round(2).tolist(),
        "over50": sum(v > 50 for v in values),
        "over100": sum(v > 100 for v in values),
    }


def probe_data(record):
    """Prefer archived data. Older drives have no probe and remain usable for motion only."""
    if "spans" in record:
        return record["spans"]
    drive = record["drive"]
    root = (
        Path(os.environ["LOCALAPPDATA"])
        if drive.startswith("RailTerrainLocal")
        else Path("D:/VintageModding")
    )
    folder = root / "EarthTransport/DriveLab/VintageStoryLab" / drive
    if not (folder / "session.json").is_file():
        return None
    world = folder / read(folder / "session.json")["world"] / "DriveTest"
    if not (world / "spans.json").is_file():
        return None
    if (world / "terrain.sha256").read_text().strip().lower() != record["zipSHA256"].lower():
        raise ValueError(f"Probe ZIP mismatch in {drive}")
    return read(world / "spans.json")


def covers(xz, kind, path):
    # Crossing.Covers uses a union of segment buffers. Only the outer ends
    # are clipped, which matters when a route curves back on itself.
    path = np.asarray(path, dtype=float)
    vectors = np.diff(path, axis=0)
    length = np.linalg.norm(vectors, axis=1).sum()
    radius = np.clip(length * 0.4, 24, 56) if kind == 3 and length >= 48 else np.clip(length * 0.25, 6, 36)
    inside = np.zeros(len(xz), dtype=bool)
    for i, v in enumerate(vectors):
        norm = v @ v
        if norm < 1e-8:
            continue
        delta = xz - path[i]
        t = (delta @ v) / norm
        diff = delta - t.clip(0, 1)[:, None] * v
        here = (diff * diff).sum(axis=1) <= radius**2
        if i == 0:
            here &= t >= 0
        if i == len(vectors) - 1:
            here &= t <= 1
        inside |= here
    return inside


def footprint(points, kind, path):
    inside = covers(points[:, [0, 2]], kind, path)
    roof, air, water = points[:, 3:].T.astype(bool) & inside
    signal = roof if kind == 1 else air | water
    bounds = np.flatnonzero(np.diff(np.r_[False, signal, False]))
    return {
        "matched": int(inside.sum()),
        "covered": int(roof.sum()),
        "openBelow": int(air.sum()),
        "water": int(water.sum()),
        "proxy": int(signal.sum()),
        "longestProxyRun": int((bounds[1::2] - bounds[::2]).max(initial=0)),
    }


def measure_rail(row, probe, run, mapped):
    points = np.asarray(probe["points"], dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 6
        or len(points) < 2
        or not np.isfinite(points).all()
        or not np.isin(points[:, 3:], (0, 1)).all()
    ):
        row["failures"].append("invalid rail samples")
        return
    steps = np.linalg.norm(np.diff(points[:, :3], axis=0), axis=1)
    ends = np.asarray([probe["start"], probe["end"]]) + [0.5, 0, 0.5]
    error = np.linalg.norm(points[[0, -1], :3] - ends, axis=1)
    row["probe"] = {
        "samples": len(points),
        "length": round(probe["length"], 2),
        "maxStep": round(float(steps.max()), 3),
        "endpointError": round(float(error.max()), 3),
    }
    if (
        not run
        or probe["segments"] != run["segments"]
        or steps.max() > 1.05
        or error.max() > 1
        or not 0 < probe["length"] <= len(points) - 1 + 1e-4
    ):
        row["failures"].append("rail sampling discontinuity or wrong endpoints")
        return
    for span, (kind, path) in zip(row["spans"], mapped):
        span["finalRail"] = footprint(points, kind, path)


def crossings(mapped, section):
    # Only the last complete, non-rejected attempt can describe the placed section.
    # Filtering first prevents short, ignored spans from shifting the log alignment.
    spans = []
    eligible = []
    for kind, path in mapped:
        length = sh.LineString(path).length
        row = {
            "kind": ("", "tunnel", "bridge", "viaduct")[kind],
            "length": round(length, 1),
            "matched": None,
            "classified": None,
            "state": "belowMinimum",
        }
        spans.append(row)
        if length >= (8 if kind == 1 else 5):
            row["state"] = "unverified"
            eligible.append((row, length))
    if not eligible or "length" not in section:
        return spans
    trials = section.get("mappedTrials", [])[-len(eligible) :]
    if len(trials) != len(eligible):
        return spans
    parsed = []
    for line, (row, length) in zip(trials, eligible):
        kind = "tunnel" if row["kind"] == "tunnel" else "bridge"
        m = re.match(r"(\w+) length=([\d.]+) matched=(\d+) native=(\d+)", line)
        if not m or m[1] != kind or abs(float(m[2]) - length) > 0.051 or "rejected=False" not in line:
            return spans
        parsed.append(
            dict(
                matched=int(m[3]),
                classified=int(m[4]),
                **{k: float(v) for k, v in re.findall(r"\b(peak)=(-?[\d.]+)", line)},
                **{k: int(v) for k, v in re.findall(r"\b(deep|roof)=(\d+)", line)},
            )
        )
    for (row, _), trial in zip(eligible, parsed):
        row.update(trial)
        tunnel = row["kind"] == "tunnel"
        if not row["matched"]:
            row["state"] = "noNearbySamples"
        elif not row["classified"]:
            row["state"] = "shortCover" if tunnel and row.get("deep", 8) < 8 else "notClassified"
        elif not section.get("tunnel" if tunnel else "trestle"):
            row["state"] = "noFinalStructure"
        else:
            row["state"] = "plannerAndSection"
    return spans


def steam(run, interior):
    if not run or not run["done"] or run["error"] or run["side"] != 2:
        return 0
    n = run["segments"]
    if (
        n != interior + 1
        or run["loaded"] != n + 1
        or abs(run["speed"]) > 0.05
        or run["brake"] < 0.9
        or run["throttle"]
    ):
        return 0
    if [leg["direction"] for leg in run["legs"]] != ["out", "return"]:
        return 0
    return sum(
        leg["visited"] == n
        and leg["stopDistance"] <= 10
        and leg["topPressure"] > 0
        and leg["waterUsed"] > 0
        and leg["peak"] > 1
        for leg in run["legs"]
    )


def direct(routes, a, b):
    for route in routes:
        if route.startswith(f"/etroute {a} > {b} | "):
            hit = re.search(r" · direct · ([\d.]+) blocks", route)
            if hit:
                return float(hit[1])
    return None


def compare_spans(old, mapped, new, losses):
    if len(old["spans"]) != len(mapped) or any(
        k != kind or sh.LineString(path).hausdorff_distance(sh.LineString(other)) > 0.01
        for (k, path), (kind, other) in zip(old["spans"], mapped)
    ):
        losses.append("mapped span geometry changed")
        return
    old = old["checks"]
    eligible = [v for v in new if v["state"] != "belowMinimum"]
    if [(s["kind"], s["length"]) for s in old] != [(s["kind"], s["length"]) for s in eligible]:
        losses.append("mapped span list changed")
        return
    position = {id(s): i for i, s in enumerate(new)}
    for before, after in zip(old, eligible):
        i = position[id(after)]
        after["before"] = {k: before[k] for k in ("matched", "classified")}
        for key in ("matched", "classified"):
            a, b = before[key], after[key]
            if a is not None and (b is None or b < a):
                losses.append(f"span {i + 1} {key} {a} to {b}")


def trial(arg, base, lookup, results):
    build, _, drive = arg.partition(":")
    if not all(re.fullmatch(r"[\w-]+", name) for name in (build, drive)):
        raise ValueError("Expected BUILD:DRIVE or BUILD:-")
    survey = read(results / (build + ".json"))
    folder = profile_dir(build)
    world = folder / read(folder / "session.json")["world"]
    raw = read(world / "DemandTest/result.json")
    log = (world / "Logs/server-main.log").read_text(encoding="utf-8-sig", errors="replace")
    seed = survey["seed"]
    problems = []
    if (
        survey["profile"] != build
        or survey["scale"] != 10
        or not survey["finalBuild"]
        or survey["serverErrors"]
    ):
        problems.append("invalid build, scale or server errors")
    if (
        set(re.findall(r"Using world seed: (-?\d+)", log)) != {str(seed)}
        or raw["nodeCount"] != survey["railNodes"]
        or raw["missing"]
        or [s for s in raw["replies"] if s.startswith("/etroute ")] != survey["routes"]
    ):
        problems.append("raw results disagree with survey report")
    runs = {}
    probes = {}
    samples = None
    saved = None
    if drive != "-":
        record = read(results / (drive + ".json"))
        samples = probe_data(record)
        probes = {pair(s["from"], s["to"]): s for s in samples or []}
        saved = {
            "checked": record["savedNodes"],
            "missing": record["missingNodes"],
            "expected": survey["railNodes"],
        }
        if (
            record["profile"] != build
            or record["drive"] != drive
            or record["zipSHA256"].lower() != survey["testedZipSHA256"].lower()
            or record["serverErrors"]
            or saved["checked"] != saved["expected"]
            or saved["missing"]
            or not record["motion"]["final"]
            or record["motion"]["error"]
        ):
            problems.append("restart or drive evidence failed")
        for run in record["motion"]["runs"]:
            runs[pair(run["from"], run["to"])] = run
        if len(runs) != len(record["motion"]["runs"]):
            problems.append("duplicate driven pair")
    placed = dict(re.findall(r"\[rnrworldgen\] line (\S+) Placed: (.*)", log))
    choices = dict(re.findall(r"\[EarthTransport\] Fit (\S+) (.*)", log))
    if "[EarthTransport] Fit retained original " in log:
        problems.append("fit exception reported, check log")
    actual = {pair(line["from"], line["to"]): line for line in raw["lines"]}
    requests = [pair(*s.split(" > ")) for s in survey["requests"] if " > " in s]
    if set(actual) != set(requests) or len(actual) != len(requests) or len(raw["lines"]) != len(requests):
        problems.append("requested and measured sections differ")
    if drive != "-" and set(runs) != set(requests):
        problems.append("requested and driven sections differ")
    if samples is not None and (set(probes) != set(requests) or len(probes) != len(samples)):
        problems.append("requested and sampled sections differ")
    rows, prior_values, current_values = [], [], []
    for names in requests:
        a, b = names
        old = base.get((seed, names))
        key, mapped = lookup.get(names, (None, []))
        sec = survey["sections"].get(key, {})
        line = actual.get(names)
        nodes = line["nodes"] if line else []
        routes = [direct(survey["routes"], a, b), direct(survey["routes"], b, a)]
        run = runs.get(names)
        passes = steam(run, len(nodes)) if drive != "-" else None
        losses, failures = [], []
        spans = crossings(mapped, sec)
        row = {
            "pair": names,
            "key": key,
            "baseline": old and old["build"],
            "routes": routes,
            "passes": passes,
            "legs": [
                {k: leg.get(k) for k in ("direction", "visited", "covered", "river", "openBelow")}
                for leg in (run or {}).get("legs", [])
            ],
            "totals": {
                k: sec.get(k)
                for k in ("length", "tunnel", "trestle", "hosts", "portals", "missing", "gaps")
            },
            "spans": spans,
            "failures": failures,
            "losses": losses,
        }
        metrics = re.search(r"grade ([^,]+), radius ([^,]+),", placed.get(key, ""))
        if metrics:
            row["grade"], row["radius"] = metrics.groups()
        if key in choices:
            row["choice"] = choices[key]
        rows.append(row)
        if names in probes:
            measure_rail(row, probes[names], run, mapped)
        if (
            not line
            or not nodes
            or sec.get("missing") != 0
            or sec.get("gaps") != 0
            or not {"length", "trestle", "tunnel"} <= sec.keys()
        ):
            failures.append("incomplete placement")
        if not all(routes):
            failures.append("not direct both ways")
        if passes not in (None, 2):
            failures.append("steam")
        if any(s["state"] == "unverified" for s in spans):
            failures.append("unverified span evidence")
        if not old:
            row["comparison"] = "no same-seed baseline"
            if nodes:
                row["ownGuideOffsets"] = stats(distances(nodes, line["trace"]))
            continue
        row.update(
            guide=old["guide"],
            oldRoute=old["route"],
            oldTotals={k: old[k] for k in ("section", "tunnel", "trestle")},
        )
        if not line or not nodes:
            losses.append("lost baseline geometry")
            continue
        guide = old["trace"]
        before, after = distances(old["nodes"], guide), distances(nodes, guide)
        prior_values.extend(before)
        current_values.extend(after)
        row.update(before=stats(before), after=stats(after))
        ref, candidate = sh.LineString(guide), sh.LineString(line["trace"])
        if ref.hausdorff_distance(candidate) > 0.01:
            failures.append("changed guide")
        for metric, x, y in zip(
            ("median", "p95", "max"), row["before"]["median_p95_max"], row["after"]["median_p95_max"]
        ):
            if y > x:
                losses.append(f"{metric} offset {x} to {y}")
        for k in ("tunnel", "trestle"):
            if sec.get(k, 0) < old[k]:
                losses.append(f"{k} total {old[k]} to {sec.get(k, 0)}")
        compare_spans(old, mapped, spans, losses)
    return {
        "build": build,
        "drive": drive,
        "seed": seed,
        "zipSHA256": survey["testedZipSHA256"],
        "problems": problems,
        "saved": saved,
        "probeAvailable": samples is not None,
        "before": stats(prior_values),
        "after": stats(current_values),
        "sections": rows,
    }


def compare_rail(trials, references):
    prior = {}
    for t in references:
        if not t["probeAvailable"]:
            t["problems"].append("missing reference rail samples")
        for row in t["sections"]:
            if row["failures"]:
                t["problems"].append("invalid reference section " + " > ".join(row["pair"]))
            key = (t["seed"], row["pair"])
            if key in prior:
                raise ValueError(f"Duplicate reference for {key}")
            prior[key] = (t["drive"], row)
    for t in trials:
        if references and t["drive"] != "-" and not t["probeAvailable"]:
            t["problems"].append("missing candidate rail samples")
        for row in t["sections"]:
            found = prior.get((t["seed"], row["pair"]))
            if not found or not t["probeAvailable"]:
                continue
            drive, old = found
            row["referenceDrive"] = drive
            row["priorGrade"] = old.get("grade")
            for i, (a, b) in enumerate(zip(old["spans"], row["spans"]), 1):
                if "finalRail" not in a or "finalRail" not in b:
                    continue
                b["priorRail"] = a["finalRail"]
                for k in ("matched", "proxy", "longestProxyRun"):
                    before, after = a["finalRail"][k], b["finalRail"][k]
                    if before > after:
                        row["losses"].append(f"span {i} saved rail {k} {before} to {after}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", nargs="+", metavar="BUILD:DRIVE")
    parser.add_argument("--baseline", type=Path, default=RESULTS / "traces.json")
    parser.add_argument("--reference", action="append", default=[], metavar="BUILD:DRIVE")
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--plan", type=Path, default=ROOT / ".work/auto")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out and args.out.resolve() == args.baseline.resolve():
        parser.error("Do not overwrite the baseline")
    baseline = {}
    for t in read(args.baseline):
        key = t["seed"], pair(t["start"], t["end"])
        if t["passes"] == 2 and t["route"] and t["nodes"]:
            baseline.setdefault(key, t)
    lookup = catalog(args.plan)
    trials = [trial(p, baseline, lookup, args.results) for p in args.profiles]
    references = [trial(p, baseline, lookup, args.results) for p in args.reference]
    compare_rail(trials, references)
    rows = [r for t in trials for r in t["sections"]]
    summary = {
        "invalidTrials": sum(bool(t["problems"]) for t in trials),
        "invalidReferences": sum(bool(t["problems"]) for t in references),
        "previewTrials": sum(t["drive"] == "-" for t in trials),
        "requested": len(rows),
        "noBaseline": sum(not r["baseline"] for r in rows),
        "paired": sum("before" in r for r in rows),
        "directBoth": sum(all(r["routes"]) for r in rows),
        "steamBoth": sum(r["passes"] == 2 for r in rows),
        "failures": sum(bool(r["failures"]) for r in rows),
        "losses": sum(bool(r["losses"]) for r in rows),
        "sampledSections": sum("probe" in r for r in rows),
        "comparedSpans": sum("priorRail" in s for r in rows for s in r["spans"]),
        "spanStates": Counter(s["state"] for r in rows for s in r["spans"]),
    }
    report = {
        "summary": summary,
        "notes": [
            "First verified same-seed trace for each unordered station pair. Offsets use its original guide.",
            "Paired offsets include only surviving sections. Failures and unmatched pairs are listed separately.",
            "steamBoth counts completed motion checks. Check invalidTrials for missing requests and restart errors.",
            "plannerAndSection means positive classified samples and a positive section total. Exact built overlap is unknown.",
            "shortCover means fewer than 8 consecutive planner samples at roof depth. belowMinimum spans were not evaluated.",
            "Losses flag metric declines for review, including lower section totals away from a mapped span.",
            "finalRail counts saved track samples in Crossing.Covers, including short spans skipped by the planner. Footprints can overlap.",
            "Tunnel proxy requires a solid underside 5–10 blocks up. Deck proxy requires air at both 2 and 3 blocks down, or water within 18 below.",
            "These signals describe the surroundings. They cannot prove a structure or its exact length.",
            "priorRail compares only same-seed reference drives. Counts are samples at roughly one-block spacing, not lengths.",
        ],
        "references": references,
        "trials": trials,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf8")
        print(json.dumps(summary))
    else:
        print(text)
    if summary["failures"] or summary["invalidTrials"] or summary["invalidReferences"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
