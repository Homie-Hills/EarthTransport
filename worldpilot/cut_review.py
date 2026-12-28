"""Review all critical sections. Keep planning, construction and steam claims distinct."""
from pathlib import Path
import json
import sys
import hashlib
import numpy as np
import shapely as sh
from fit_report import catalog, pair, read, ROOT, RESULTS, covers

WORK=ROOT/".work"


def plans(version):
    out=WORK/("replay-"+version)
    archive=WORK/"auto/dist"/("earthtransport_"+version+".zip")
    import zipfile
    with zipfile.ZipFile(archive) as f:
        assert f.read("EarthTransport.dll")== (out/"EarthTransport.dll").read_bytes()
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    source="europe-fit" if version=="0.11.9-fit" else "europe-stops"
    assert digest==read(RESULTS/(source+".json"))["candidate"].lower()
    data=[json.loads(s) for s in (out/"plans.ndjson").read_bytes().splitlines()]
    assert len(data)==649
    return {p["id"]:p for p in data}


def project(path):
    return [[round(16384+(x+169.25)*4007936/360,4),round(1001984-y*1001936/90,4)] for x,y in path]


def assemble():
    inventory=read(RESULTS/"critical-inventory.json")
    data=read(WORK/"auto/network.json")
    assert inventory["revision"]==data["revision"]
    lookup=catalog(WORK/"auto")
    before,after=[plans(v) for v in ("0.11.9-fit","0.11.20-stops")]
    assert set(after)==set(before)=={s["index"] for s in inventory["sections"]}
    rows=[]
    for section in inventory["sections"]:
        i=section["index"]
        a,b=before[i],after[i]
        assert a["ok"]<=b["ok"],i
        names=pair(*section["request"].split(" > "))
        key,spans=lookup[names]
        assert key==a["Key"]==b["Key"]
        assert all(a[k]==b[k] for k in ("step","a","b","livePortalDifference"))
        changed=a["points"]!=b["points"]
        state=("Grade unresolved" if not b["ok"] else "Recovered in model" if not a["ok"] else
               "Model changed" if changed else "Model unchanged")
        rows.append(dict(index=i,region=section["region"],request=section["request"],
                         guide=project(data["links"][i]["trace"]),spans=spans,prior=a["points"],now=b["points"],
                         live=None,previousDrive=bool(section["testedSeeds"]),status=state,impact=section["isolation"]["lostSitePairs"]))
    stats=dict(total=len(rows),modelBefore=sum(s["ok"] for s in before.values()),
               modelAfter=sum(s["ok"] for s in after.values()),driven=0,passes=0)
    return dict(stats=stats,rows=rows)


if __name__=="__main__":
    panel=assemble()
    print(panel["stats"])
    (WORK/"cut-preview.json").write_text(json.dumps(panel,ensure_ascii=False,separators=(",",":")),encoding="utf8")
