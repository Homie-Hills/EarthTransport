"""Independent offline checks on the Central Europe plan. Run with BuildLV Python.

    python -B central/tests/catalog.py [cache] [--partial] [--output report.json] [--omissions missing.csv]

Partial mode permits unfinished regions and missing extracts. It still checks the
existing graph and available sources. No files are written unless requested.
"""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
from rail_sources import EXTRACTS, audit_sources, named, xy
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "europe/data/network.json"
REVISION = "0306b39feca779ae5507d2d1a6f1aad929d8ce77ab2058854bdf988f86ff6b35"


class Findings:
    """Keep counts of every failure and a bounded list of the largest per category."""

    def __init__(self):
        self.counts = Counter()
        self.examples = defaultdict(list)

    def add(self, category, detail, score=0, *, warning=False):
        key = ("warning" if warning else "error", category)
        self.counts[key] += 1
        top = self.examples[key]
        top.append((float(score), str(detail)))
        top.sort(reverse=True)
        del top[10:]

    def summary(self):
        return [
            {
                "severity": level,
                "issue": name,
                "count": self.counts[key],
                "examples": [detail for _, detail in self.examples[key]],
            }
            for key in sorted(self.counts, key=lambda k: (k[0], -self.counts[k], k[1]))
            for level, name in [key]
        ]

    def failed(self):
        return any(level == "error" for level, _ in self.counts)


def read_network(path, issues):
    doc = json.loads(path.read_bytes())
    content = {k: v for k, v in doc.items() if k != "revision"}
    raw = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    if digest != doc.get("revision"):
        issues.add("revision mismatch", f"{path} expected {digest}")
    if path.resolve() == BASE.resolve() and digest != REVISION:
        issues.add("0.8 baseline changed", digest)
    return doc


def valid(point):
    return (
        isinstance(point, (list, tuple))
        and len(point) == 2
        and all(isinstance(n, (float, int)) for n in point)
        and -180 < point[0] < 180
        and -90 < point[1] < 90
    )


