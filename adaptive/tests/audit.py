"""Check the connectivity and displacements of the shipped Earth layouts."""

import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np

root = Path(__file__).resolve().parents[1]


def read(relative):
    return json.loads((root / relative).read_bytes())


catalog = read("../west/data/network.json")
stations, links = catalog["stations"], catalog["links"]
depots = {s["uid"] for s in read("../west/data/facilities.json")}
structures = read("data/structures.json")
assert read("data/structures-report.json")["networkRevision"] == catalog["revision"]
base = nx.Graph((e["a"], e["b"]) for e in links)
assert len(base) == len(stations)
components = list(nx.connected_components(base))
report = {"revision": catalog["revision"], "components": len(components), "layouts": {}}
archive = root / "dist/earthtransport_0.11.0.zip"
report["zipSHA256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert [p for p in z.namelist() if p.lower().endswith(".dll")] == ["EarthTransport.dll"]
    dll = z.read("EarthTransport.dll")
    for name in ["structures", "layout-25", "layout-50", "layout-100"]:
        assert (root / f"data/{name}.json").read_bytes() in dll

for scale in [5, 10, 25, 50, 100]:
    z = 512 * round(40075017 / (1024 * scale))
    factor = np.array([z / 180, -(z / 2 - 48) / 90])
    if scale > 10:
        doc = read(f"data/layout-{scale}.json")
        assert doc["source"] == catalog["revision"] and doc["scale"] == scale
        sites, edges = doc["sites"], doc["edges"]
    else:
        sites = [[i, s["build"], []] for i, s in enumerate(stations)]
        edges = [[e["a"], e["b"], e["ns"], [j + 1]] for j, e in enumerate(links)]
    pos = {i: np.array(pt) * factor for i, pt, *_ in sites}
    group = {j: i for i, *_, members in sites for j in [i] + members}
    assert len(group) == sum(len(row[-1]) + 1 for row in sites) == len(stations)
    assert depots <= {stations[i]["uid"] for i in pos}
    used = set()
    ports = set()
    g = nx.Graph()
    for i, j, axis, path in edges:
        assert (i, axis, 1) not in ports and (j, axis, -1) not in ports
        ports.update([(i, axis, 1), (j, axis, -1)])
        assert pos[j][axis] - pos[i][axis] > 110
        g.add_edge(i, j)
        last = None
        for signed in path:
            k = abs(signed) - 1
            assert 0 <= k < len(links)
            e = links[k]
            a, b = (e["a"], e["b"]) if signed > 0 else (e["b"], e["a"])
            assert last in (None, a)
            last = b
            used.add(k)
    assert len(g) == len(sites) and g.number_of_edges() == len(edges)
    assert nx.number_connected_components(g) == len(components)
    for comp in components:
        assert {group[i] for i in comp} == nx.node_connected_component(g, group[next(iter(comp))])
    offsets = [
        float(np.linalg.norm(pos[group[i]] - np.array(site["coord"]) * factor))
        for i, site in enumerate(stations)
        if site["kind"] not in ("loop", "border")
    ]
    spans = Counter()
    for k, kind, pts in structures:
        assert 0 <= k < len(links) and len(pts) >= 2
        if k not in used:
            continue
        length = np.linalg.norm(np.diff(np.array(pts), axis=0) * factor, axis=1).sum()
        if length >= (8 if kind == 1 else 5):
            spans["tunnel" if kind == 1 else "bridge"] += 1
    report["layouts"][scale] = {
        "sites": len(sites),
        "links": len(edges),
        "representedTraces": len(used),
        "sharedNamedStops": sum(
            1 for i, s in enumerate(stations) if group[i] != i and s["kind"] not in ("loop", "border")
        ),
        "namedStopDisplacementBlocksP50P95Max": np.percentile(offsets, [50, 95, 100]).round(2).tolist(),
        "spansAboveMinimumLength": spans,
    }
    print(scale, report["layouts"][scale], flush=True)
(root / "results").mkdir(exist_ok=True)
(root / "results" / "layouts.json").write_text(json.dumps(report, indent=2) + "\n")
