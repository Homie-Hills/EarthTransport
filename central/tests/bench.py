"""Compare the same fresh-world selection across lab probes, excluding server startup."""
import argparse
import datetime as dt
import json
import os
import re
from pathlib import Path


def measure(folder):
    session = json.loads((folder / "session.json").read_text(encoding="utf-8-sig"))
    root = folder / session["world"]
    check = root / "FullCheck"
    if not (check / "unplayed-lab-copy").exists():
        raise ValueError("Expected an unplayed trial")
    starts = []
    pattern = r"^([0-9.]+ [0-9:]+).*\[LVFull\] Loaded 0/(\d+) existing decisions"
    for log in (root / "Logs").rglob("server-main.log"):
        matches = re.findall(pattern, log.read_text(encoding="utf-8", errors="replace"), re.M)
        starts.extend((dt.datetime.strptime(t, "%d.%m.%Y %H:%M:%S").astimezone(), int(n))
                      for t, n in matches)
    if len(starts) != 1:
        raise ValueError(f"Expected one fresh run in {folder}")
    start, count = starts[0]
    # Restore and Verify append the whole registry to the same log.
    events = []
    seen = set()
    for line in (check / "events.jsonl").read_text(encoding="utf-8-sig").splitlines():
        row = json.loads(line)
        if row["id"] in seen:
            break
        seen.add(row["id"])
        events.append(row)
        if len(events) == count:
            break
    def elapsed(items):
        if not items:
            return None
        return round((dt.datetime.fromisoformat(items[-1]["at"].replace("Z", "+00:00")) - start).total_seconds(), 1)
    selected = frozenset((check / "only.txt").read_text(encoding="utf-8-sig").split())
    return (selected, count, (check / "catalog.json").read_bytes()), {
        "profile": folder.name, "placed": sum(e["state"] == "Placed" for e in events),
        "target": count, "lastRailSeconds": elapsed([e for e in events if not e["id"].startswith("A")]),
        "decisionSeconds": elapsed(events) if len(events) == count else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", nargs="+")
    args = parser.parse_args()
    base = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/BatchLab/VintageStoryLab"
    trials = [measure(base / name) for name in args.profiles]
    if any(key != trials[0][0] for key, _ in trials):
        raise ValueError("Mismatched selection, count or catalogue")
    print(json.dumps([row for _, row in trials], indent=2))
