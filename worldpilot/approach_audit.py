"""Audit the station survey limits taken directly from the three packaged planners."""
from collections import Counter
from pathlib import Path
import json
import hashlib
import zipfile

PILOT=Path(__file__).resolve().parent
WORK=PILOT/".work"
RESULTS=PILOT/"results"


def read(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def limits(version):
    folder=WORK/("replay-"+version)
    package=WORK/"auto"/"dist"/("earthtransport_"+version+".zip")
    release=read(RESULTS/("europe-"+version.split("-")[1]+".json"))
    assert hashlib.sha256(package.read_bytes()).hexdigest()==release["candidate"].lower()
    with zipfile.ZipFile(package) as f:
        assert f.read("EarthTransport.dll")== (folder/"EarthTransport.dll").read_bytes()
    return read(folder/"plans.limits.json")


def main():
    all_bends,tagged,final=map(limits,("0.11.16-origin","0.11.17-clearpath","0.11.18-approach"))
    assert final==limits("0.11.20-stops")
    data=read(WORK/"auto/network.json")
    keys=["s{sid}_{sid}".format(**s) for s in data["stations"]]
    sites=dict(zip(keys,data["stations"],strict=True))
    names={k:v["name"] for k,v in sites.items()}
    degree=Counter(keys[e[side]] for e in data["links"] for side in ("a","b"))
    terminal_links=[e for e in data["links"] if min(degree[keys[e["a"]]],degree[keys[e["b"]]])==1]
    near_terminal={keys[e[side]] for e in terminal_links for side in ("a","b")}
    assert set(tagged)<=set(final)<=set(all_bends)
    default=[96,96,80,80]
    changed=[]
    for key in sorted(all_bends):
        a,b,c=all_bends[key],tagged.get(key,default),final.get(key,default)
        assert 8000000<=sites[key]["sid"]<9000000
        assert all(0<=x<=z<=y for x,y,z in zip(a,b,c,strict=True))
        if b!=c:
            assert key in near_terminal
            changed.append(dict(key=key,name=names[key],degree=degree[key],previous=b,now=c))
    affected={row["name"] for row in changed}
    observed={}
    for letter in "ABCD":
        requests=read(RESULTS/f"WestTerrainLocalAutoFitOrigin{letter}.json")["requests"]
        observed[letter]=sorted({name for req in requests for name in req.split(" > ")}&affected)
    assert sum(map(len,observed.values()))==2 and len(observed["C"])==2
    report=dict(counts=[len(m) for m in (all_bends,tagged,final)],sitesChanged=len(changed),
                revision=data["revision"],testedChanges=observed,limits=changed)
    print({k:v for k,v in report.items() if k!="limits"})
    (RESULTS/"critical-approaches.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
