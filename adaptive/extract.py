"""Clip explicitly tagged OpenStreetMap rail structures to the West plan.

Run with BuildLV Python. Only cached source files are read. Output records are
[zero-based network link index, 1 for tunnel or 2 for bridge, lon/lat trace].
"""

import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/BuildLV"
PLAN = HERE.parent / "west/data/network.json"
SCALE = 11133.1555555556, -11132.6222222222
OFFSET = 2.5  # Blocks, allowing for simplification of the published line.
ALIGNMENT = 0.9  # Absolute cosine. Either direction is valid.
JOIN = 0.15  # Rounding and small differences of projection at bends.
KINDS = {1: "tunnel", 2: "bridge"}


def xy(p):
    return (p[0] - 24) * SCALE[0], (p[1] - 57) * SCALE[1]


def ll(p):
    return [round(24 + p[0] / SCALE[0], 8), round(57 + p[1] / SCALE[1], 8)]


def classify(t):
    if t.get("railway") not in ("rail", "narrow_gauge") or t.get("disused:railway") == t["railway"]:
        return
    if "end_date" in t or "crane" in (t.get("usage"), t.get("service")):
        return
    if any(t.get(k) == "yes" for k in ("abandoned", "disused", "construction", "demolished", "closed")):
        return
    if t.get("tunnel") == "yes":
        return 1
    if t.get("bridge") in {"yes", "movable", "trestle", "cantilever", "viaduct"}:
        return 2


def read_sources(needed):
    files = [CACHE / "west-cache" / (tag + ".json") for tag in ("DE", "PL", "CZ", "SK")]
    files.extend([CACHE / "baltic/EE.json", CACHE / "baltic/LT.json", CACHE / "osm.json"])
    seen, selected, hashes = set(), {}, {}
    for file in files:
        raw = file.read_bytes()
        hashes[file.relative_to(CACHE).as_posix()] = hashlib.sha256(raw).hexdigest()
        doc = json.loads(raw)
        del raw
        for ref, tags, coords in doc if isinstance(doc, list) else doc["rows"]:
            if ref not in needed or ref in seen:
                continue
            seen.add(ref)
            kind = classify(tags)
            if kind and len(coords) >= 2:
                name = tags.get(KINDS[kind] + ":name") or tags.get("name", "")
                selected[ref] = kind, list(map(xy, coords)), name
        del doc
    if needed - seen:
        raise ValueError(f"Missing {len(needed - seen)} cited OSM ways")
    return selected, hashes


def segments(points):
    length = 0.0
    for (x, y), (a, b) in pairwise(points):
        dx, dy = a - x, b - y
        size = math.hypot(dx, dy)
        if size:
            yield length, x, y, dx / size, dy / size, size
            length += size


def overlap(segment, a, b):
    """Project one tagged edge and clip to the finite, aligned trace segment.

    In a local frame with x along the trace, only accept x where the source
    edge is within OFFSET laterally. No buffer extends past a portal or deck.
    """
    start, x, y, ux, uy, length = segment
    p, q = a[0] - x, a[1] - y
    dx, dy = b[0] - a[0], b[1] - a[1]
    along = ux * dx + uy * dy
    if not along or abs(along) < ALIGNMENT * math.hypot(dx, dy):
        return
    lo = ux * p + uy * q
    hi = lo + along
    left, right = max(0, min(lo, hi)), min(length, max(lo, hi))
    if right <= left:
        return
    across = ux * q - uy * p
    slope = (ux * dy - uy * dx) / along
    if abs(slope) > 1e-12:
        center, radius = lo - across / slope, abs(OFFSET / slope)
        left, right = max(left, center - radius), min(right, center + radius)
    elif abs(across) > OFFSET:
        return
    if right - left > 0.001:
        return start + left, start + right


def spans(trace, refs, ways):
    # Topology.split copies every parent way to each child. A way id alone
    # is insufficient even when it is the only id on the link.
    intervals = []
    for ref in refs:
        if ref not in ways:
            continue
        kind, coords, _ = ways[ref]
        for a, b in pairwise(coords):
            for segment in trace:
                pair = overlap(segment, a, b)
                if pair:
                    intervals.append((*pair, kind, ref))
    merged = []
    for left, right, kind, ref in sorted(intervals):
        if merged and merged[-1][2] == kind and left - merged[-1][1] <= JOIN:
            merged[-1][1] = max(merged[-1][1], right)
            merged[-1][3].add(ref)
        else:
            merged.append([left, right, kind, {ref}])
    return merged


def clip(trace, begin, end):
    points = []
    for start, x, y, ux, uy, length in trace:
        if start >= end:
            break
        if start + length <= begin:
            continue
        if not points:
            t = max(0, begin - start)
            points.append(ll((x + ux * t, y + uy * t)))
        t = min(length, end - start)
        p = ll((x + ux * t, y + uy * t))
        if p != points[-1]:
            points.append(p)
    return points


