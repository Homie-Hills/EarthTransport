"""Build each new extract independently, preserving the earlier position-based pilot IDs."""

import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor

import pilot
from expansion import NEW
from merge import ROOT, WORK, dump, read

OUT = WORK / "panel"


def compile_one(tag):
    d = OUT / tag
    d.mkdir(exist_ok=True, parents=True)
    pilot.regions = {tag: NEW[tag]}
    pilot.OUT = d
    pilot.main(d / "audit.json")


def combine():
    catalog = read(WORK / "network.json")
    spans = read(WORK / "structures.json")
    names = {
        s["name"] for s in read(ROOT.parent / "west/data/network.json")["stations"] + catalog["stations"]
    }
    stats = read(ROOT / "results/audit.json")
    for tag in NEW:
        d = OUT / tag
        doc = read(d / "network.json")
        stats.update(read(d / "audit.json"))
        n = len(catalog["stations"])
        m = len(catalog["links"])
        for s in doc["stations"]:
            if s["name"] in names:
                s["name"] += " · " + s["uid"]
            names.add(s["name"])
            s["sid"] += n
        for e in doc["links"]:
            e["a"] += n
            e["b"] += n
        for site in doc["airports"]:
            site["sid"] += len(catalog["airports"])
        for key in ("stations", "links", "airports", "countries"):
            catalog[key].extend(doc[key])
        spans.extend([[i + m, k, p] for i, k, p in read(d / "structures.json")])
    for f in catalog["airports"]:
        f["build"] = f["coord"]
        f.pop("side", None)
    catalog.pop("revision", None)
    catalog["revision"] = hashlib.sha256(dump(catalog)).hexdigest()
    (OUT / "network.json").write_bytes(dump(catalog))
    (OUT / "structures.json").write_bytes(dump(spans))
    import json

    (ROOT / "results/panel.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf8")
    print("Panel", len(catalog["stations"]), len(catalog["links"]), [a["code"] for a in catalog["airports"]])


if __name__ == "__main__":
    if sys.argv[1:] == ["combine"]:
        combine()
    else:
        with ProcessPoolExecutor(3) as pool:
            list(pool.map(compile_one, sys.argv[1:] or NEW))
        if not sys.argv[1:]:
            combine()
