"""Generate a self-contained comparison from successful drives and their frozen OSM guides."""
from pathlib import Path
import json
import numpy as np
import shapely as sh
from fit_report import pair, read, ROOT, RESULTS, covers


def index_drive(t):
    saved = read(RESULTS / (t["drive"] + ".json"))
    assert saved["zipSHA256"].lower() == t["zipSHA256"].lower()
    assert saved["missingNodes"] == saved["serverErrors"] == 0
    assert all(run["side"] == 2 and not run["error"] for run in saved["motion"]["runs"])
    return {pair(s["from"], s["to"]): s for s in saved["spans"]}


def samples(record, guide, spans):
    pts = np.asarray(record["points"])
    xz = pts[:, [0, 2]]
    rail = sh.LineString(xz)
    offsets = sh.distance(sh.points(xz), sh.LineString(guide))
    result = {
        "path": pts[:, :3].round(2).tolist(),
        "offsets": np.percentile(offsets, [50, 95, 100]).round(2).tolist(),
        "distance": round(float(record["length"]), 1),
    }
    observations = []
    for kind, path in spans:
        # Sample in the reverse direction as well. A route that merely crosses
        # a tunnel transversally may produce a short match without following it.
        mapped = sh.LineString(path)
        # Uniform midpoints avoid sampling more densely on curves with many OSM vertices.
        n = int(np.ceil(mapped.length))
        targets = sh.line_interpolate_point(mapped, (np.arange(n) + 0.5) / n, normalized=True)
        d = sh.distance(targets, rail)
        inside = covers(xz, kind, path)
        signal = pts[:,3] > 0 if kind == 1 else (pts[:,4] + pts[:,5]) > 0
        observations.append({
            "median": round(float(np.median(d)), 2),
            "maximum": round(float(np.max(d)), 2),
            "tested": n, "within5": int((d<=5).sum()), "within10": int((d<=10).sum()),
            "indices": np.flatnonzero(inside & signal).tolist(),
        })
    result["spans"] = observations
    return result, offsets


