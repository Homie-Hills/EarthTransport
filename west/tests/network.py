"""Validate the assembled plan, its audit and the packaged mod together."""
import json
from pathlib import Path
import zipfile
import networkx as nx
from collections import Counter

root=Path(__file__).resolve().parents[1]
def read(path):
    return json.loads((root/path).read_bytes())

doc=read("data/network.json")
audit=read("results/catalog.json")
assert audit["network"]==doc["revision"] and audit["mode"]=="full" and not audit["errors"]
stations=doc["stations"]
names={s["name"]:i for i,s in enumerate(stations)}
g=nx.Graph()
g.add_nodes_from(range(len(stations)))
for e in doc["links"]:
    g.add_edge(e["a"],e["b"])
assert min(dict(g.degree).values())>=1
assert max(dict(g.degree).values())<=4
assert len(g.edges)==len(doc["links"])
core=nx.node_connected_component(g,names["Rīga Centrālā"])
crossings=Counter()
for a,b in g.edges:
    pair=sorted((stations[a]["country"],stations[b]["country"]))
    if pair[0]!=pair[1]:
        assert a in core and b in core
        crossings["-".join(pair)]+=1
for pair in ["CZ-DE","CZ-PL","CZ-SK","DE-PL","PL-SK"]:
    assert crossings[pair]>0
targets=("Berlin Hauptbahnhof","München Hauptbahnhof","Hamburg Hauptbahnhof","Köln Hauptbahnhof",
         "Frankfurt (Main) Hauptbahnhof","Dresden Hbf","Frankfurt (Oder)","Garmisch-Partenkirchen",
         "Niebüll","Bad Brambach","Plesná","Praha hlavní nádraží","Brno hlavní nádraží",
         "Ostrava hlavní nádraží","Bratislava hlavná stanica","Žilina osobná stanica","Košice")
distances=nx.single_source_shortest_path_length(g,names["Rīga Centrālā"])
routes={t:distances[names[t]] for t in targets}
counts={}
for tag in doc["countries"]:
    ids=[i for i,s in enumerate(stations) if s["country"]==tag and s["kind"] not in ("loop","border")]
    counts[tag]=dict(named=len(ids),reachable=sum(i in core for i in ids),
                     airfields=sum(a["country"]==tag for a in doc["airports"]))
with zipfile.ZipFile(root/"dist/earthtransport_0.10.0.zip") as z:
    assert not z.testzip()
    assert json.loads(z.read("modinfo.json"))["version"]=="0.10.0"
    assert not any("check" in k.lower() or "probe" in k.lower() for k in z.namelist())
    dll=z.read("EarthTransport.dll")
    for f in ("network","facilities","surveys"):
        assert (root/"data"/(f+".json")).read_bytes() in dll
out=dict(revision=doc["revision"],countries=counts,components=nx.number_connected_components(g),
         crossings=crossings,sectionCountsFromRiga=routes,railSections=len(g.edges))
print(counts,crossings)
(root/"results/connectivity.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
