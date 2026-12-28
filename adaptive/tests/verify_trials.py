"""Check the recorded dedicated-server trials for the preview."""

import json
from pathlib import Path

results = Path(__file__).resolve().parents[1] / "results"
trials = json.loads((results / "live.json").read_bytes())
layouts = json.loads((results / "layouts.json").read_bytes())
fresh = [r for r in trials if r["sections"]]
assert sorted(r["scale"] for r in fresh) == [5, 10, 25, 50, 100]
for r in trials:
    assert all(r[k] for k in ("ruinsOff", "loreOff", "storyOff"))
    assert not r["serverErrors"]
    assert "0 unsuccessful" in r["status"]
    routes = r["routes"]
    assert routes and all(" · direct · " in s for s in routes)
    for s in routes:
        a, b = s.split(" | ")[0].removeprefix("/etroute ").split(" > ")
        assert any(t.startswith(f"/etroute {b} > {a} | ") for t in routes)
    for line in r["sections"].values():
        assert line["missing"] == line["gaps"] == 0
        if line["tunnel"]:
            assert line["portals"] >= 2
        if line["trestle"]:
            assert line["hosts"] > 0
    if r.get("checkedSavedNodes"):
        assert r["missingSavedNodes"] == 0 and r["testedZipSHA256"] == layouts["zipSHA256"]
    print(
        r["scale"],
        r["status"],
        len(routes),
        "directions",
        [(s["tunnel"], s["trestle"], s["portals"]) for s in r["sections"].values()],
    )
assert any(r.get("checkedSavedNodes") == 35 for r in trials)
assert all(any("Placed" in f for f in r["fields"]) for r in fresh if r["scale"] != 10)
assert sum(len(r["sections"]) for r in fresh) == 9
print("Fresh route directions", sum(len(r["routes"]) for r in fresh))
