"""Assemble the isolated 1:10 regression catalogue without rewriting release files."""

import hashlib
import json
import sys
from pathlib import Path

from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".work"
OUT = WORK / "terrain"
SOURCE = Path("D:/VintageModding/EarthTransport/world-pilot")


def read(path):
    return json.loads(path.read_bytes())


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf8")


def main(automatic=False):
    out = WORK / "auto" if automatic else OUT
    work = WORK / "panel" if automatic else WORK
    out.mkdir(exist_ok=True)
    eu = read(ROOT.parent / "west/data/network.json")
    new = read(work / "network.json")
    if not automatic:
        # Keep the original airport ID, geographic reference and registry cell.
        # Only the proposed native construction footprint changes.
        fit = read(ROOT / "results/VHHH.json")
        (site,) = (s for s in new["airports"] if s["code"] == fit["code"])
        for k in ("runway", "thresholds", "axis", "side", "length", "build"):
            site[k] = fit[k]
    bridges = read(ROOT.parent / "adaptive/data/structures.json")
    extra = read(work / "structures.json")
    n = len(eu["stations"])
    m = len(eu["links"])
    assert (n, m) == (23433, 24194)
    assert not any(t["sid"] >= 9000000 for t in eu["airports"])
    assert all(t["sid"] >= 9000000 for t in new["airports"])

    if automatic:
        from viaducts import promote

        promote(new, extra, SOURCE)
    else:

        def geometry(coords):
            return LineString([(x * 11133.15555556, -y * 11132.62222222) for x, y in coords])

        tagged = {}
        for country in new["countries"]:
            tagged[country] = {
                ref: geometry(coords)
                for ref, t, coords in read(SOURCE / (country + ".json"))["rows"]
                if t.get("bridge") == "viaduct" and len(coords) > 1
            }
        # A long parent way may be shared by several split links. Confirm the
        # actual crossing overlaps the mapped viaduct before promoting that span.
        for span in extra:
            i, kind, path = span
            if kind != 2:
                continue
            e = new["links"][i]
            region = new["stations"][e["a"]]["country"]
            guide = geometry(path)
            refs = tagged[region]
            if guide.length < 48:
                continue
            samples = [guide.interpolate(d, normalized=True) for d in (0.25, 0.5, 0.75)]
            distances = [
                min((point.distance(refs[r]) for r in e["ways"] if r in refs), default=float("inf"))
                for point in samples
            ]
            if distances[1] <= 3 and sum(d <= 3 for d in distances) >= 2:
                span[1] = 3
    for e in new["links"]:
        e["a"] += n
        e["b"] += n
    for key in ("stations", "links", "airports", "countries"):
        eu[key].extend(new[key])
    for key in ("name", "uid", "sid"):
        assert len({s[key] for s in eu["stations"]}) == len(eu["stations"])
    assert len({tuple(s["cell"]) for s in eu["airports"]}) == len(eu["airports"])
    bridges.extend([[i + m, kind, path] for i, kind, path in extra])
    eu["revision"] = ("auto1-" if automatic else "terrain1-") + hashlib.sha256(
        dump(eu) + dump(bridges)
    ).hexdigest()
    (out / "network.json").write_bytes(dump(eu))
    (out / "structures.json").write_bytes(dump(bridges))
    print(
        "1:10 sites",
        len(eu["stations"]),
        "links",
        len(eu["links"]),
        "verified viaduct spans",
        [i + m for i, kind, _ in extra if kind == 3],
    )


if __name__ == "__main__":
    main(sys.argv[1:] == ["auto"])
