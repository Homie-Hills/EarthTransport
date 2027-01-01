"""Check live samples and report offsets to the reference and the chosen shoreline."""
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from accuracy import metres, read
from ships.verify import check, clearances, group_berths, index, verify

BATCHES = [
    ("world", "wpi16300 wpi46770 wpi61560 wpi55060 wpi12970 wpi100 wpi31140 wpi53650 wpi63130 riga tallinn klaipeda"),
    ("world/second", "wpi53650 wpi63130 wpi3000 wpi4800 wpi7640 wpi50000 wpi30780"),
    ("world/shelf", "wpi3000 wpi4800 wpi53650 wpi63130"),
    ("world/coasts", "wpi4800 wpi63130 wpi53650 wpi3000 wpi47100 wpi12560 wpi56280 wpi57840 riga"),
    ("world/alternates", "wpi63130 wpi47100 wpi44340 wpi48142 wpi48349 wpi53282"),
]


def audit():
    ports = {p["id"]:p for prefix in ("","baltic/","world/")
             for p in read(ROOT/("data/"+prefix+"ports.json"))["ports"]}
    baseline = {d["id"]:d for d in read(ROOT/"results/baltic/ports.json")}
    evidence = [json.loads(s) for s in (ROOT/"data/world/evidence.jsonl").read_text(encoding="utf8").splitlines()]
    wpi = {"wpi"+str(p["index_no"]):(p["longitude"],p["latitude"]) for p in evidence}
    requested, observed = set(),set()
    latest = {}
    trials = 0
    lines = []
    for batch, inputs in BATCHES:
        path = ROOT/"results"/batch
        docks = read(path/"ports.json")
        clearances(docks)
        ships = index(read(path/"ships.json"),{d["id"] for d in docks})
        check(len(ships)==len(docks),"Missing vessel runs")
        if batch in {"world/shelf", "world/coasts", "world/alternates"}:
            readings = index(read(path/"depth.json"), {d["id"] for d in docks})
            check(len(readings)==len(docks), "Missing water survey data")
            for d in docks:
                r=readings[d["id"]]
                check(min(r["Approach"],r["Basin"]) >= r["required"] == d.get("clearance",4), "Depth mismatch")
                if d["length"]>140 or r["required"]==3:
                    check(sorted([r["width"],r["height"]])==[288,480], "Missing extended survey")
        keys = inputs.split()
        requested.update(keys)
        groups = group_berths(docks,keys,{k for k in keys if ports[k]["kind"]=="commercial"})
        for k in keys:
            p=ports[k]
            if groups[k]:
                observed.add(k)
            else:
                check(k not in observed, f"{k} stopped generating")
            site={a["ref"]:(a["lon"],a["lat"]) for a in p["candidates"]}
            local=[]
            original=[]
            for d in docks:
                if d["id"] not in groups[k]:
                    continue
                verify(d,ships[d["id"]],site)
                if batch=="world/alternates":
                    check("/ne" in d["source"],"Alternate location not exercised")
                if k not in wpi:
                    check(d==baseline[d["id"]],"Baltic layout changed")
                bank=(d["bankLon"],d["bankLat"])
                offset=metres(bank,site[d["source"]])
                check(offset < 4300,"Bank outside survey area")
                local.append(offset)
                trials += 1
                if k in wpi:
                    original.append(metres(bank,wpi[k]))
            latest[k] = (local,original)
            def values(ds):
                return ", ".join(f"{d:.0f}" for d in ds) or "—"
            lines.append(f"| {p['name']} ({p.get('country','LV')}) | {batch} | {len(local)} | {values(local)} | {values(original)} |")
    offsets = [x for local,_ in latest.values() for x in local]
    centres = [x for _,original in latest.values() for x in original]
    check(requested-observed=={"wpi63130"}, "Unexpected deferred sites")
    check(len(offsets)==46 and len(centres)==41 and trials==51,"Unexpected berth coverage")
    report=read(ROOT/"results/world/controls.json")
    for trial in ("second","coasts"):
        layout=read(ROOT/f"results/world/{trial}/layout.json")
        for field in ("seed","scale","baseline","europe","international"):
            check(report["layout"][field]==layout[field],f"Transport layout changed at {field}")
    coast = ROOT/"results/world/coasts"
    rail=read(coast/"rail.json")
    check(rail["nodeCount"]==36 and rail["missing"]==0, "Rail control failed alongside port survey")
    check(rail["checks"][1:]==report["controls"]["beforeAndAfter"], "Changed rail route or airport")
    check("0 pending, 4 placed, 0 unsuccessful" in rail["checks"][0], "Transport placement failed")
    built = read(coast/"ports.json")
    saved = index(read(coast/"restore.json"), {d["id"] for d in built})
    check(len(saved)==len(built)==11,"Missing restored berth")
    for d in built:
        row = saved[d["id"]]
        check(row["checks"] >= d["length"]*13 and row["mismatched"]==0, "Saved berth mismatch")
        check(row["clearance"] == d.get("clearance",4), "Saved clearance changed")
    control=report["controls"]
    check(control["missing"]==0 and control["checkedAfterRestart"]==control["initialNodes"]==control["restoredNodes"]==36,"Rail restart")
    check({d["id"] for d in report["savedDocks"]}=={d["id"] for d in read(ROOT/"results/world/ports.json")},"Incomplete save test")
    check(all(d["mismatched"]==0 for d in report["savedDocks"]),"Saved block mismatch")
    print(f"{len(observed)} of {len(requested)} distinct sites built. {trials} vessel checks passed across all trials. The latest test per site includes {len(offsets)} berths.")
    print(f"Median bank offset from selected survey point {statistics.median(offsets):.0f} m, max {max(offsets):.0f} m.")
    print(f"For {len(centres)} non-Baltic berths the median offset from the original WPI position was {statistics.median(centres):.0f} m, max {max(centres):.0f} m.")
    print("\n| Port | Trial | Berths | Bank to survey point (m) | Bank to original WPI (m) |")
    print("| --- | --- | ---: | ---: | ---: |")
    print(*lines,sep="\n")


if __name__=="__main__":
    audit()
