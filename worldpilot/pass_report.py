"""Link the 649 modeled sections to the exact in-game placement and saved motion evidence."""
import json
from collections import Counter
from fit_report import ROOT, RESULTS, read, trial, catalog, pair, direct
from fit_review import samples
from cut_review import assemble, WORK


def geom(measurement, row):
    current, _ = samples(measurement, row["guide"], row["spans"])
    alignment=[{key:o[key] for key in ("median","maximum","tested","within5","within10")} for o in current["spans"]]
    return current["path"],current["offsets"],alignment


def raw_data(build):
    from fit_report import profile_dir
    d=profile_dir(build)
    return read(d/read(d/"session.json")["world"]/"DemandTest/result.json")


def collect(builds):
    panel=assemble()
    checks=read(RESULTS/"critical-model.json")
    profile=read(RESULTS/"europe-stops.json")
    candidate=profile["candidate"].lower()
    assert checks["newZip"].lower()==candidate
    assert read(RESULTS/"europe-fit.json")["match"]==profile["match"]
    assert read(RESULTS/"international-0.11.9-fit.json")==read(RESULTS/"international-0.11.20-stops.json")
    graph=read(RESULTS/"fit-connectivity.json")
    assert graph["exits"]==52910 and graph["international"]["taggedCutEdges"]==649
    assert read(RESULTS/"connectivity.json")["overLimit"]==0
    assert graph["revision"]==read(RESULTS/"critical-inventory.json")["revision"]
    rows={pair(*r["request"].split(" > ")):r for r in panel["rows"]}
    for item in panel["rows"]:
        item["regressed"]=item["index"] in checks["stats"]["offsetRegressions"]
    model={s["index"]:s for s in checks["sections"]}
    lookup=catalog(WORK/"auto")
    scope=set()
    comparison=[]
    def load_previous(variants,seed):
        previous,saved_before,prior_profiles={},{},{}
        for v in variants:
            record=read(RESULTS/("RailTerrainLocalAutoFit"+v+".json"))
            assert record["zipSHA256"].lower()==checks["oldZip"].lower()
            ref="WestTerrainLocalAutoFit"+v
            survey=trial(ref+":"+ref.replace("West","Rail"),{},lookup,RESULTS)
            assert not survey["problems"] and not any(t["failures"] for t in survey["sections"])
            assert survey["seed"]==seed and survey["zipSHA256"].lower()==checks["oldZip"].lower()
            prior_profiles.update({t["pair"]:t for t in survey["sections"]})
            saved_before.update({pair(r["from"],r["to"]):r["nodes"] for r in raw_data("WestTerrainLocalAutoFit"+v)["lines"]})
            previous.update({pair(r["from"],r["to"]):r for r in record["spans"]})
        return previous,saved_before,prior_profiles
    previous,saved_before,prior_profiles=load_previous("LM",715191)
    old_build="WestTerrainLocalAutoFitPriorA"
    prior=read(RESULTS/(old_build+".json"))
    assert prior["testedZipSHA256"].lower()==checks["oldZip"].lower()
    recorded={pair(l["from"],l["to"]):l["nodes"] for l in raw_data(old_build)["lines"]}
    old_routes={pair(*s.split(" > ")) for s in prior["requests"]}
    assert len(recorded)==8 and len(old_routes)==10
    missed=old_routes-set(recorded)
    attempts=[]
    for tag in ("PriorA","CriticalA","CriticalB","CriticalC","CriticalD","ReliefA","CaptureA","PassA","PassB","PassC","YardSingle","SpacingSingle","OriginA","OriginB","OriginC","OriginD","ClearPathA","ClearPathB","ClearPathC","ApproachA","ApproachB","ApproachC","ApproachD","FallbackA","FallbackB","FallbackC"):
        name="WestTerrainLocalAutoFit"+tag
        before=read(RESULTS/(name+".json"))
        failures=[]
        for request in before["requests"]:
            a,b=request.split(" > ")
            if not (direct(before["routes"],a,b) and direct(before["routes"],b,a)):
                failures.append(request)
        attempts.append(dict(profile=name,status=before["status"],failed=failures))
    totals=dict(archiveSHA256=candidate,sections=0,passes=0,critical=0,nodes=0,visits=0,distance=0,
                samples=0,controls=[],sameBaselineNodes=[],recovered=[],newlyDriven=[],changesCovered=[],sameNodes=[],changedNodes=[],otherInternational=[])
    audited=[]
    seedScope=set()
    originalScope=set()
    for suffix in builds:
        build,drive="WestTerrainLocalAutoFit"+suffix,"RailTerrainLocalAutoFit"+suffix
        test=read(RESULTS/(build+".json"))
        saved=read(RESULTS/(drive+".json"))
        second=suffix=="StopsD"
        if second:
            assert len(scope)==52 and totals["critical"]==43 and len(previous)==21 and set(previous)<=scope
            originalScope=scope.copy()
            previous,saved_before,prior_profiles=load_previous("N",825293)
        assert test["seed"]==(825293 if second else 715191) and all(test[k] for k in ("loreOff","storyOff","ruinsOff"))
        assert all(v["sameTrace"] and v["sameNodes"] for v in test["controlLines"].values())
        totals["controls"].extend(test["controlLines"])
        proof=trial(build+":"+drive,{},lookup,RESULTS)
        assert proof["zipSHA256"].lower()==candidate and not proof["problems"],proof["problems"]
        assert proof["probeAvailable"] and proof["saved"]["missing"]==0
        totals["nodes"]+=proof["saved"]["checked"]
        totals["distance"]+=sum(l["travel"] for r in saved["motion"]["runs"] for l in r["legs"])
        built={pair(l["from"],l["to"]):l for l in raw_data(build)["lines"]}
        probes={pair(r["from"],r["to"]):r for r in saved["spans"]}
        for r in proof["sections"]:
            names=r["pair"]
            sample=(test["seed"],names)
            assert sample not in seedScope and all(r["routes"]) and r["passes"]==2 and not r["failures"],(names,r["failures"])
            seedScope.add(sample)
            scope.add(names)
            totals["sections"]+=1
            totals["passes"]+=2
            totals["visits"]+=sum(l["visited"] for l in r["legs"])
            probe=probes[names]
            totals["samples"]+=len(probe["points"])
            r.pop("comparison",None)
            if names in previous:
                before=saved_before[names]
                flag="sameNodes" if before==built[names]["nodes"] else "changedNodes"
                totals[flag].append(" > ".join(names))
                assert r["key"]==prior_profiles[names]["key"]
                before=prior_profiles[names]
                def extract(s):
                    return dict(grade=s["grade"],totals=s["totals"],p50p95Max=s["ownGuideOffsets"]["median_p95_max"],
                                classified=[v["classified"] for v in s["spans"]],
                                signals=[v["finalRail"]["proxy"] for v in s["spans"]])
                a,b=extract(before),extract(r)
                r["sameSavedPath"]=[p[:3] for p in previous[names]["points"]]==[p[:3] for p in probe["points"]]
                comparison.append(dict(seed=test['seed'],pair=names,identicalRail=r["sameSavedPath"],prior=a,now=b))
            if names not in rows:
                assert names in previous
                if not second and not any(s in test["controlLines"] for s in names):
                    totals["otherInternational"].append(" > ".join(names))
                continue
            row=rows[names]
            path,offsets,alignment=geom(probe,row)
            medians=[o["median"] for o in alignment]
            r["alignment"]=alignment
            idx=row["index"]
            r.update(index=idx,guideP50P95Max=offsets,spanMedianDistance=medians)
            totals["critical"]+=1
            if names in previous:
                _,r["previousGuideP50P95Max"],r["previousAlignment"]=geom(previous[names],row)
                r["previousSpanMedianDistance"]=[o["median"] for o in r["previousAlignment"]]
            if second and names in originalScope:
                row["repeated"]=True
                continue
            if not row["previousDrive"]:
                totals["newlyDriven"].append(idx)
            if row["status"] in ("Model changed","Recovered in model"):
                totals["changesCovered"].append(idx)
            row.update(seed=test['seed'],live=[p+[int(q[3])+2*int(q[4])+4*int(q[5])] for p,q in zip(path,probe["points"],strict=True)],
                       actual=[r["totals"]["tunnel"],r["totals"]["trestle"]],
                       evidence=[dict(**distance,supported=(v['state']=='plannerAndSection' and v['finalRail']['proxy']>0),short=v['state']=='belowMinimum',**v["finalRail"]) for distance,v in zip(alignment,r["spans"],strict=True)],
                       status="Placed and driven")
            if names in missed:
                totals["recovered"].append(idx)
            if names in recorded and built[names]["nodes"]==recorded[names]:
                totals["sameBaselineNodes"].append(idx)
            if not second:r["modeledGuideP50P95Max"]=model[idx]["now"]["guideP50P95Max"]
        audited.append(proof)
    for a in attempts:
        a["retested"]=[s for s in a["failed"] if pair(*s.split(" > ")) in scope]
        assert a["retested"]==a["failed"],a
    assert len(totals["controls"])==4 and old_routes<=scope
    totals.update(distinct=len(scope),distinctCritical=len(set(rows)&scope))
    if "StopsD" in builds:
        assert len(scope)==54 and len(seedScope)==61 and totals["critical"]==51
        assert len(previous)==5 and all((825293,s) in seedScope for s in previous)
    else:
        assert len(previous)==21 and set(previous)<=scope and len(scope)==52 and totals["critical"]==43
    spans=[s for t in audited for r in t["sections"] if "index" in r for s in r["spans"]]
    live_rows=[row for row in rows.values() if row["live"]]
    unique=[s for row in live_rows for s in row["evidence"]]
    totals["displayed"]=dict(traces=len(live_rows),spans=len(unique),eligible=sum(not s["short"] for s in unique),
                             supported=sum(s["supported"] for s in unique),
                             **{k:sum(s[k] for s in unique) for k in ("tested","within5","within10")})
    paired=[r for t in audited for r in t["sections"] if "previousAlignment" in r]
    totals["pairedCriticalRuns"]=len(paired)
    for group in ("previousAlignment","alignment"):
        totals[group]={k:sum(s[k] for r in paired for s in r[group]) for k in ("tested","within5","within10")}
    assert totals["alignment"]["tested"]==totals["previousAlignment"]["tested"]
    totals["criticalSpans"]=dict(Counter(s["state"] for s in spans))
    totals["criticalSignals"]=dict(Counter(s["kind"] for s in spans if s["finalRail"]["proxy"]))
    totals["criticalWithSimilarSignal"]=dict(Counter(s["kind"] for s in spans if s["state"]=="plannerAndSection" and s["finalRail"]["proxy"]))
    assert set(totals["changesCovered"])==set(checks["stats"]["gained"]+checks["stats"]["changed"])
    assert len(comparison)==(26 if "StopsD" in builds else 21)
    totals["pairedSavedRailsIdentical"]=sum(r["identicalRail"] for r in comparison)
    for k in ("prior","now"):
        totals[k+"Paired"]=dict(
            tunnelBlocks=sum(r[k]["totals"]["tunnel"] for r in comparison),
            deckBlocks=sum(r[k]["totals"]["trestle"] for r in comparison),
            supported=sum(bool(n and m) for r in comparison for n,m in zip(r[k]["classified"],r[k]["signals"],strict=True)),
            eligible=sum(n is not None for r in comparison for n in r[k]["classified"]))
    def matches(record):
        return {i for i,(n,m) in enumerate(zip(record["classified"],record["signals"],strict=True)) if n and m}
    def paired_change(rows):
        return [{"pair":r["pair"],"seed":r["seed"],"gained":sorted(matches(r["now"])-matches(r["prior"])),
                 "lost":sorted(matches(r["prior"])-matches(r["now"]))} for r in rows if matches(r["now"])!=matches(r["prior"])]
    totals["pairedChanges"]=paired_change(comparison)
    experiment=read(RESULTS/"critical-before-fallback.json")
    assert experiment["totals"]["archiveSHA256"]==read(RESULTS/"europe-approach.json")["candidate"].lower()
    totals["earlierPairedChanges"]=paired_change(experiment["comparison"])
    assert not any(r["lost"] for r in totals["pairedChanges"]),totals["pairedChanges"]
    saves=read(RESULTS/"RailTerrainLocalAutoFitStopsC.json")
    assert saves["zipSHA256"].lower()==candidate
    runway=next(s for s in saves["runways"] if s["airport"]=="VCBI")
    assert runway["airport"]=="VCBI" and runway["n"]==9380
    assert all(f['n']==f['length']*f['width'] and not (f['missing'] or f['obstacles']) for f in saves['runways'])
    totals["distance"]=round(totals["distance"],1)
    panel["stats"].update(driven=totals["distinctCritical"],passes=2*totals["critical"])
    return panel,dict(totals=totals,attempts=attempts,comparison=comparison,trials=audited,runways=saves['runways'])


def main():
    panel,result=collect(["StopsA","StopsB","StopsC","StopsD"])
    print(result["totals"])
    (RESULTS/"critical-live.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    template=(ROOT/"critical.in.html").read_text(encoding="utf8")
    payload=json.dumps(panel,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    (ROOT/"Critical.html").write_text(template.replace("__DATA__",payload),encoding="utf8")


if __name__=="__main__":
    main()
