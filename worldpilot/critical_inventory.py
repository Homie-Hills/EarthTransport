"""Offline screen of international cut edges with mapped rail structures at Earth 1:10.

Run python -B worldpilot/critical_inventory.py. Requires the merged Auto catalogue
and the frozen fit.json, fit-summary.json and fit-connectivity.json reports.
"""

import hashlib
import json
from collections import Counter, defaultdict
from math import dist
from pathlib import Path

import networkx as nx
import shapely as sh

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
AUTO = ROOT / ".work/auto"
KINDS = {1: "tunnel", 2: "bridge", 3: "viaduct"}


def read(path):
    return json.loads(path.read_bytes())


def project(ll):
    x, y = ll
    return (16384 + (x + 169.25) * 4007936 / 360, 1001984 - y * 1001936 / 90)


def nominal_portal(site, ports, axis, sign):
    """Mirror LatviaPlan, precision/Yards and StationLayout before the native terrain survey."""
    center = tuple(round(t) for t in project(site["build"]))
    assert (axis, sign) in ports
    delta = [0, 0]
    if len(ports) == 4:
        # StationLayout.ForPlan("kreuzung", length=0, curves=west=1, depot=0), standard gauge.
        assert site["compact"] and not site.get("micro")
        delta = (104, sign * 64) if axis else (-64 if sign < 0 else 152, 0)
    elif site.get("micro"):
        main = int(site["vertical"])
        if axis == main:
            branching = sign in (site["northArm"], site["southArm"])
            delta[axis] = sign * (40 if branching else 24)
        else:
            arm = site["northArm" if (sign < 0) != bool(main) else "southArm"]
            assert arm in (-1, 1)
            delta[axis] = sign * 30
            delta[main] = arm * (37 if (main, arm) in ports else 45)
    else:
        # Only straight two-exit loop sites become native halts at 1:10.
        assert all(k == axis for k, s in ports)
        delta[axis] = sign * (24 if len(ports) == 2 and site["kind"] == "loop" else 36)
    return tuple(c + d + 0.5 for c, d in zip(center, delta))


def forward_window(a, b, axis, lead):
    start, stop = a[axis] + lead, b[axis] - lead
    if start >= stop:
        return sh.Polygon()
    return sh.box(0, start, 4100000, stop) if axis else sh.box(start, 0, stop, 2100000)


def inspect_spans(mapped, a, b, axis, guide):
    normal, flex = [forward_window(a, b, axis, lead) for lead in (24, 8)]
    chord = sh.LineString([a, b])
    corridor = guide.buffer(0.5)

    def longest(line, window):
        return max((g.length for g in sh.get_parts(line.intersection(window))), default=0)

    for k, coords in mapped:
        span = sh.LineString(list(map(project, coords)))
        midpoint = span.interpolate(0.5, normalized=True)
        threshold = 8 if k == 1 else 5
        assert span.length > 0 and sh.covered_by(span, corridor)
        regular, short = longest(span, normal), longest(span, flex)
        yield {
            "type": KINDS[k],
            "length": round(span.length, 2),
            "usable": span.length >= threshold,
            "fitTarget": span.length >= 8,
            "fitInside24": regular >= 8,
            "inside24": round(regular, 2),
            "inside8": round(short, 2),
            "space": (
                "tiny"
                if span.length < threshold
                else "default"
                if regular >= threshold
                else "shortLead"
                if short >= threshold
                else "outside"
            ),
            "midpointFromChord": round(chord.distance(midpoint), 2),
            "endpointDistances": [round(span.distance(sh.Point(pt)), 2) for pt in (a, b)],
        }


def assess(guide, axis, a, b, spans):
    direct = dist(a, b)
    gap = b[axis] - a[axis]
    margin = gap - 48 - (32 if axis else 16)  # RoutePlanner.PlanOne East and South checks
    free = direct <= 650 and dist((a[axis] + 8, a[1 - axis]), (b[axis] - 8, b[1 - axis])) >= 16
    offsets = [guide.distance(sh.Point(pt)) for pt in (a, b)]
    candidates = [s for s in spans if s["usable"]]
    interior = [s for s in candidates if s["space"] == "default"]
    target = [s for s in interior if s["fitInside24"]]
    flags = []
    if not candidates:
        flags.append("tinyOnly")
    elif not any(s["fitTarget"] for s in candidates):
        flags.append("onlyShortDecks")
    if margin < 0:
        flags.append("directionalLeadConflict")
    if len(interior) < len(candidates):
        flags.append("someOutsideLeads")
    if max(offsets) > 36:
        flags.append("portalOffset")
    if candidates and min(s["midpointFromChord"] for s in (target or interior or candidates)) > 36:
        flags.append("detour")
    if direct > 650:
        flags.append("outsideFreeRange")
    if max(direct, guide.length) > 400:
        flags.append("long")
    # These are review bands. The actual search uses square masks, widened at each portal.
    risk = (
        "tinyOnly"
        if not candidates
        else "constrained"
        if margin < 0 or not interior
        else "offset"
        if "portalOffset" in flags or "detour" in flags
        else "clear"
    )
    return {
        "portalXZ": [a, b],
        "portalDistance": round(direct, 2),
        "portalGuideOffsets": [round(x, 2) for x in offsets],
        "defaultLeadMargin": margin,
        "freeLeadCheck": free,
        "risk": risk,
        "flags": flags,
        "shortTarget": bool(target) and "long" not in flags and margin >= 0,
    }


