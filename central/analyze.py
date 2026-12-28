"""Measure saved geometry and audit only selected test batches. Never count untested links as passes."""

import json
import math
import re
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import shapely as sh


def stats(values):
    if not len(values):
        return None
    return dict(
        zip(
            ["median", "p95", "maximum"],
            map(float, np.round(np.percentile(values, [50, 95, 100]), 2)),
            strict=True,
        )
    )


def analyze(folder):
    def read(name):
        return json.loads((folder / (name + ".json")).read_text(encoding="utf-8-sig"))

    catalog = read("catalog")
    p = read("progress")
    assert p["final"] and read("lookup")["revision"] == catalog["revision"]
    selection = folder / "only.txt"
    wanted = set(selection.read_text(encoding="utf-8-sig").splitlines()) if selection.exists() else None
    index = {a["id"]: a for a in read("index")}
    records = {a["Key"]: a for a in p["railSites"] + p["airports"]}

    def rec(k):
        return records.get(index[k]["key"], {})

    graph = {tuple(r["pos"]): set(map(tuple, r["edges"])) for r in read("graph")}
    traces = read("traces")
    stations = catalog["stations"]
    checked = (folder / "routes.json").exists() and (folder / "verify").exists()
    routes = (
        {(r["a"], r["b"]): r["ok"] for r in read("routes") if r["kind"] == "section"} if checked else {}
    )
    network = nx.Graph()
    results = []
    failures = []
    errors = []
    samples = []
    runways = None
    for i, s in enumerate(stations):
        srec = rec("S" + str(i))
        if srec.get("state") == "Placed":
            network.add_node(i)
    for k, item in index.items():
        if (wanted is None or k in wanted) and rec(k).get("state") != "Placed":
            failures.append((k, rec(k).get("state", "Undecided"), rec(k).get("Reason", "")))
    for i, e in enumerate(catalog["links"]):
        key = "L" + str(i)
        u, v = e["a"], e["b"]
        a, b = stations[u]["name"], stations[v]["name"]
        r = rec(key)
        if r.get("state") != "Placed":
            continue
        n, s = rec("S" + str(u)), rec("S" + str(v))
        nodes = [
            n.get("PortalS" if e["ns"] else "PortalE"),
            *(r.get("Nodes") or []),
            s.get("PortalN" if e["ns"] else "PortalW"),
        ]
        valid = all(nodes)
        points = list(dict.fromkeys(tuple(x) for x in nodes if x))
        missing = sum(
            1 for x, y in zip(points, points[1:]) if y not in graph.get(x, ()) or x not in graph.get(y, ())
        )
        gaps = re.search(r"(\d+) gaps?", r.get("Stats") or "")
        ok = valid and not missing and len(points) > 1 and not (gaps and int(gaps[1]))
        if ok:
            network.add_edge(u, v)
        if not ok:
            errors.append((key, a, b, missing))
        if wanted is not None and key not in wanted:
            continue
        offsets = []
        if len(points) > 1:
            track = sh.LineString([(x, z) for x, y, z in points])
            sample = sh.line_interpolate_point(
                track, np.linspace(0, track.length, math.ceil(track.length / 4) + 1)
            )
            offsets = sh.distance(sample, sh.LineString(traces[r["Key"]]))
            samples.extend(offsets)
        results.append(
            dict(
                id=key,
                a=a,
                b=b,
                connected=ok,
                forward=routes.get((a, b)),
                back=routes.get((b, a)),
                offset=stats(offsets),
            )
        )
        if checked and not (routes.get((a, b)) and routes.get((b, a))):
            failures.append((key, "routing", a, b))
    if checked and len(routes) != 2 * len(results):
        failures.append(("directional checks", len(routes), 2 * len(results)))
    components = sorted((len(g) for g in nx.connected_components(network)), reverse=True)
    asym = sum(1 for u, neighbors in graph.items() for v in neighbors if u not in graph.get(v, ()))
    absent = read("blocks")["absent"] if (folder / "blocks.json").exists() else None
    if checked:
        if absent is None:
            failures.append(("no disk check",))
        else:
            import hashlib

            digest = (
                hashlib.sha256("\n".join(sorted(",".join(map(str, k)) for k in graph)).encode())
                .hexdigest()
                .upper()
            )
            if digest != read("blocks")["coordinates"]:
                failures.append(("changed saved nodes",))
            if absent:
                failures.append(("missing rail blocks", len(absent)))
        if (folder / "fields.json").exists():
            expected = {str(a["i"]) for a in read("fields")["sites"] if a["state"] == "Placed"}
            checks = read("runways")["materials"]
            runways = {"sites": len(checks), "samples": read("runways")["samples"]}
            surveyed = {
                str(i)
                for i, _ in enumerate(catalog["airports"])
                if rec("A" + str(i)).get("state") == "Placed"
            }
            if surveyed != expected:
                failures.append(("runway list differs from registry", sorted(surveyed ^ expected)))
            if expected != set(checks) or any(
                not m or set(m) & {"game:air", "missing"} for m in checks.values()
            ):
                failures.append(("runway survey",))
    report = dict(
        revision=catalog["revision"],
        scope="selected" if wanted else "all",
        restart=checked,
        placed=sum(r.get("state") == "Placed" for r in records.values()),
        railNodes=len(graph),
        componentSizes=components,
        selectedLinks=len(results),
        directionalPasses=sum(routes.values()),
        directionalTests=len(routes),
        asymmetricEdges=asym,
        missingBlocks=len(absent) if absent is not None else None,
        runways=runways,
        offsetSamples=len(samples),
        offsetBlocks=stats(samples),
        failures=failures,
        brokenGeometry=errors,
        links=results,
    )
    audit = folder / "audit"
    audit.mkdir(exist_ok=True)
    (audit / "central.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(
        {
            k: v
            for k, v in report.items()
            if k not in ("links", "brokenGeometry", "failures", "componentSizes")
        }
    )
    print("Failures", len(failures), failures[:5], "Broken geometry", len(errors), errors[:5])
    return not (failures or errors or asym)


if __name__ == "__main__":
    sys.exit(0 if analyze(Path(sys.argv[1])) else 1)
