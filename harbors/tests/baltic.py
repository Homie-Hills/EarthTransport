"""Compare the seed 715191 Baltic trial with the earlier Latvian pilot."""
import argparse
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from accuracy import metres, read
from ships.verify import clearances, group_berths

def check(value, message):
    if not value:
        raise ValueError(message)

def verify(recovery=False):
    old = read(ROOT / "results/commercial/ports.json")
    rows = read(ROOT / "results/baltic/ports.json")
    ports = {r["id"]: r for r in rows}
    new = read(ROOT / "data/baltic/ports.json")["ports"]
    sites = read(ROOT / "data/ports.json")["ports"] + new
    check(len(ports) == len(rows), "Duplicate berth")
    clearances(rows)
    groups = group_berths(rows, {p["id"] for p in sites},
                           {p["id"] for p in sites if p["kind"] == "commercial"})
    for berth in old:
        check(ports.get(berth["id"]) == berth, "Changed Latvian berth " + berth["id"])
    print(f"{len(old)} Latvian berths matched including coordinates, markers and reserved areas.")
    for country in ("EE", "LT"):
        offsets = []
        for place in new:
            if place["country"] != country:
                continue
            ids = groups[place["id"]]
            check(ids, f"Missing port {place['id']}")
            anchors = {p["ref"]: (p["lon"], p["lat"]) for p in place["candidates"]}
            for name in ids:
                d = ports[name]
                offsets.append(metres((d["bankLon"], d["bankLat"]), anchors[d["source"]]))
        print(f"{country} · {len(offsets)} landings · median {statistics.median(offsets):.0f} m · "
              f"max {max(offsets):.0f} m")
    controls = read(ROOT / "results/baltic/controls.json")
    check(len(controls["savedDocks"]) == len(rows), "Lost berths")
    check(all(r["mismatched"] == 0 for r in controls["savedDocks"]), "Saved blocks changed")
    print(f"{controls['totalBlockChecks']} saved block checks passed.")

    rail = controls["controls"]
    count = rail["checkedAfterRestart"]
    check(count == rail["initialNodes"] == rail["restoredNodes"] == 36, "Rail sample changed")
    print(f"First reload missing {rail['missing']} of {count} rail blocks.")
    if recovery:
        live = read(ROOT / "results/baltic/rail-recovery.json")
        repeat = read(ROOT / "results/baltic/rail-recheck.json")
        positions = {(v["x"], v["y"], v["z"]) for v in live}
        check(len(positions) == len(live) == repeat["checked"] == count
              and all(v["code"].startswith("rustandrailroads2:") for v in live),
              "Incomplete live rail repair")
        print(f"After automatic repair and explicit autosave, missing {repeat['missing']} of {count}.")
        check(repeat["missing"] == 0, "Repair did not persist")
    else:
        check(rail["missing"] == 0, "Rail control loss on first reload")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-recovery", action="store_true",
                        help="Test the subsequent repair instead of requiring a clean first reload")
    verify(parser.parse_args().check_recovery)