def main():
    report = read(RESULTS / "fit.json")
    summary = report["summary"]
    assert not any(summary[k] for k in ("invalidTrials", "invalidReferences", "failures", "previewTrials", "noBaseline"))
    guides = {}
    for s in read(RESULTS / "traces.json"):
        if s["passes"] == 2:
            guides.setdefault((s["seed"], pair(s["start"], s["end"])), s)
    refs = {(t["seed"], key): r for t in report["references"] for key, r in index_drive(t).items()}
    assert read(RESULTS/"international-0.11.7-columns.json") == read(RESULTS/"international-0.11.9-fit.json")
    graph = read(RESULTS/"connectivity.json")
    assert (graph["reachable"], graph["sections"], graph["components"], graph["overLimit"]) == (2275,2261,24,0)
    old = {}
    for t in report["references"]:
        assert t["zipSHA256"].lower() == read(RESULTS/"europe-sampling.json")["candidate"].lower()
        for row in t["sections"]:
            assert row["before"] == row["after"] and not row["losses"]
            assert row["oldTotals"]["section"] == row["totals"]["length"]
            assert all(row["oldTotals"][kind] == row["totals"][kind] for kind in ("tunnel","trestle"))
            for s in row["spans"]:
                if s["state"] != "belowMinimum":
                    assert all(s[k]==s["before"][k] for k in ("classified","matched"))
            old[t["seed"], tuple(row["pair"])] = row["totals"]
    rows = []
    seen = set()
    matched_rail = [[], []]
    stats = {"seeds": sorted(set(t["seed"] for t in report["trials"])),
             "uniqueLines": len({k[1] for k in guides}), "pairedDrives": len(refs),
             "nodes": 0, "segmentVisits": 0, "kiloblocks": 0, "samples": 0}
    archive = read(RESULTS / "europe-fit.json")["candidate"].lower()
    controls = set()
    for t in report["trials"]:
        assert t["zipSHA256"].lower() == archive
        test = read(RESULTS / (t["build"] + ".json"))
        assert all(test[k] for k in ("ruinsOff", "storyOff", "loreOff", "finalBuild"))
        assert test["testedZipSHA256"].lower() == archive
        assert all(v["sameTrace"] and v["sameNodes"] for v in test["controlLines"].values())
        controls.update(test["controlLines"])
        stats["nodes"] += t["saved"]["checked"]
        records = index_drive(t)
        motion = read(RESULTS / (t["drive"] + ".json"))["motion"]
        stats["kiloblocks"] += sum(leg["travel"] for r in motion["runs"] for leg in r["legs"]) / 1000
        for r in t["sections"]:
            key = t["seed"], tuple(r["pair"])
            assert key not in seen and r["passes"] == 2 and all(r["routes"])
            for span in r["spans"]:
                if span["state"] == "belowMinimum":
                    continue
                assert span["classified"] >= span["before"]["classified"], (key, span)
            seen.add(key)
            ref = guides[key]
            record = records[key[1]]
            row = {"region": ref["region"], "label": record["from"] + " → " + record["to"],
                   "seed": t["seed"], "trace": ref["trace"], "spans": r["spans"],
                   "grade": r.get("grade"), "priorGrade": r.get("priorGrade"),
                   "mapped": ref["spans"], "totals": r["totals"], "losses": r["losses"]}
            stats["segmentVisits"] += sum(leg["visited"] for leg in r["legs"])
            row["now"], offset = samples(record, ref["trace"], ref["spans"])
            stats["samples"] += len(offset)
            if key in refs:
                row["before"], previous = samples(refs[key], ref["trace"], ref["spans"])
                row["oldTotals"] = old[key]
                matched_rail[0].extend(previous)
                matched_rail[1].extend(offset)
                for idx, sp in enumerate(row["spans"]):
                    assert len(row["before"]["spans"][idx]["indices"]) == sp["priorRail"]["proxy"]
                    assert len(row["now"]["spans"][idx]["indices"]) == sp["finalRail"]["proxy"]
            rows.append(row)
    assert len(controls) == 4
    coverage = read(RESULTS/"fit-connectivity.json")
    critical = {tuple(sorted(entry["stations"])) for entry in coverage["internationalCutEdgesWithSpans"]}
    assert len(critical) == coverage["international"]["taggedCutEdges"]
    stats["testedCriticalSections"] = sorted(critical & {k[1] for k in seen})
    stats["europeanControls"] = sorted(controls)
    stats["zipSHA256"] = archive
    assert seen == set(guides) and set(refs) <= seen
    assert len(rows) == summary["sampledSections"] == summary["steamBoth"] == summary["directBoth"]
    stats.update(railOffsets=[np.percentile(values, [50, 95, 100]).round(2).tolist() for values in matched_rail],
                 kiloblocks=round(stats["kiloblocks"], 3), passes=2*len(seen))
    assert len(refs) == 10 and len(seen) == 26
    audit = {"totals": stats, "paired": []}
    paired_spans = [(r, i) for r in rows if "before" in r for i, s in enumerate(r["spans"]) if s["state"] != "belowMinimum"]
    stats["spanComparison"] = {}
    for group in ("all", "tunnel", "bridge", "viaduct"):
        selection = [(r,i) for r,i in paired_spans if group in ("all",r["spans"][i]["kind"])]
        part = {"eligible": len(selection)}
        for col in ("before", "now"):
            total = {k:sum(r[col]["spans"][i][k] for r,i in selection) for k in ("tested","within5","within10")}
            source = "priorRail" if col == "before" else "finalRail"
            total["withSignal"] = sum(r["spans"][i][source]["proxy"]>0 for r,i in selection)
            total["classified"] = sum((r["spans"][i]["before"] if col == "before" else r["spans"][i])["classified"]>0 for r,i in selection)
            part[col] = total
        stats["spanComparison"][group] = part
    for row in rows:
        if "before" not in row:
            continue
        compare = {"route": row["label"], "grade": [row["priorGrade"], row["grade"]], "spans": []}
        for col in ("before", "now"):
            compare[col] = row[col]["offsets"]
        for i, sp in enumerate(row["spans"]):
            if sp["state"] == "belowMinimum":
                continue
            compare["spans"].append(dict(kind=sp["kind"], length=sp["length"],
                medianDistance=[row[col]["spans"][i]["median"] for col in ("before","now")],
                longestRun=[sp["priorRail"]["longestProxyRun"],sp["finalRail"]["longestProxyRun"]],
                signal=[sp["priorRail"]["proxy"],sp["finalRail"]["proxy"]],
                classified=[sp["before"]["classified"],sp["classified"]]))
        audit["paired"].append(compare)
    (RESULTS/"fit-summary.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print({k:v for k,v in stats.items() if k not in ("testedCriticalSections","spanComparison")})
    print(stats["spanComparison"]["all"])
    payload = json.dumps(dict(stats=stats, rows=rows), ensure_ascii=False, separators=(",",":")).replace("<","\\u003c")
    page = (ROOT/"crossings.in.html").read_text(encoding="utf8")
    (ROOT/"Crossings.html").write_text(page.replace("__DATA__",payload), encoding="utf8")


if __name__ == "__main__":
    main()
