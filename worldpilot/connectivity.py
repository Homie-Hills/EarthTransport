"""Audit paths after merging, from the same 1:10 catalogue used to build the mod."""

import heapq
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def audit():
    merged = json.loads((ROOT / ".work/auto/network.json").read_bytes())
    panel = json.loads((ROOT / "results/panel.json").read_bytes())
    st = merged["stations"]
    ids = {s["uid"]: i for i, s in enumerate(st)}
    assert len(ids) == len(st) == len({s["name"] for s in st})
    stations = {i for i, s in enumerate(st) if s["country"] in panel}
    adj = defaultdict(dict)
    for edge in merged["links"]:
        a, b = edge["a"], edge["b"]
        if a not in stations and b not in stations:
            continue
        assert a != b and a in stations and b in stations
        assert st[a]["country"] == st[b]["country"] and st[a]["hub"] == st[b]["hub"]
        assert b not in adj[a], (a, b)
        pts = edge["trace"]
        length = sum(math.hypot((x-u)*4007936/360, (z-v)*1001936/90)
                     for (x,z),(u,v) in zip(pts,pts[1:]))
        assert length > 0
        adj[a][b] = adj[b][a] = length
    assert stations == adj.keys()
    groups = defaultdict(set)
    for i in stations:
        groups[ids[st[i]["hub"]]].add(i)
        x, z = st[i]["build"]
        for j in adj[i]:
            u, v = st[j]["build"]
            assert (x,z) != (u,v)
    routes = []
    for root, group in groups.items():
        assert root in group and st[root]["uid"] == st[root]["hub"]
        # /etbuild minimizes length along each projected guide. Count jobs from
        # an empty world, including one job per station and one per section.
        pending = [(0, 0, root)]
        closed = {}
        while pending:
            length, hops, cur = heapq.heappop(pending)
            if cur in closed:
                continue
            closed[cur] = (length, hops)
            for dest, cost in adj[cur].items():
                if dest not in closed:
                    heapq.heappush(pending, (length+cost, hops+1, dest))
        assert closed.keys() == group
        longest = max(closed, key=lambda i: closed[i][1])
        routes.append(dict(region=st[root]["country"], hub=st[root]["name"],
                           sites=len(group), named=sum(bool(st[i]["ref"]) for i in group),
                           links=sum(len(adj[i]) for i in group)//2,
                           mostHops=closed[longest][1], to=st[longest]["name"],
                           maxJobs=2*closed[longest][1]+1,
                           overLimit=sum(2*hops+1>512 for length,hops in closed.values())))
    for country, row in panel.items():
        parts = [t for t in routes if t["region"]==country]
        assert len(parts)==row["components"]
        assert sum(t["links"] for t in parts)==row["links"]
        assert sum(t["named"] for t in parts)==row["named"]
    doc = dict(components=len(groups), reachable=len(stations),
               named=sum(t["named"] for t in routes), sections=sum(t["links"] for t in routes),
               maxJobs=max(t["maxJobs"] for t in routes),
               overLimit=sum(t["overLimit"] for t in routes))
    print(doc)
    doc["networks"] = sorted(routes, key=lambda t: -t["maxJobs"])
    (ROOT/"results/connectivity.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    audit()
