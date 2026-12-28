"""Inspect Polish groups separated from the main planned railway, using local OSM snapshots."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import networkx as nx
import osmium as osm

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path("D:/VintageModding/EarthTransport/central")

# Reviewed against the full 26 December archive. Inactive ways are not retained
# in the compact extract. Never carry these observations to another snapshot.
SNAPSHOT = "d2d8fc41682cae3bdff831bb291280e6c5e4e278c1cf9d038672c6351f443d9e"
NOTES = {
    "291": (
        "Construction ways w1544560210, w202988292 and w202988291 link the active ends "
        "n3720337628 and n4235274574. Check for reopening in a later snapshot."
    ),
    "108": (
        "Line 108 includes 11 construction ways and one razed way (w313006598). "
        "Construction way w313006597 touches the main component at n563308939. "
        "A complete connection to the Uherce group remains unconfirmed."
    ),
    "254": "The full snapshot includes nine disused ways on line 254.",
    "103": "The full snapshot includes 20 disused, five abandoned and four razed ways on line 103.",
}


def groups(doc):
    graph = nx.Graph()
    for e in doc["links"]:
        graph.add_edge(e["a"], e["b"], ways=e["ways"])
    sites = doc["stations"]
    by_hub = {}
    for nodes in nx.connected_components(graph):
        (hub,) = {sites[i]["hub"] for i in nodes}
        if hub in by_hub:
            raise ValueError(f"Hub split across components: {hub}")
        stations = [sites[i] for i in sorted(nodes)]
        names = [s["name"] for s in stations if s["kind"] not in ("loop", "border")]
        edges = graph.subgraph(nodes).edges(data=True)
        refs = {
            w for i, j, e in edges if sites[i]["country"] == sites[j]["country"] == "PL" for w in e["ways"]
        }
        if refs:
            by_hub[hub] = (names, len(nodes), len(edges), refs)
    return by_hub


def active_tracks(cache, required):
    tags = {}
    owners, rail = {}, nx.Graph()
    # Use unsimplified OSM node IDs. A shared vertex is a possible connection,
    # unlike a grade-separated crossing or two close parallel lines. Allow
    # unknown gauges to avoid falsely certifying a disconnected standard line.
    pbf = cache / "PL-transport.osm.pbf"
    for obj in osm.FileProcessor(str(pbf), entities=osm.osm.WAY):
        key = "w" + str(obj.id)
        t = dict(obj.tags)
        if key in required:
            tags[key] = t
        if t.get("railway") != "rail" or "1435" not in t.get("gauge", "1435").split(";"):
            continue
        if "crane" in (t.get("usage"), t.get("service")) or "end_date" in t:
            continue
        if any(t.get(k) == "yes" for k in ("disused", "construction", "abandoned", "demolished", "closed")):
            continue
        rail.add_node(key)
        for node in obj.nodes:
            other = owners.setdefault(node.ref, key)
            if other != key:
                rail.add_edge(key, other)
    if required - tags.keys():
        raise ValueError(f"Missing Polish references: {sorted(required - tags.keys())[:10]}")
    components = {way: i for i, members in enumerate(nx.connected_components(rail)) for way in members}
    return tags, components


def labels(tags, field):
    return " | ".join(sorted({t.get(field, "unspecified") for t in tags}))


def evidence(plan, cache):
    source = json.loads((cache / "PL.json").read_bytes())["meta"]
    components = groups(plan)
    main = max(components, key=lambda h: components[h][1])
    refs = set().union(*(g[-1] for g in components.values()))
    metadata, parts = active_tracks(cache, refs)
    anchors = {parts[w] for w in components[main][-1] if w in parts}
    if not anchors:
        raise ValueError("No main Polish standard track in snapshot")
    for hub, (names, sites, links, refs) in components.items():
        if hub == main:
            continue
        tags = [metadata[w] for w in sorted(refs)]
        gauges = {int(g) for t in tags for g in t.get("gauge", "").split(";") if g.isdigit()}
        standard = 1435 in gauges
        uses = {t.get("usage") for t in tags}
        patterns = {parts[w] for w in refs if w in parts}
        connected = bool(patterns & anchors)
        if standard:
            if connected:
                label = "Review possible omitted link"
            elif uses == {"tourism"}:
                label = "Separate standard-gauge tourism line"
            else:
                label = "Review detached standard-gauge main or branch"
        elif gauges and max(gauges) < 1435:
            label = "Narrow gauge"
        else:
            label = "Review gauge"
        remarks = []
        if standard:
            remarks.append(
                "Shared active component" if connected else "No continuous active standard-gauge path"
            )
        if any("gauge" not in t for t in tags):
            remarks.append("Some way gauges are unspecified")
        if not standard and any(t.get("railway") == "rail" for t in tags):
            remarks.append("Mixed railway classes despite narrow gauge tags")
        refs_on_line = {t.get("ref") for t in tags}
        notes = [
            note for code, note in NOTES.items() if code in refs_on_line and source["sha256"] == SNAPSHOT
        ]
        yield {
            "hub": hub,
            "hubName": next(s["name"] for s in plan["stations"] if s["uid"] == hub),
            "classification": label,
            "namedCount": len(names),
            "sites": sites,
            "sections": links,
            "names": " | ".join(names),
            "gaugeMm": labels(tags, "gauge"),
            "railway": labels(tags, "railway"),
            "usage": labels(tags, "usage"),
            "lineRefs": labels(tags, "ref"),
            "operator": labels(tags, "operator"),
            "wayCount": len(refs),
            "sourceWays": " ".join(sorted(refs)),
            "review": ". ".join(remarks),
            "archiveEvidence": " ".join(notes),
            "sourceDate": source["date"],
            "revision": plan["revision"],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--output", type=Path, default=ROOT / "results/separate.csv")
    args = parser.parse_args()
    doc = json.loads((ROOT / "data/network.json").read_bytes())
    rows = sorted(
        evidence(doc, args.cache),
        key=lambda r: (not r["classification"].startswith("Review"), -r["namedCount"], r["hub"]),
    )
    with args.output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "groups,", sum(r["namedCount"] for r in rows), "named")
    print(Counter(r["classification"] for r in rows))
