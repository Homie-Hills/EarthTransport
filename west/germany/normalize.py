"""Unify reviewed German platform records without introducing track geometry."""

import math

from rail import path_from


def normalize(data):
    """Classify monorail-only stop positions before snapping sites to rail."""
    for _, tags, _ in data["rows"]:
        if (tags.get("railway") == "stop" and tags.get("monorail") == "yes"
                and tags.get("train") != "yes"):
            # Route these through rail_graph's existing urban-transit exclusion.
            tags["station"] = "monorail"
    return data


# Stop position → station or halt. The generic extractor drops zero-track
# platform transfers, leaving the two real approaches in different components.
# Only Husum pairs a station building with its separate station node.
PARENTS = {
    "n4698983145": "n4698983146",   # Uffing am Staffelsee, UIC 8005948
    "w26216988": "n3632945747",      # Bahnhof Husum / Husum
    "n1661045722": "n2847096861",    # Grötzingen Bahnhof / Grötzingen
    "n1897031159": "n2648185981",    # Jöhlingen, line 4201
    "n1310987575": "n1454828869",    # Söllingen-Kapellenstraße, line 4200
    "n1241680764": "n4189000814",    # Flensburg / Flensborg
    "n11041943605": "n318558396",    # Blechhammer (Thür), same way
    "n301615314": "n2736132837",     # Krippen Gleis 1, DKRP
    "n2303461578": "n2736132837",    # Krippen Gleis 2, DKRP
    "n4150249835": "n303976494",     # Wiesenfeld (b Coburg), line 5122
    "n1581758686": "n2617614071",    # Nürnberg-Rehhof, line 5904
    "n259696842": "n3932341378",     # Röthenbach (Pegnitz), line 5904
    "n2616646759": "n2912494171",    # Reichenbach (b. Ettlingen)
    "n31097729": "n3104169331",      # Langensteinbach, line 9421
    "n5161587383": "n5307098824",    # Teichland / Gatojce, same way
    "n1795017864": "n3059751448",    # Camburg (Saale), UCB
    "n2620400382": "n3056230863",    # Dornburg (Saale), UDG
    "n227323186": "n4203880589",     # Bad Homburg, line 3611
    "n1064501327": "n4208590193",    # Oberursel, same way
}


def apply(data, H, S, omissions):
    ids = {s["ref"]: i for i, s in S.items()}
    pairs = [(ids[child], ids[parent]) for child, parent in PARENTS.items() if child in ids]
    if not pairs:
        return
    approaches = {
        next(w for w in path_from(H, u, v)[1] if w)
        for pair in pairs for u in pair for v in H[u]
    }
    needed = approaches | set(PARENTS) | set(PARENTS.values())
    tags = {ref: t for ref, t, _ in data["rows"] if ref in needed}
    for way in approaches:
        if tags[way].get("railway") != "rail" or tags[way].get("gauge") != "1435":
            raise ValueError(f"Recheck German approach {way}")
    for u, v in pairs:
        child, parent = S[u], S[v]
        a, b = tags[child["ref"]], tags[parent["ref"]]
        if (
            b.get("railway") not in ("station", "halt")
            or (a.get("railway") != "stop" and a.get("building") != "train_station")
            or math.dist(child["p"], parent["p"]) > 20
            or any(a.get(k) and b.get(k) and a[k] != b[k] for k in ("uic_ref", "railway:ref"))
        ):
            raise ValueError(f"Recheck German platform {child['ref']}")

    # Replace the rejected platform transfers and redirect prior aliases.
    merged = {S[i]["ref"] for pair in pairs for i in pair}
    omissions[:] = [
        row for row in omissions
        if not (row[0] in merged and row[2].startswith("platform transfer to "))
    ]
    for row in omissions:
        ref = row[2].removeprefix("same platform as ")
        if ref in PARENTS:
            row[2] = "same platform as " + PARENTS[ref]

    for u, v in pairs:
        child, parent = S[u], S[v]
        aliases = parent.setdefault("aliases", [])
        for name in [child["name"], *child.get("aliases", [])]:
            if name != parent["name"] and name not in aliases:
                aliases.append(name)
        omissions.append([child["ref"], child["name"], "same platform as " + parent["ref"]])
        for n in list(H[u]):
            if n == v:
                continue
            if H.has_edge(v, n):
                raise ValueError(f"Conflicting approach at {parent['ref']}")
            edge = dict(H[u][n])
            if H.has_edge(v, u):
                # Krippen Gleis 1 already had a short mapped track segment to
                # the parent. Include it verbatim on the Bad Schandau approach.
                p, a = path_from(H, v, u)
                q, b = path_from(H, u, n)
                if p[-1] != q[0]:
                    raise ValueError(f"Discontinuous approach at {child['ref']}")
                edge.update(start=v, path=p + q[1:], ways=a + b, w=H[v][u]["w"] + edge["w"])
            elif edge["start"] == u:
                edge["start"] = v
            H.add_edge(v, n, **edge)
        H.remove_node(u)
        del S[u]
