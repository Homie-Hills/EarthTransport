"""Geometry checks independent of the route compiler. Distances use 1:10 game blocks."""

import json
import math
from collections import Counter, defaultdict

import numpy as np
import shapely as sh
from scipy.spatial import cKDTree
from shapely.geometry import shape

EXTRACTS = {"PL": "PL", "CZ": "CZ", "SK": "SK", "SN": "DE", "BB": "DE"}
SCALE = np.array([11133.1555555556, -11132.6222222222])


def xy(point):
    return point[0] * SCALE[0], point[1] * SCALE[1]


def named(site):
    return site["kind"] not in ("loop", "border")


def stats(values):
    if not len(values):
        return {"samples": 0}
    return {
        "samples": len(values),
        "median": round(float(np.median(values)), 2),
        "p95": round(float(np.percentile(values, 95)), 2),
        "max": round(float(np.max(values)), 2),
    }


def lines(points):
    return sh.LineString(np.asarray(points) * SCALE)


def centre(coords):
    if len(coords) == 1:
        return coords[0]
    return sh.LineString(coords).centroid.coords[0]


def usable(tags):
    return "end_date" not in tags and not any(
        tags.get(t) == "yes" for t in ("abandoned", "disused", "demolished", "construction", "closed")
    )


def extract(path, key, ways, stops, issues, mapped):
    raw = json.loads(path.read_bytes())
    country = EXTRACTS[key]
    polys = raw.get("polygons", {})
    border = polys.get("DE-" + key if country == "DE" and key != "DE" else country) or raw.get("boundary")
    if not border and len(polys) == 1:
        border = next(iter(polys.values()))
    if border:
        area = shape(border)
        if key == "BB" and "DE-BE" in polys:
            area = area.union(shape(polys["DE-BE"]))
        sh.prepare(area)
    else:
        area = None
        issues.add("no clip polygon, using extract extent", key, warning=True)
    for ref, tags, geom in raw.get("areas", []):
        raw["rows"].append((ref, tags, [shape(geom).centroid.coords[0]]))
    for ref, tags, coords in raw["rows"]:
        kind = tags.get("railway")
        if kind in ("rail", "narrow_gauge") and len(coords) > 1:
            if "crane" in (tags.get("usage"), tags.get("service")) or not usable(tags):
                continue
            usage = None if tags.get("service") else tags.get("usage")
            if ref not in ways:
                ways[ref] = (key, usage, tags.get("gauge", "unknown"), lines(coords))
            # A shared international way contributes distance on both sides of
            # the boundary, but has a single geometry in the nearest-rail index.
            if usage in ("main", "branch"):
                mapped[key, usage].append(ways[ref][3])
        elif kind in ("station", "yard", "halt", "stop") and tags.get("name") and coords:
            urban = ("subway", "light_rail", "monorail", "tram")
            if not usable(tags) or tags.get("disused:railway") == kind or tags.get("station") in urban:
                continue
            if kind == "stop" and tags.get("train") != "yes" and any(tags.get(k) == "yes" for k in urban):
                continue
            point = centre(coords)
            if area is None or sh.intersects_xy(area, *point):
                stops[country, ref] = tags["name"], kind, point
    return area, raw.get("meta", {})


def forward(added, sites, ways, missing, issues, available):
    if not added:
        return {"checkedLinks": 0, "uncheckedLinks": 0, "byCountry": {}, "gaugeByLink": {}}
    # Split long ways into short pieces to limit overlap of their bounding boxes.
    pieces = []
    for _, _, _, line in ways.values():
        if len(line.coords) <= 32:
            pieces.append(line)
        else:
            coords = np.asarray(line.coords)
            pieces.extend(sh.LineString(coords[i : i + 33]) for i in range(0, len(coords) - 1, 32))
    index = sh.STRtree(pieces)
    traces, sections = [], []
    gauges = Counter()
    for link in added:
        a, b = (sites[link[p]] for p in ("a", "b"))
        name = f"{a['uid']} to {b['uid']}"
        countries = {a["country"], b["country"]}
        if not countries & available:
            continue
        absent = {ref for ref in link.get("ways", []) if ref not in ways}
        if absent:
            issues.add(
                "uncorroborated way references", f"{name}: {sorted(absent)[:5]}", len(absent), warning=True
            )
        gauge = {ways[ref][2] for ref in link.get("ways", []) if ref in ways} - {"unknown"}
        gauges["/".join(sorted(gauge)) or "unknown"] += 1
        if len(gauge) > 1:
            issues.add("multiple gauges cited", f"{name}: {sorted(gauge)}", warning=True)
        traces.append(lines(link["trace"]))
        sections.append((name, "-".join(sorted(countries)), bool(countries & missing)))
    result = defaultdict(list)
    for start in range(0, len(traces), 128):
        # Include all original vertices and endpoints. The longest interval is five blocks.
        batch = sh.segmentize(traces[start : start + 128], 5)
        coords, ids = sh.get_coordinates(batch, return_index=True)
        rows, distances = index.query_nearest(sh.points(coords), return_distance=True, all_matches=False)
        d = np.empty(len(coords))
        d[rows[0]] = distances
        for i, samples in enumerate(np.split(d, np.flatnonzero(np.diff(ids)) + 1)):
            name, pair, uncertain = sections[start + i]
            result[pair].append(samples)
            worst = float(samples.max())
            if worst > 10:
                issues.add("trace >10 blocks from any rail", f"{name}: {worst:.2f}", worst, warning=uncertain)
    return {
        "byCountry": {pair: {"links": len(v), **stats(np.concatenate(v))} for pair, v in result.items()},
        "checkedLinks": len(traces),
        "uncheckedLinks": len(added) - len(traces),
        "gaugeByLink": gauges,
    }