def isolation(graph, sites, link):
    a, b = link["a"], link["b"]
    graph.remove_edge(a, b)
    sides = [nx.node_connected_component(graph, t) for t in (a, b)]
    graph.add_edge(a, b)
    assert not sides[0].intersection(sides[1])
    hub = sites[a]["hub"]
    (isolated,) = [s for s in sides if all(sites[t]["uid"] != hub for t in s)]
    left, right = map(len, sides)
    return {
        "hub": hub,
        "sideSites": [left, right],
        "smallerSide": min(left, right),
        "awayFromHub": len(isolated),
        "awayWithSourceRef": sum(bool(sites[t]["ref"]) for t in isolated),
        "lostSitePairs": left * right,
    }


def baseline():
    totals = read(RESULTS / "fit-summary.json")["totals"]
    checked = defaultdict(dict)
    for trial in read(RESULTS / "fit.json")["trials"]:
        assert trial["zipSHA256"].lower() == totals["zipSHA256"].lower() and not trial["problems"]
        drive = read(RESULTS / (trial["drive"] + ".json"))
        assert (
            drive["zipSHA256"].lower() == totals["zipSHA256"].lower() and drive["profile"] == trial["build"]
        )
        probes = {tuple(sorted([s["from"], s["to"]])): s for s in drive["spans"]}
        for row in trial["sections"]:
            assert (
                not row["failures"]
                and all(row["routes"])
                and row["passes"] == 2
                and row["probe"]["samples"]
            )
            pair = tuple(sorted(row["pair"]))
            probe = probes.pop(pair)
            assert len(probe["points"]) == row["probe"]["samples"]
            checked[pair][trial["seed"]] = {
                name: (p[0] + 0.5, p[2] + 0.5)
                for name, p in ((probe["from"], probe["start"]), (probe["to"], probe["end"]))
            }
        assert not probes
    return set(map(tuple, totals["testedCriticalSections"])), checked


def stats(rows):
    spans = [s for row in rows for s in row["spans"]]
    shifts = [v for row in rows for values in row["observedPortalShift"].values() for v in values]
    return {
        "sections": len(rows),
        "tested": sum(bool(row["testedSeeds"]) for row in rows),
        "observedPortals": len(shifts),
        "maxObservedShift": max(shifts, default=None),
        "guideBounds": [
            op(row["guideBounds"][i] for row in rows) for i, op in enumerate((min, min, max, max))
        ],
        "guideLengthRange": [op(r["guideBlocks"] for r in rows) for op in (min, max)],
        "usableSections": sum(bool(row["usable"]) for row in rows),
        "tinyOnly": sum(not row["usable"] for row in rows),
        "fitTargetSections": sum(any(s["fitTarget"] for s in row["spans"]) for row in rows),
        "unvisitedShortTargets": sum(not row["testedSeeds"] and row["shortTarget"] for row in rows),
        "unvisitedClearShortTargets": sum(
            not row["testedSeeds"] and row["shortTarget"] and row["risk"] == "clear" for row in rows
        ),
        "spans": len(spans),
        "usableSpans": sum(s["usable"] for s in spans),
        "types": Counter(s["type"] for s in spans),
        "usableTypes": Counter(s["type"] for s in spans if s["usable"]),
        "risks": Counter(row["risk"] for row in rows),
        "space": Counter(s["space"] for s in spans),
    }


