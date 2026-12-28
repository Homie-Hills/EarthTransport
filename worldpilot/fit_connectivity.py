"""Audit every merged endpoint. A graph cut edge is a connectivity risk, not a physical bridge."""
from collections import Counter, defaultdict
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def audit():
    source = read(ROOT.parent / "west/data/network.json")
    merged = read(ROOT / ".work/auto/network.json")
    for name in ("stations","links","airports"):
        assert source[name] == merged[name][:len(source[name])], "European catalogue changed: " + name
    spans = read(ROOT / ".work/auto/structures.json")
    eu = read(ROOT.parent / "adaptive/data/structures.json")
    assert spans[:len(eu)] == eu and all(e[0] >= len(source["links"]) for e in spans[len(eu):])
    sites, edges = merged["stations"], merged["links"]
    tagged = {e[0] for e in spans}
    assert tagged <= set(range(len(edges)))
    hubs = defaultdict(set)
    names = {s["uid"]:i for i,s in enumerate(sites)}
    assert len(names) == len(sites)
    for i,s in enumerate(sites):
        hubs[names[s["hub"]]].add(i)
    adj = [[] for s in sites]
    exits = set()
    for j,e in enumerate(edges):
        a,b = e["a"],e["b"]
        assert a!=b and sites[a]["hub"]==sites[b]["hub"]
        adj[a].append((b,j))
        adj[b].append((a,j))
        exits.update(((a,e["ns"],1),(b,e["ns"],-1)))
    assert len(exits)==2*len(edges) and all(adj)
    # Iterative low-link traversal, one start per design hub. Skipping the
    # incoming edge by ID preserves any parallel routes between the same sites.
    components, priority = [], []
    for root, group in hubs.items():
        assert root in group
        disc, low = {root:0}, {root:0}
        stack = [(root, None, iter(adj[root]))]
        cuts, links = set(),set()
        while stack:
            site, incoming, neighbors = stack[-1]
            step = next(neighbors, None)
            if step is None:
                stack.pop()
                if stack:
                    parent = stack[-1][0]
                    if low[site] > disc[parent]:
                        cuts.add(incoming)
                    low[parent] = min(low[parent], low[site])
                continue
            dest, edge = step
            if edge == incoming:
                continue
            links.add(edge)
            if dest in disc:
                low[site] = min(low[site],disc[dest])
            else:
                low[dest] = disc[dest] = len(disc)
                stack.append((dest,edge,iter(adj[dest])))
        assert group == disc.keys()
        if root >= len(source["stations"]):
            for j in sorted(cuts & tagged):
                a,b = sites[edges[j]["a"]],sites[edges[j]["b"]]
                priority.append(dict(index=j, region=a["country"], stations=[a["name"],b["name"]]))
        components.append(dict(hub=sites[root]["uid"],regions=dict(sorted(Counter(sites[i]["country"] for i in group).items())),
            sites=len(group),links=len(links),cutEdges=len(cuts),tagged=len(links & tagged),taggedCutEdges=len(cuts & tagged),
            european=root<len(source["stations"])))
    results = {}
    for label, european in (("europe",True),("international",False)):
        parts = [c for c in components if c["european"]==european]
        results[label] = dict(components=len(parts),**{k:sum(c[k] for c in parts)
                              for k in ("sites","links","tagged","cutEdges","taggedCutEdges")})
    assert sum(v["links"] for v in results.values()) == len(edges)
    assert sum(v["sites"] for v in results.values()) == len(sites)
    assert results["international"]["taggedCutEdges"] == len(priority)
    print(results)
    results["internationalCutEdgesWithSpans"] = sorted(priority,key=lambda p:p["index"])
    results.update(revision=merged["revision"],exits=len(exits),
                   details=sorted(components,key=lambda p:-p["sites"]))
    (ROOT/"results/fit-connectivity.json").write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n", encoding="utf8")


if __name__ == "__main__":
    audit()
