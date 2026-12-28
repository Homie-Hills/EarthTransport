"""Quantify alignment, classifications, connectivity and unresolved grades on identical heightfields."""
import hashlib
import json
import numpy as np
import shapely as sh
from cut_review import WORK, RESULTS, read, covers, assemble, plans


def metrics(points, trace, spans):
    a=np.asarray(points)
    rail=sh.LineString(a[:,:2])
    errors=sh.distance(sh.points(a[:,:2]),sh.LineString(trace))
    match=[]
    for k,path in spans:
        line=sh.LineString(path)
        n=int(np.ceil(line.length))
        target=sh.line_interpolate_point(line,(np.arange(n)+.5)/n,normalized=True)
        off=sh.distance(target,rail)
        inside=covers(a[:,:2],k,path)
        match.append(dict(kind=k,length=round(line.length,2),eligible=line.length>=(8 if k==1 else 5),
                          matched=int(inside.sum()),classified=int((inside & (a[:,2]==min(k,2))).sum()),
                          distance=round(float(np.median(off)),2),count=n,within5=int((off<=5).sum()),within10=int((off<=10).sum())))
    return dict(guideP50P95Max=np.percentile(errors,[50,95,100]).round(2).tolist(),spans=match)


def main():
    panel=assemble()
    old,new=[plans(v) for v in ("0.11.9-fit","0.11.20-stops")]
    rows=[]
    stats=panel["stats"]
    for r in panel["rows"]:
        i=r["index"]
        record=dict(index=i,request=r["request"],status=r["status"],step=new[i]["step"],fixedLevels=[new[i]["a"],new[i]["b"]],
                    differsFromOfflinePortals=new[i]["livePortalDifference"],previousReason=old[i]["reason"],
                    reason=new[i]["reason"],decisions=new[i]["notes"])
        for key in ("prior","now"):
            if r[key]:
                record[key]=metrics(r[key],r["guide"],r["spans"])
        rows.append(record)
    paired=[row for row in rows if "prior" in row and "now" in row]
    stats.update(paired=len(paired),gained=[r["index"] for r in rows if "prior" not in r and "now" in r],
                 lost=[r["index"] for r in rows if "prior" in r and "now" not in r],
                 changed=[r["index"] for r in rows if r["status"]=="Model changed"],
                 unresolved=[r["index"] for r in rows if "now" not in r],
                 portalDifferences=sum(r["differsFromOfflinePortals"] for r in rows))
    del stats["driven"],stats["passes"]
    for col in ("prior","now"):
        ss=[v for row in paired for v in row[col]["spans"]]
        stats[col]=dict(spans=len(ss),eligible=sum(v["eligible"] for v in ss),
                        classified=sum(v["eligible"] and v["classified"]>0 for v in ss),
                        withNearbyTrack=sum(v["matched"]>0 for v in ss),
                        **{k:sum(v[k] for v in ss) for k in ("within5","within10","count")})
    stats["classificationLosses"]=[r["index"] for r in paired if any(a["classified"]>b["classified"]
          for a,b in zip(r["prior"]["spans"],r["now"]["spans"]) if a["eligible"])]
    stats["offsetRegressions"]=[r["index"] for r in paired if any(a<b
          for a,b in zip(r["prior"]["guideP50P95Max"],r["now"]["guideP50P95Max"]))]
    assert not stats["lost"] and not stats["classificationLosses"]
    assert stats["modelAfter"]==649
    assert len(rows)==649 and sum(len(r["spans"]) for r in panel["rows"])==995
    scan=WORK/"heights.ndjson"
    data=[json.loads(l) for l in scan.read_bytes().splitlines()]
    assert len(data)==649 and {r["line"]["id"] for r in data}==set(new) and all(r["ready"] for r in data)
    stats["intervalRange"]=[min(d["step"] for d in data),max(d["step"] for d in data)]
    stats["terrainSamples"]=sum(d["nx"]*d["nz"] for d in data)
    print(stats)
    result=dict(description="Modeled RnR planner outputs. Both packages use identical server-sampled Earth surfaces and exits. No physical construction implied.",
                heightSHA256=hashlib.sha256(scan.read_bytes()).hexdigest(),oldZip=read(RESULTS/"europe-fit.json")["candidate"],
                newZip=read(RESULTS/"europe-stops.json")["candidate"],stats=stats,sections=rows)
    (RESULTS/"critical-model.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
