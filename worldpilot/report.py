"""Collect actual live server results separately from European releases."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import numpy as np
from shapely import LineString, distance, points

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "adaptive/tests"))
from live import inspect, profile_dir, read


def offsets(profile):
    """Distance from placed interior rail nodes to the projected station-to-station guide."""
    folder = profile_dir(profile)
    result = read(folder / read(folder / "session.json")["world"] / "DemandTest/result.json")
    measured = []
    for line in result["lines"]:
        guide = LineString(line["trace"])
        nodes = points([(x, z) for x, _, z in line["nodes"]])
        if len(nodes):
            values = distance(nodes, guide)
            measured.append(
                {
                    "from": line["from"],
                    "to": line["to"],
                    "projectedGuideLength": round(guide.length, 2),
                    "nodes": len(nodes),
                    "median_p95_max_blocks": np.percentile(values, [50, 95, 100]).round(2).tolist(),
                }
            )
    return measured


def hong_kong_record(profile):
    folder = profile_dir(profile)
    save = folder / read(folder / "session.json")["world"] / "Saves/default.vcdbs"
    if Path(str(save) + "-wal").exists():
        raise ValueError("Wait for clean shutdown")
    with closing(sqlite3.connect(save.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        data = db.execute("select data from gamedata").fetchone()[0]
    # The mod stores a UTF-8 JSON object within the game's binary save data.
    marker = b'"1237,294":{"Key":"1237,294"'
    start = data.index(marker) + len(b'"1237,294":')
    site, _ = json.JSONDecoder().raw_decode(data[start:].decode("utf8", "replace"))
    return {key: site.get(key) for key in ("Key", "State", "Reason", "X", "Z", "Length")}


def main(profile):
    release = ROOT / ".work/dist/earthtransport_0.11.0-pilot.zip"
    report = inspect(profile, release)
    report["nodeOffsets"] = offsets(profile)
    report["VHHH"] = hong_kong_record(profile)
    hk = report["requests"] == ["VHHH", "元朗 Yuen Long > HK · C9"]
    target = ("hk-first" if hk else "live") + ("-restart" if report["checkedSavedNodes"] else "") + ".json"
    (ROOT / "results" / target).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(report["status"])
    assert report["scale"] == 10 and report["finalBuild"]
    assert all(report[k] for k in ("storyOff", "loreOff", "ruinsOff"))
    assert not report["serverErrors"] and not report["missingSavedNodes"]
    n = 1 if hk else 5
    assert len(report["routes"]) == n * 2 and all(" · direct · " in route for route in report["routes"])
    assert len(report["nodeOffsets"]) == n
    if report["checkedSavedNodes"]:
        assert report["checkedSavedNodes"] == report["railNodes"]
    else:
        assert len(report["sections"]) == n and all(
            t.get("missing") == 0 and t.get("gaps") == 0 for t in report["sections"].values()
        )
    assert len(report["fields"]) == n and all("Placed" in f for f in report["fields"]), report["status"]


if __name__ == "__main__":
    main(sys.argv[1])
