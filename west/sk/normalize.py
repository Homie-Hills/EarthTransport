"""Rebuild Slovak links on separate source gauges before joining national graphs."""

import math
from collections import defaultdict

import networkx as nx
import shapely as sh
from rail import centre, rail_graph, xy

# These mapped stop_positions otherwise create dead-end copies of their parent.
PLATFORMS = {
    "Jezernica": "n272487261",  # Jazernica
    "Chľaba zástavka": "n12712878325",  # Chľaba zastávka
    "Žilina": "n6446509215",  # Žilina osobná stanica
    "Bratislava hl.st.": "n3350963359",
    "Tanečník": "w79966522",
}


def partitions(data):
    """Use distance to the track segment, independent of source vertex spacing."""
    tracks = defaultdict(list)
    stops = []
    lines = []
    labels = []
    for row in data["rows"]:
        ref, tags, points = row
        kind = tags.get("railway")
        if kind in ("rail", "narrow_gauge"):
            gauges = tags.get("gauge", "").split(";")
            for gauge in gauges:
                if gauge:
                    tracks[gauge].append(row)
                    if not tags.get("service") and len(points) >= 2:
                        labels.append(gauge)
                        lines.append(sh.LineString(points))
        elif kind in ("station", "stop", "yard", "halt") and tags.get("name"):
            stops.append(row)
    stops.extend(
        (ref, tags, [sh.geometry.shape(shape).centroid.coords[0]])
        for ref, tags, shape in data["areas"]
        if tags.get("railway") in ("station", "stop", "yard", "halt")
        and tags.get("name")
    )
    tree = sh.STRtree(lines)
    exclusions = []
    positions = {ref: xy(centre(points)) for ref, tags, points in stops}
    for ref, tags, points in stops:
        parent = PLATFORMS.get(tags["name"])
        if parent and math.dist(positions[ref], positions[parent]) < 50:
            exclusions.append([ref, tags["name"], "same platform as " + parent])
            continue
        if tags.get("station") == "funicular":
            exclusions.append([ref, tags["name"], "funicular"])
            continue
        if ref == "n475488833":
            # Chvatimech ČHZ is off the mapped 760 mm line. Do not redirect
            # this operator's station to a parallel standard-gauge approach.
            gauge = "760"
        elif tags["name"].endswith(" ŠRT"):
            gauge = "1520"
        else:
            gauge = labels[tree.nearest(sh.Point(centre(points)))]
        tracks[gauge].append((ref, tags, points))
    return tracks, exclusions


def apply(data, H, S, omissions):
    """Replace gauge-blind platform shortcuts. Preserve the central graph schema."""
    area = sh.geometry.shape(data["polygons"]["SK"])
    sh.prepare(area)
    groups, skipped = partitions(data)
    graph = nx.Graph()
    sites = {}
    for gauge, rows in sorted(groups.items()):
        g, s, om, _ = rail_graph({"rows": rows, "areas": []}, area, "SK", [])
        keys = {i: len(sites) + j for j, i in enumerate(s)}
        sites.update((keys[i], station) for i, station in s.items())
        graph.add_nodes_from(keys.values())
        for u, v, edge in g.edges(data=True):
            graph.add_edge(keys[u], keys[v], **dict(edge, start=keys[edge["start"]]))
        skipped.extend(om)
    byref = {s["ref"]: s for s in sites.values()}
    for ref, tags, _ in data["rows"]:
        if ref in ("n11926340505", "n9456331911"):
            byref[ref].update(name=tags["official_name"], aliases=[tags["name"]])
    for name, parent in PLATFORMS.items():
        aliases = byref[parent].setdefault("aliases", [])
        if name not in aliases:
            aliases.append(name)
    H.clear()
    H.update(graph)
    S.clear()
    S.update(sites)
    omissions[:] = skipped
