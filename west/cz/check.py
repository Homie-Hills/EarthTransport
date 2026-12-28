"""Standalone Czech dry run against cached source data, before cross-border joins.

Run python -B west/cz/check.py [--output west/cz/summary.json] in BuildLV.
No country intermediates, published network or server files are modified.
"""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import networkx as nx
import shapely as sh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / sub) for sub in ("west", "central/tests", "central")]
import layout
import rail
import rail_sources as sources
import topology
from catalog import Findings
from cz.normalize import GROUPS, restore_branch
from extract import CACHE, load


def check_graph(graph, sites, omissions, data, issues):
    refs = {site["ref"]: key for key, site in sites.items()}
    groups = sorted(nx.connected_components(graph), key=len, reverse=True)
    main = groups[0]
    merged = {(ref, reason) for ref, _, reason in omissions}
    for preferred, aliases in GROUPS.items():
        if refs.get(preferred) not in main:
            issues.add("disconnected parent station", preferred)
        for alias in aliases:
            if alias in refs or (alias, "same platform as " + preferred) not in merged:
                issues.add("platform not merged", alias)

    # A missing local approach can be hidden by a long diversion through a different line.
    expected = {
        "n305100358": ("n308990372", "n322117751", "n305100536"),  # Častolovice
        "n3325029085": ("n3325196997", "n3325029088", "n2398303487", "n3320811572"),  # Brno
        "n5062517821": ("n5434390243", "n24692907", "n5646260933"),  # Děčín
        "n1848593369": ("n1795611260", "n9187086"),  # Pardubice-Opočínek
        "n5646282699": ("n9187086", "n268273448"),  # Both Valy halts
        "n13119649075": ("n987655768", "n987655731"),  # Choltice
        "n1259454566": ("n1259454386",),  # Praha-Čakovice
    }
    for start, ends in expected.items():
        for end in ends:
            if not graph.has_edge(refs.get(start), refs.get(end)):
                issues.add("missing direct approach", [start, end])

    gauges = {ref: tags.get("gauge") for ref, tags, _ in data["rows"]}
    separate = []
    for group in groups[1:]:
        if len(group) == 1:
            continue
        measured = {
            gauges[way]
            for _, _, edge in graph.subgraph(group).edges(data=True)
            for way in edge["ways"]
            if way
        }
        names = sorted(sites[k]["name"] for k in group)
        if measured != {"600"}:
            issues.add("unexpected separate railway", names)
        separate.append({"gauge": sorted(map(str, measured)), "names": names})
    crossings = {}
    for pair in ("PLCZ", "CZSK", "CZDE"):
        path = CACHE / (pair + ".json")
        if not path.is_file():
            continue
        paths = json.loads(path.read_bytes())
        crossings[pair] = len(paths)
        for item in paths:
            ref = item["src" if pair.startswith("CZ") else "dst"]
            if ref not in refs:
                issues.add("missing crossing endpoint", [pair, ref])
    return {
        "sites": len(sites),
        "links": graph.size(),
        "largestComponent": len(main),
        "separate": separate,
        "isolated": sorted(sites[k]["name"] for k in nx.isolates(graph)),
        "availableFrontiersChecked": crossings,
        "noNearbyRail": sorted({name for _, name, reason in omissions if reason == "no nearby rail"}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    issues = Findings()
    source = CACHE / "CZ.json"
    data, area = load("CZ")
    graph, sites, omissions, _ = rail.rail_graph(data, area, "CZ", [])
    restore_branch(data, graph, sites)
    result = {
        "scope": "Czech national plan before border links and international layout",
        "sourceSHA256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "nationalGraph": check_graph(graph, sites, omissions, data, issues),
    }
    del data
    for key in list(nx.isolates(graph)):
        graph.remove_node(key)
        del sites[key]
    topology.forks(graph, sites)
    segments = topology.split(graph, sites)
    for key, site in sites.items():
        site["uid"] = "CZ/" + (site["ref"] or str(key))
    links = layout.place(sites, segments, [])
    stations = list(sites.values())
    ids = {s["uid"]: i for i, s in enumerate(stations)}
    indexed = [dict(e, a=ids[e["a"]], b=ids[e["b"]]) for e in links]
    placed = nx.Graph((e["a"], e["b"]) for e in indexed)
    if (
        len(placed) != len(stations)
        or placed.size() != len(indexed)
        or nx.number_connected_components(placed) != nx.number_connected_components(graph)
    ):
        issues.add("layout changed graph connectivity", [len(placed), placed.size()])
    result["placedSites"] = len(stations)
    # Compare the plan to unmodified source records independently of name normalization.
    ways, stops, mapped = {}, {}, defaultdict(list)
    area, _ = sources.extract(source, "CZ", ways, stops, issues, mapped)
    traces = sh.STRtree([sources.lines(e["trace"]) for e in links])
    result["traceToRailBlocks"] = sources.forward(indexed, stations, ways, set(), issues, {"CZ"})
    result["mappedTrackCoverage"] = sources.reverse(mapped, {"CZ": area}, traces)
    result["stations"], _ = sources.site_audit(stations, 0, stops, traces, set(), issues)
    result["findings"] = issues.summary()
    report = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(report, encoding="utf8")
    else:
        print(report)
    return int(issues.failed())


if __name__ == "__main__":
    raise SystemExit(main())
