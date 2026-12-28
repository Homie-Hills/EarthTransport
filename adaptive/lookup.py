"""Build a local comparison of planned positions exported by tests/Inspect.ps1."""

import json
from pathlib import Path

root = Path(__file__).resolve().parent
catalog = json.loads((root.parent / "west/data/network.json").read_bytes())
sites = catalog["stations"] + catalog["airports"]
names = {s["name"]: i for i, s in enumerate(catalog["stations"])}
ids = {s["uid"]: i for i, s in enumerate(sites)}
rows = [
    [s["name"] or s["code"], s["country"], s.get("code") or "", s["kind"], s["coord"], []] for s in sites
]
for scale in [5, 10, 25, 50, 100]:
    doc = json.loads((root / f".work/sites-{scale}.json").read_bytes())
    for s in doc["stations"]:
        i = ids[s["uid"]]
        rows[i][-1].append(s["build"])
        for member in s["shared"] or []:
            rows[names[member]][-1].append(i)
    for s in doc["fields"]:
        rows[ids[s["uid"]]][-1].append(None if s["deferred"] else [*s["build"], s["length"]])
assert all(len(s[-1]) == 5 for s in rows)
data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
html = (root / "lookup.html.in").read_text(encoding="utf8")
(root / "ScaleLookup.html").write_text(html.replace("__DATA__", data), encoding="utf8")
