"""Check the exits in the live railway registry, including unbuilt outgoing sections."""

import json
import sys
from pathlib import Path


def check(folder):
    def read(k):
        return json.loads((folder / (k + ".json")).read_text(encoding="utf8"))

    plan = read("catalog")
    index = {r["id"]: r["key"] for r in read("index")}
    rows = {r["Key"]: r for r in read("progress")["railSites"] if r["state"] == "Placed"}
    checked = 0
    for i, site in enumerate(plan["stations"]):
        r = rows.get(index["S" + str(i)])
        if not site.get("micro") or not r:
            continue
        used = set()
        for e in plan["links"]:
            if i not in (e["a"], e["b"]):
                continue
            outgoing = i == e["a"]
            axis = e["ns"]
            direction = ("NS" if axis else "WE")[outgoing]
            p = r["Portal" + direction]
            assert p, (site["name"], direction, "no portal")
            delta = (p[0] - r["X"], p[2] - r["Z"])
            assert delta not in used, (site["name"], "shared portal", delta)
            used.add(delta)
            forward = delta[axis] * (1 if outgoing else -1)
            if axis == int(site["vertical"]):
                assert forward in (24, 40) and delta[1 - axis] == 0, (site["name"], direction, delta)
            else:
                assert forward == 30 and abs(delta[1 - axis]) in (37, 45), (site["name"], direction, delta)
            checked += 1
    return checked


if __name__ == "__main__":
    print("Checked exits", check(Path(sys.argv[1])))
