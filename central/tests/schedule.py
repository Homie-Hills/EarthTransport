"""Check the bulk dispatch against its old order using the lab's exported index."""
import json
from pathlib import Path
from statistics import median
import sys


def compare(folder):
    def read(file):
        return (folder / file).read_text(encoding="utf-8-sig")
    rows = json.loads(read("index.json"))
    requested = set(read("only.txt").split())
    first = set(read("first.txt").split())
    def endpoints(ids):
        return {row[k] for row in rows if row["id"] in ids and row["dep1"] for k in ("dep1", "dep2")}
    deps = endpoints(requested)
    priority = endpoints(first)
    old = [row["id"] for row in sorted(rows, key=lambda r: r["id"] not in first and r["key"] not in priority)
           if row["id"] in requested or row["key"] in deps]
    actual = json.loads(read("schedule.json"))
    if sorted(actual) != sorted(old) or len(set(actual)) != len(old):
        raise ValueError("Dispatch changed the selection or dropped a dependency")
    by_id = {r["id"]: r for r in rows}
    def stats(order):
        positions = {by_id[i]["key"]: j for j, i in enumerate(order)}
        distances = [abs(positions[by_id[i][k]] - j) for j, i in enumerate(order)
                     if by_id[i]["dep1"] for k in ("dep1", "dep2")]
        fields = sum(i.startswith("A") for i in order)
        return dict(jobs=len(order), endpointPairs=len(distances), medianQueueGap=median(distances),
                    within10=sum(d <= 10 for d in distances), airfields=fields,
                    airfieldsInTail=sum(i.startswith("A") for i in order[len(order)-fields:]))
    return {"previous": stats(old), "scheduled": stats(actual)}


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