def inventory():
    connectivity = read(RESULTS / "fit-connectivity.json")
    net = read(AUTO / "network.json")
    source = read(ROOT.parent / "west/data/network.json")
    revision = net["revision"]
    net["revision"] = source["revision"]
    encoded = json.dumps(net, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    raw = (AUTO / "structures.json").read_bytes()
    assert revision == connectivity["revision"] == "auto1-" + hashlib.sha256(encoded + raw).hexdigest()
    edges, sites = net["links"], net["stations"]
    first = len(source["links"])
    assert first == connectivity["europe"]["links"] and edges[:first] == source["links"]
    assert len({t["name"] for t in sites}) == len(sites)
    mapped = defaultdict(list)
    for index, kind, coords in json.loads(raw):
        if index >= first:
            assert kind in KINDS and index < len(edges)
            mapped[index].append((kind, coords))
    ports = defaultdict(set)
    graph = nx.Graph()
    for i, e in enumerate(edges[first:], first):
        u, v = e["a"], e["b"]
        assert not graph.has_edge(u, v) and sites[u]["hub"] == sites[v]["hub"]
        graph.add_edge(u, v, index=i)
        ports[u].add((e["ns"], 1))
        ports[v].add((e["ns"], -1))
    assert sum(map(len, ports.values())) == 2 * graph.number_of_edges()
    cuts = {graph[u][v]["index"] for u, v in nx.bridges(graph)}
    assert connectivity["international"] == {
        "components": nx.number_connected_components(graph),
        "sites": len(graph),
        "links": graph.number_of_edges(),
        "tagged": len(mapped),
        "cutEdges": len(cuts),
        "taggedCutEdges": len(cuts & mapped.keys()),
    }
    expected = connectivity["internationalCutEdgesWithSpans"]
    assert [r["index"] for r in expected] == sorted(cuts & mapped.keys()) and len(expected) == 649
    tested, evidence = baseline()
    rows = []
    for record in expected:
        i = record["index"]
        link = edges[i]
        u, v = link["a"], link["b"]
        names = [sites[t]["name"] for t in (u, v)]
        assert (
            record["stations"] == names and record["region"] == sites[u]["country"] == sites[v]["country"]
        )
        assert all(" > " not in n and "\n" not in n for n in names)
        axis = link["ns"]
        a, b = [nominal_portal(sites[t], ports[t], axis, d) for t, d in ((u, 1), (v, -1))]
        guide = sh.LineString(list(map(project, link["trace"])))
        spans = list(inspect_spans(mapped[i], a, b, axis, guide))
        key = tuple(sorted(names))
        observed = {
            seed: [round(dist(positions[n], portal), 2) for n, portal in zip(names, (a, b))]
            for seed, positions in evidence.get(key, {}).items()
        }
        rows.append(
            {
                "index": i,
                "region": record["region"],
                "request": " > ".join(names),
                "sites": [u, v],
                "sid": [sites[t]["sid"] for t in (u, v)],
                "axis": "NS" if axis else "EW",
                "testedSeeds": sorted(observed),
                "observedPortalShift": observed,
                "guideBounds": sh.LineString(link["trace"]).bounds,
                "guideBlocks": round(guide.length, 2),
                "types": sorted({s["type"] for s in spans}),
                "usable": sum(s["usable"] for s in spans),
                "tiny": sum(not s["usable"] for s in spans),
                **assess(guide, axis, a, b, spans),
                "isolation": isolation(graph, sites, link),
                "spans": spans,
            }
        )
    assert len(tested) == 14 and tested == {
        tuple(sorted(r["stations"])) for r, row in zip(expected, rows) if row["testedSeeds"]
    }
    assert len({r["request"] for r in rows}) == len(rows)
    for rank, row in enumerate(
        sorted(
            rows,
            key=lambda r: (
                bool(r["testedSeeds"]),
                not r["shortTarget"],
                ("clear", "offset", "constrained", "tinyOnly").index(r["risk"]),
                -r["isolation"]["lostSitePairs"],
                r["index"],
            ),
        ),
        1,
    ):
        row["priority"] = rank
    regions = sorted({r["region"] for r in rows})
    return {
        "revision": revision,
        "international": connectivity["international"],
        "totals": stats(rows),
        "unvisited": stats([r for r in rows if not r["testedSeeds"]]),
        "regions": {k: stats([r for r in rows if r["region"] == k]) for k in regions},
        "notes": [
            "Indices are zero-based in the merged 1:10 catalogue. Requests preserve link a to b order.",
            "guideBounds lists west, south, east, north in geographic degrees. All distances are in projected game blocks.",
            "testedSeeds covers the frozen AutoFit L/M/N drives. Unvisited means outside those 14 critical pairs.",
            "Usable means at least 8 projected blocks for a tunnel or 5 for a deck. Fit targets require at least 8.",
            "Portal XZ estimates use standard layouts, micro turnouts and the compact crossing before terrain survey.",
            "observedPortalShift measures distance from each predicted portal to a saved endpoint in each archived seed. Positions vary by survey.",
            "defaultLeadMargin subtracts two 24-block leads and the east/south minimum of 16/32 from the axial portal gap.",
            "freeLeadCheck tests the 650-block limit and 16-block separation after two 8-block leads.",
            "inside24 and inside8 measure the longest mapped piece between the respective lead ends along the assigned axis.",
            "Portal offset and detour screen departures over 36 blocks from guide or portal chord. These are review flags.",
            "The planner widens corridor ends and can bend away from the chord. Terrain, claims, water, grades and actual construction remain untested by this screen.",
            "shortTarget requires guide and portal distance at most 400, nonnegative default lead margin and an 8-block interior span.",
            "Removing only this edge separates the listed a/b site counts. lostSitePairs counts unordered pairs. Sites include synthetic loops.",
            "Priority ranks unvisited, then short targets, then clear, offset, constrained and tiny-only, then most disconnected pairs and index.",
        ],
        "sections": rows,
    }


if __name__ == "__main__":
    doc = inventory()
    (RESULTS / "critical-inventory.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(doc["totals"]))