def graph_audit(old, doc, issues, partial=False):
    sites, fields = doc["stations"], doc["airports"]
    n = len(old["stations"])
    for kind in ("stations", "airports"):
        for i, previous in enumerate(old[kind]):
            if i >= len(doc[kind]) or previous != doc[kind][i]:
                issues.add("changed or missing baseline " + kind, previous["uid"])
    if old["prime"] != doc["prime"]:
        issues.add("changed priming order", doc["prime"])
    old_links = {(e["a"], e["b"]): e for e in old["links"]}
    for label, keys in [
        ("UID", [s["uid"] for s in sites + fields]),
        ("station ID", [s["sid"] for s in sites]),
        ("station name", [s["name"] for s in sites]),
        ("station reference", [s["ref"] for s in sites if named(s) and s.get("ref")]),
        ("airfield ID", [f["sid"] for f in fields]),
        ("airfield cell", [tuple(f["cell"]) for f in fields]),
        ("airport code", [f["code"].casefold() for f in fields]),
    ]:
        for key, count in Counter(keys).items():
            if count > 1:
                issues.add("duplicate " + label, key, count)
    for t in sites + fields:
        if t["country"] not in doc["countries"] or not t["uid"].startswith(t["country"] + "/"):
            issues.add("invalid country", t["uid"])
        if not valid(t["coord"]) or not valid(t["build"]):
            issues.add("invalid coordinates", t["uid"])
        if not 0 < t["sid"] < 2**31:
            issues.add("invalid native ID", t["uid"])
    positions = np.array([xy(s["build"]) if valid(s["build"]) else (0, 0) for s in sites])
    spacing = None
    if len(sites) > 1:
        tree = cKDTree(positions)
        if n < len(sites):
            spacing = round(float(tree.query(positions[n:], k=2)[0][:, 1].min()), 2)
        for a, b in tree.query_pairs(80):
            issues.add("overlapping station centres", f"{sites[a]['uid']} / {sites[b]['uid']}")
    graph = nx.Graph()
    graph.add_nodes_from(range(len(sites)))
    ports = set()
    additions = []
    borders = defaultdict(list)
    for number, link in enumerate(doc["links"]):
        a, b, ns = link["a"], link["b"], link["ns"]
        if not (0 <= a < len(sites) and 0 <= b < len(sites)) or a == b or ns not in (0, 1):
            issues.add("invalid link", f"#{number} {a} to {b} ns={ns}")
            continue
        s, t = sites[a], sites[b]
        name = f"{s['uid']} to {t['uid']}"
        if graph.has_edge(a, b):
            issues.add("duplicate link", name)
        graph.add_edge(a, b)
        for port in ((a, ns, 1), (b, ns, -1)):
            if port in ports:
                issues.add("occupied exit", name)
            ports.add(port)
        delta = positions[b, ns] - positions[a, ns]
        if delta <= 130:
            issues.add("exit clearance <=130 blocks", f"{name}: {delta:.2f}", -delta)
        previous = old_links.pop((a, b), None)
        if previous:
            if previous != link:
                issues.add("changed baseline link", name)
            continue
        if max(a, b) < n:
            issues.add("extra link between inherited stations", name)
        if s["country"] != t["country"]:
            borders["-".join(sorted((s["country"], t["country"])))].append((a, b))
        trace = link.get("trace", [])
        if len(trace) < 2 or not all(map(valid, trace)) or not any(p != trace[0] for p in trace):
            issues.add("invalid trace", name)
            continue
        if not link.get("ways"):
            issues.add("missing way references", name)
        for station, end in ((s, trace[0]), (t, trace[-1])):
            if valid(station["coord"]):
                distance = math.dist(xy(station["coord"]), xy(end))
                if distance > 25:
                    issues.add(
                        "endpoint offset >25 blocks",
                        f"{name}: {distance:.1f}",
                        distance,
                        warning=distance <= 130,
                    )
        additions.append(link)
    for a, b in old_links:
        issues.add("missing baseline link", f"{old['stations'][a]['uid']} to {old['stations'][b]['uid']}")

    groups = []
    mainland = set()
    hub = max(Counter(s["hub"] for s in old["stations"]).items(), key=lambda x: x[1])[0]
    for component in nx.connected_components(graph):
        ids = {sites[i]["uid"] for i in component}
        labels = Counter(sites[i]["hub"] for i in component)
        if len(labels) != 1 or not set(labels) <= ids:
            issues.add("inconsistent or unreachable hub", f"{min(ids)}: {dict(labels)}", len(ids))
        if hub in ids:
            mainland = component
        elif any(i >= n for i in component):
            issues.add(
                "new sites outside main component", f"{min(ids)}: {len(ids)} sites", len(ids), warning=True
            )
        if len(component) == 1:
            issues.add("isolated site", min(ids))
        groups.append(
            {
                "hubs": dict(labels),
                "sites": len(component),
                "named": Counter(sites[i]["country"] for i in component if named(sites[i])),
            }
        )
    for pair, edges in borders.items():
        for a, b in edges:
            if a not in mainland:
                issues.add(
                    "border unreachable from main hub", f"{pair}: {sites[a]['uid']} to {sites[b]['uid']}"
                )
    added = Counter(t["country"] for t in sites[n:] if named(t))
    reachable = Counter(sites[i]["country"] for i in mainland if i >= n and named(sites[i]))
    if not partial:
        for country in set(EXTRACTS.values()):
            if not reachable[country]:
                issues.add("no new named sites reachable", country)
            if country != "PL" and not borders.get("-".join(sorted(("PL", country)))):
                issues.add("missing direct Polish crossing", country)
    result = {
        "stations": len(sites),
        "airports": len(fields),
        "links": graph.number_of_edges(),
        "addedNamed": added,
        "reachableAddedNamed": reachable,
        "addedAirfields": Counter(t["country"] for t in fields[len(old["airports"]) :]),
        "minimumNewSpacingBlocks": spacing,
        "addedLinks": len(additions),
        "newBorders": {
            k: [{"a": sites[a]["uid"], "b": sites[b]["uid"]} for a, b in v] for k, v in borders.items()
        },
        "groups": groups,
    }
    return result, additions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cache", type=Path, nargs="?", default=Path("D:/VintageModding/EarthTransport/central")
    )
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--network", type=Path, default=ROOT / "data/network.json")
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--omissions", type=Path)
    args = parser.parse_args()
    issues = Findings()
    old = read_network(args.base, issues)
    built = args.network.is_file()
    if not built:
        issues.add("no new network, checking baseline only", args.network, warning=args.partial)
    doc = read_network(args.network, issues) if built else old
    graph, added = graph_audit(old, doc, issues, args.partial)
    sources, omissions = audit_sources(args.cache, old, doc, added, issues, args.partial)
    reasons = {}
    log = args.network.parent / "omissions.csv"
    if built and log.is_file():
        with log.open(encoding="utf-8-sig", newline="") as stream:
            reasons = {r["ref"]: r["reason"] for r in csv.DictReader(stream)}
        sources["unmatchedReasons"] = Counter(
            reasons.get(row[1], "unlisted").split(" as ")[0] for row in omissions if row[0] == "PL"
        )
    report = {
        "mode": "partial" if args.partial else "full",
        "baseline": old["revision"],
        "network": doc.get("revision") if built else None,
        "graph": graph,
        "sources": sources,
        "issues": issues.summary(),
        "errors": sum(c for (s, _), c in issues.counts.items() if s == "error"),
    }
    if args.omissions:
        with args.omissions.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                [
                    "country",
                    "ref",
                    "name",
                    "kind",
                    "lon",
                    "lat",
                    "nearestNamedBlocks",
                    "nearestTraceBlocks",
                    "compilerReason",
                ]
            )
            writer.writerows((*row, reasons.get(row[1], "")) for row in omissions)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        print(f"{report['mode']} audit: {report['errors']} errors, {len(omissions)} unmatched site records")
    else:
        print(json.dumps(report, indent=2))
    return int(issues.failed())


if __name__ == "__main__":
    raise SystemExit(main())
