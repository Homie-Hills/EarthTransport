"""Check saved piers, three-block approach warnings and shared reservations."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ships.verify import check, index, read


def audit(profile, trial):
    survey = read(trial / "ports.json")
    folder = profile / "HarborProbe"
    restored = read(folder / "restored.json")
    ids = {p["id"] for p in survey}
    checks = index(read(folder / "saved.json"), ids)
    docks = index(restored["docks"], ids)
    check(ids == docks.keys() == checks.keys(), "Missing or extra berth after restart")
    log = (profile / "Logs/server-main.log").read_text(encoding="utf8")
    check("could not restore shared reservation" not in log, "Lost reservation")
    check("[Fatal]" not in log and "[Error]" not in log, "Inspect server errors")
    for port in survey:
        key = port["id"]
        dock = docks[key]
        for field in ("id", "x", "y", "z", "dx", "dz", "length", "source", "Yard"):
            check(port.get(field) == dock.get(field), f"Changed {field} at {key}")
        check(port.get("clearance", 4) == dock.get("clearance", 4), f"Changed depth at {key}")
        reply = restored["replies"][key]
        check(f"{port['length']} block pier" in reply and "/earth tp " in reply, f"Missing lookup at {key}")
        check(("shallow approach" in reply) == (dock["clearance"] == 3), f"Incorrect warning at {key}")
        saved = checks[key]
        check(saved["deckBlocks"] == port["length"] * 5 and saved["checks"] >= 13 * port["length"], key)
        check(saved["mismatched"] == 0, f"Block mismatch at {key}")
        check(not port.get("Yard") or saved["facilityChecks"] > 0, f"Unchecked terminal at {key}")
    return [dict(id=key, checks=row["checks"], mismatched=row["mismatched"],
                 clearance=docks[key]["clearance"]) for key,row in checks.items()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("trial", type=Path)
    args = parser.parse_args()
    rows = audit(args.profile, args.trial)
    print(len(rows), "restored berths,", sum(d["checks"] for d in rows), "block checks passed")
    (args.trial/"restore.json").write_text(json.dumps(rows, indent=2)+"\n", encoding="utf8")