def reverse(grouped, areas, traces):
    """Length-weighted main and branch coverage within 20 blocks. Exclude service track."""
    totals = defaultdict(lambda: [0.0, 0.0])
    for (region, usage), tracks in grouped.items():
        for start in range(0, len(tracks), 512):
            # Midpoint sampling, at most ten blocks per segment. Never join adjacent ways.
            batch = sh.segmentize(tracks[start : start + 512], 10)
            coords, ids = sh.get_coordinates(batch, return_index=True)
            within = np.diff(ids) == 0
            mid = ((coords[1:] + coords[:-1]) / 2)[within]
            delta = np.diff(coords, axis=0)[within] / SCALE
            geo = mid / SCALE
            keep = sh.intersects_xy(areas[region], *geo.T) if areas[region] is not None else slice(None)
            mid, delta, geo = mid[keep], delta[keep], geo[keep]
            if not len(mid):
                continue
            # Approximate ground kilometres. Parallel rails are separate mapped track.
            km = 111.32 * np.hypot(delta[:, 0] * np.cos(np.radians(geo[:, 1])), delta[:, 1])
            idx, _ = traces.query(sh.points(mid), predicate="dwithin", distance=20)
            values = totals[region + "/" + usage]
            values[0] += float(km.sum())
            values[1] += float(km[np.unique(idx)].sum())
    return {
        region: {"mappedKm": round(total, 2), "within20BlocksPct": round(100 * near / total, 2)}
        for region, (total, near) in totals.items()
        if total > 0
    }


def site_audit(sites, first, stops, traces, missing, issues):
    found, result, omitted = set(), {}, []
    offsets, declared = defaultdict(list), defaultdict(list)
    for country in sorted(set(EXTRACTS.values())):
        local = [s for s in sites if s["country"] == country and named(s)]
        by_name = defaultdict(list)
        for s in local:
            found.add((country, s.get("ref")))
            for name in (s["name"], *s.get("aliases", [])):
                by_name[name].append(s)
        positions = cKDTree([xy(s["coord"]) for s in local]) if local else None
        counts = Counter()
        for (tag, ref), (name, kind, coord) in stops.items():
            if tag != country:
                continue
            counts["rawNamedObjects"] += 1
            if (tag, ref) in found:
                counts["sameRef"] += 1
                continue
            if any(math.dist(xy(s["coord"]), xy(coord)) <= 200 for s in by_name[name]):
                counts["nearbyNameOrAlias"] += 1
                continue
            counts["unmatched"] += 1
            nearest = round(float(positions.query(xy(coord))[0]), 2) if positions else None
            point = sh.Point(xy(coord))
            distance = (
                round(point.distance(traces.geometries[traces.nearest(point)]), 2) if len(traces) else None
            )
            if distance is not None and distance <= 20:
                counts["unmatchedWithin20BlocksOfTrace"] += 1
            omitted.append((country, ref, name, kind, *coord, nearest, distance))
        if counts:
            result[country] = counts
    for s in sites[first:]:
        if not named(s):
            continue
        country, ref = s["country"], s.get("ref")
        if (country, ref) not in stops:
            issues.add("unmatched new station reference", s["uid"], warning=country in missing)
            continue
        name, kind, coord = stops[country, ref]
        if kind != s["kind"]:
            issues.add("station kind differs from source", f"{s['uid']}: {kind} vs {s['kind']}")
        if name not in (s["name"], *s.get("aliases", [])):
            issues.add("source name absent from aliases", f"{s['uid']}: {name}", warning=True)
        declared[country].append(math.dist(xy(coord), xy(s["coord"])))
        offsets[country].append(math.dist(xy(coord), xy(s["build"])))
        if declared[country][-1] > 1:
            issues.add(
                "station source-coordinate discrepancy",
                f"{s['uid']}: {declared[country][-1]:.2f}",
                declared[country][-1],
            )
        if offsets[country][-1] > 25:
            issues.add(
                "planned station shift >25 blocks",
                f"{s['uid']}: {offsets[country][-1]:.2f}",
                offsets[country][-1],
                warning=True,
            )
    return {
        "coverage": result,
        "sourceOffsetBlocks": {k: stats(v) for k, v in declared.items()},
        "buildOffsetBlocks": {k: stats(v) for k, v in offsets.items()},
    }, omitted


def audit_sources(cache, old, doc, added, issues, partial):
    areas, metadata, ways, stops, missing = {}, {}, {}, {}, set()
    mapped = defaultdict(list)
    for key, country in EXTRACTS.items():
        path = cache / (key + ".json")
        if not path.is_file():
            issues.add("missing extract", key, warning=partial)
            missing.add(country)
            continue
        areas[key], metadata[key] = extract(path, key, ways, stops, issues, mapped)
    report = {"metadata": metadata, "railWays": len(ways)}
    if not ways:
        if metadata:
            issues.add("no mapped rail", list(metadata))
        report["uncheckedLinks"] = len(added)
        return report, []
    sites = doc["stations"]
    report["traceToRailBlocks"] = forward(added, sites, ways, missing, issues, {EXTRACTS[k] for k in areas})
    traces = sh.STRtree([lines(e["trace"]) for e in old["links"] + added])
    report["mappedTrackCoverage"] = reverse(mapped, areas, traces)
    report["stations"], omitted = site_audit(sites, len(old["stations"]), stops, traces, missing, issues)
    return report, omitted