def validate(links, ways, output):
    """Check serialized vertices and samples every block against the cited tracks."""
    tracks = {ref: sh.LineString(points) for ref, (_, points, _) in ways.items()}
    routes = [sh.LineString(list(map(xy, link["trace"]))) for link in links]
    paths, cited, planned = [], [], []
    for i, kind, coords in output:
        paths.append(sh.LineString(list(map(xy, coords))))
        planned.append(routes[i])
        cited.append(
            sh.MultiLineString([tracks[w] for w in links[i]["ways"] if w in tracks and ways[w][0] == kind])
        )
    coords, ids = sh.get_coordinates(sh.segmentize(paths, 1), return_index=True)
    points = sh.points(coords)
    route_error = sh.distance(points, np.asarray(planned)[ids])
    tagged_error = sh.distance(points, np.asarray(cited)[ids])
    if not (route_error.max() < 0.001 and tagged_error.max() <= OFFSET + JOIN):
        raise ValueError("Structure span leaves the trace or its tagged rail")
    return {
        "samplesAtMostOneBlockApart": len(points),
        "maxDistanceToTraceBlocks": round(float(route_error.max()), 6),
        "maxDistanceToCitedStructureBlocks": round(float(tagged_error.max()), 4),
        "p95DistanceToCitedStructureBlocks": round(float(np.percentile(tagged_error, 95)), 4),
    }


def extract(net):
    needed = {ref for link in net["links"] for ref in link["ways"]}
    ways, hashes = read_sources(needed)
    output, used = [], set()
    stats = defaultdict(Counter)
    candidates = defaultdict(list)
    for i, link in enumerate(net["links"]):
        if not any(ref in ways for ref in link["ways"]):
            continue
        trace = list(segments(map(xy, link["trace"])))
        a, b = (net["stations"][link[k]] for k in ("a", "b"))
        country = "-".join(sorted({a["country"], b["country"]}))
        total = trace[-1][0] + trace[-1][-1]
        previous = 0
        for left, right, kind, refs in spans(trace, link["ways"], ways):
            if left < previous - 0.001:
                raise ValueError(f"Overlapping structure types on link {i}")
            previous = right
            coords = clip(trace, left, right)
            if len(coords) < 2:
                continue
            output.append([i, kind, coords])
            used.update(refs)
            extent = right - left
            stats[country][KINDS[kind]] += 1
            stats[country][KINDS[kind] + "Blocks"] += extent
            if a["ref"] and b["ref"] and min(left, total - right) > 25 and extent >= 40:
                straight = math.dist(xy(coords[0]), xy(coords[-1])) / extent
                axis = max(abs(u - v) for u, v in zip(xy(coords[0]), xy(coords[-1]))) / extent
                candidates[kind].append(
                    {
                        "index": i,
                        "country": country,
                        "stations": [a["name"], b["name"]],
                        "names": sorted({ways[ref][2] for ref in refs if ways[ref][2]}),
                        "refs": sorted(refs),
                        "blocks": round(extent, 2),
                        "ends": [coords[0], coords[-1]],
                        "clearances": [round(left, 2), round(total - right, 2)],
                        "straight": round(straight, 5),
                        "axis": round(axis, 5),
                    }
                )
    # Include examples with source labels, useful clearances to both stations,
    # and nearly straight alignment. Avoid selecting by unstable link indices.
    best = {}
    for kind, rows in candidates.items():
        picks = []
        for row in sorted(rows, key=lambda r: -r["axis"]):
            if kind == 1 and not (100 <= row["blocks"] <= 300):
                continue
            if kind == 2 and row["blocks"] < 70:
                continue
            if row["names"] and sum(r["country"] == row["country"] for r in picks) < 3:
                picks.append(row)
        best[KINDS[kind]] = picks
    report = {
        "networkRevision": net["revision"],
        "source": "© OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
        "scope": "Plan traces at 1:10, before station offsets or terrain fitting. Multiple spans may share a link.",
        "matching": {
            "policy": "Require a cited active rail or narrow gauge way, tunnel=yes or an explicit bridge type.",
            "maxLateralBlocks": OFFSET,
            "minimumAbsoluteCosine": ALIGNMENT,
            "maxJoinGapBlocks": JOIN,
        },
        "sourceSHA256": hashes,
        "networkLinks": len(net["links"]),
        "allCitedWaysPresent": len(needed),
        "linksWithStructures": len({i for i, _, _ in output}),
        "citedStructureWays": Counter(KINDS[k] for k, _, _ in ways.values()),
        "matchedStructureWays": Counter(KINDS[ways[ref][0]] for ref in sorted(used)),
        "unmatched": sorted(set(ways) - used),
        "spans": Counter(KINDS[k] for _, k, _ in output),
        "byLinkCountry": {
            k: {key: round(value, 2) for key, value in row.items()} for k, row in stats.items()
        },
        "validation": validate(net["links"], ways, output),
        "testSites": best,
    }
    return output, report


if __name__ == "__main__":
    output, report = extract(json.loads(PLAN.read_bytes()))
    target = HERE / "data"
    target.mkdir(exist_ok=True)
    encoded = json.dumps(output, separators=(",", ":")).encode()
    report["structuresSHA256"] = hashlib.sha256(encoded).hexdigest()
    structures = target / "structures.json"
    if not structures.exists() or structures.read_bytes() != encoded:
        structures.write_bytes(encoded)
    (target / "structures-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(report["spans"], report["matchedStructureWays"], report["citedStructureWays"])
