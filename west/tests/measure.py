"""Compare lines actually built by the server with their own guide traces."""
import argparse
import json
from pathlib import Path
import numpy as np
import shapely as sh
import os

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("profile")
parser.add_argument("--restart",action="store_true")
args=parser.parse_args()
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
base=Path("D:/VintageModding/EarthTransport/WestLab/VintageStoryLab")/args.profile
data=read(base/read(base/"session.json")["world"]/"DemandTest/result.json")
report={k:v for k,v in data.items() if k!="lines"}
assert data["revision"]==read(root/"data/network.json")["revision"]
report["sample"]=[]
for r in data["lines"]:
    if len(r["nodes"])<2: continue
    actual=sh.LineString([(n[0],n[2]) for n in r["nodes"]])
    trace=sh.LineString(r["trace"])
    points=sh.points(sh.get_coordinates(sh.segmentize(actual,4)))
    gaps=sh.distance(points,trace)
    sample={"from":r["from"],"to":r["to"],"samples":len(points),
            "median":round(float(np.median(gaps)),2),"p95":round(float(np.percentile(gaps,95)),2),
            "max":round(float(max(gaps)),2)}
    report["sample"].append(sample)
    print(sample)
name="demand-restart" if args.restart else "demand"
(root/"results"/(name+".json")).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
answers=[s for s in data["replies"] if s.startswith("/etroute")]
print(sum(" blocks" in x for x in answers),"/",len(answers),"directions",flush=True)
assert answers and all(" blocks" in x and "Unable" not in x for x in answers)
status=[x for x in data["replies"] if x.startswith("/etbuild status")][-1]
assert "0 pending" in status and "0 unsuccessful" in status
assert any(x.startswith("/etfind LZPP") and "Placed" in x for x in data["replies"])
assert len(answers)==6 and len(report["sample"])>=4
if args.restart:
    first=read(root/"results/demand.json")
    assert first["revision"]==report["revision"]
    assert report["checkedNodes"]==first["nodeCount"]>0 and report["missing"]==0
    assert not any(" | Queued " in x for x in data["replies"])
else:
    assert "12 placed" in status


