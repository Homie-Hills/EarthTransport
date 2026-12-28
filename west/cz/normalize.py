"""Resolve local platform labels against their own Czech station records."""

import math

# railway=stop markers can have track numbers or local spellings. Treating
# them as extra stations cuts through lines when a transfer has no track.
# Scope matches to reviewed OSM ids, including every platform in the group.
# The adjacent Choltice yard and halt share one station footprint at game
# scale. Prefer the passenger halt and retain the yard id in the merge log.
GROUPS = {
    "n305100358": ("n12936402699", "n5420762045", "n5420762058"),  # Častolovice
    "n947190571": ("n13526144682", "n13526144683", "n13526144684", "n13526144686"),  # Tachov
    "n3325029085": (
        "n21312786",
        "n21496199",
        "n2301811401",
        "n2301811402",
        "n2895078238",
        "n2895078239",
    ),  # Brno hl.n.
    "n5062517821": ("n3134701691",),  # Děčín
    "n69225013": ("n13422198839",),  # Prostějov hl.n.
    "n295687741": ("n14103258642",),  # Mladějov v Čechách
    "n1848593369": ("n14358638786", "n2510725885"),  # Pardubice-Opočínek
    "n13119649075": ("n5073572490",),  # Choltice
    "n1259454566": ("n8456749995",),  # Praha-Čakovice northern platform
}


def normalize(data):
    """Use each preferred record's published name in place, including in border extracts."""
    by_ref = {
        ref: (tags, pts[0])
        for ref, tags, pts in data["rows"]
        if tags.get("railway") in ("station", "halt", "stop", "yard")
    }
    for preferred, aliases in GROUPS.items():
        if preferred not in by_ref:
            continue
        tags, (x, y) = by_ref[preferred]
        for ref in aliases:
            if ref not in by_ref:
                continue
            other, (a, b) = by_ref[ref]
            if (
                tags["railway"] not in ("station", "halt")
                or other["railway"] not in ("stop", "yard", "halt")
                or (0.62 * (a - x)) ** 2 + (b - y) ** 2 > 0.003**2
            ):
                raise ValueError(f"Recheck Czech platform {ref} against {preferred}")
            other["name"] = tags["name"]
    return data


def restore_branch(data, H, S):
    """Restore the mapped branch masked by the parallel main line at Valy.

    The closest station pair uses a platform transfer with no track, so the
    ordinary extraction drops the approach from Přelouč. Follow the entire
    branch to the separate Valy halt, retaining both halts and their refs.
    """
    from rail import connect, xy

    ids = {s["ref"]: k for k, s in S.items()}
    for parent, child in (("n1259454566", "Praha-Čakovice severní nástupiště"), ("n13119649075", "Choltice")):
        aliases = S[ids[parent]].setdefault("aliases", [])
        if child not in aliases:
            aliases.append(child)
    start, end = ids["n5646282699"], ids["n268273448"]
    if H.has_edge(start, end):
        return
    route = ("w24681537", "w1162053483", "w1295167562", "w243699137", "w243699169", "w24681538")
    rows = {ref: (tags, coords) for ref, tags, coords in data["rows"] if ref in route}
    path, ways = [], []
    for ref in route:
        tags, coords = rows[ref]
        points = [xy(p) for p in coords]
        if (tags.get("railway"), tags.get("usage"), tags.get("gauge")) != ("rail", "branch", "1435"):
            raise ValueError(f"Recheck Valy branch classification at {ref}")
        if path and points[0] != path[-1]:
            raise ValueError(f"Discontinuous Valy branch at {ref}")
        path.extend(points[1:] if path else points)
        ways.extend([ref] * (len(points) - 1))
    a, b = (min(range(len(path)), key=lambda i: math.dist(path[i], S[k]["p"])) for k in (start, end))
    if b <= a or max(math.dist(path[i], S[k]["p"]) for i, k in ((a, start), (b, end))) > 5:
        raise ValueError("Recheck Přelouč and Valy platform positions")
    connect(H, start, end, path[a : b + 1], ways[a:b])
