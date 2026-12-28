"""Recheck traction, end-to-end track coverage, stopping and scenery in recorded runs."""

import json
from pathlib import Path

root = Path(__file__).resolve().parent
data = json.loads((root / "results/RailSteamA-21672.json").read_bytes())
assert data["final"] and not data["error"]
expected = {
    "Hojsova Stráž-Brčálník": (24, "covered"),
    "Mettlach": (12, "covered"),
    "Hämerten": (59, "river"),
}
assert len(data["runs"]) == len(expected)
distance = visits = 0
for run in data["runs"]:
    n, metric = expected.pop(run["from"])
    assert run["done"] and not run["error"] and run["side"] == 2
    assert run["segments"] == n and run["loaded"] == n + 1
    assert run["speed"] == run["throttle"] == 0 and run["brake"] >= 0.9
    assert [leg["direction"] for leg in run["legs"]] == ["out", "return"]
    for leg in run["legs"]:
        assert leg["visited"] == n and leg[metric] > 0 and leg["stopDistance"] < 5
        assert leg["peak"] > 1 and leg["topPressure"] > 0 and leg["waterUsed"] > 0
        visits += leg["visited"]
        distance += leg["travel"]
    print(run["from"], metric, [leg[metric] for leg in run["legs"]])
print(f"{visits} segment traversals, approximately {distance:.0f} blocks")

park, reload = (
    json.loads((root / f"results/RailPlayerB-{pid}.json").read_bytes()) for pid in (9816, 39328)
)
for report in (park, reload):
    assert report["final"] and not report["error"] and len(report["runs"]) == 3
    assert {r["from"] for r in report["runs"]} == {r["from"] for r in data["runs"]}
    assert len({r["id"] for r in report["runs"]}) == 3
    for r in report["runs"]:
        assert r["done"] and not r["error"] and r["brake"] == 1 and r["speed"] == 0
        assert r["water"] >= 290 and r["pressure"] > 0
        assert r["world"] == "Earth Transport · European Railways 1:10"
(spawn,) = [r["spawn"] for r in park["runs"] if r["spawn"]]
for r in reload["runs"]:
    (original,) = [t for t in park["runs"] if t["id"] == r["id"]]
    assert all(r[key] == original[key] for key in ("from", "x", "y", "z"))
    assert r["defaultSpawn"] == spawn and r["loaded"] == r["segments"] + 1
print("Three parked engines reloaded at their original coordinates. Spawn", spawn)
