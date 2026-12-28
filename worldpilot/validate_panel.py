"""Require actual bidirectional connectivity for every sampled route, including recovered jobs.

The failed first trial is kept as evidence. A newer placement can cover a missing route
or runway on the SAME seed. A different seed cannot satisfy this check.
"""

from collections import Counter

from accuracy import ROOT, capture, read, write
from regression import lines_by_name


def validate():
    versions = ["0.11.2-auto", "0.11.3-highlands", "0.11.4-clearance"]
    a, b, c = [read(ROOT / "results" / f"international-{v}.json") for v in versions]
    assert c == read(ROOT / "results/international-0.11.5-survey.json")
    assert c == read(ROOT / "results/international-0.11.6-rejoin.json")
    assert c == read(ROOT / "results/international-0.11.7-columns.json")
    assert a == b and b["stations"] == c["stations"] and b["links"] == c["links"]
    assert len(a["fields"]) == len(c["fields"]) == 12
    moved = {
        x["code"]: [y["CenterX"] - x["CenterX"], y["CenterZ"] - x["CenterZ"]]
        for x, y in zip(a["fields"], c["fields"])
        if x != y
    }
    assert set(moved) == {"FDMS", "VCBI"}
    results = ROOT / "results"
    groups = ["A", "C", "HighD", "HighE", "HighClearF"]
    trials = [("WestTerrainAuto" + tag,
               "RailTerrainLocalAutoHighE3" if tag == "HighE" else "RailTerrainAuto" + tag)
              for tag in groups]
    repair = "RailTerrainAutoRepairH"
    trials.append((repair, repair))
    trials.append(("WestTerrainLocalAutoRepairJ", "RailTerrainLocalAutoRepairJ"))
    requested = set()
    failed = []
    finished = Counter()
    runway_requested = set()
    verified_airports = {}
    summary = {}
    for build, drive in trials:
        suffix = "-restart" if build == repair else ""
        survey = read(results / (build + suffix + ".json"))
        assert survey["finalBuild"] and survey["scale"] == 10 and not survey["serverErrors"]
        assert all(survey[key] for key in ("loreOff", "ruinsOff", "storyOff"))
        assert survey["status"].startswith("0 pending")
        seed = survey["seed"]
        src = lines_by_name(build)
        evidence = read(results / (drive + ".json"))
        assert evidence["profile"] == build and evidence["savedNodes"] == survey["railNodes"]
        assert not evidence["missingNodes"] and not evidence["serverErrors"]
        assert survey["testedZipSHA256"].lower() == evidence["zipSHA256"].lower()
        motion = evidence["motion"]
        assert motion["final"] and not motion["error"]
        runs = motion["runs"]
        assert len(survey["nodeOffsets"]) == len(src) == len(runs)
        assert len(survey["sections"]) == len(src)
        if build == repair:
            # The original log is immutable. Re-test the failed endpoints and all of the
            # original nodes, without crediting the earlier failed connection as a pass.
            prior = survey["geometrySource"]
            old = read(results / (prior + ".json"))
            assert old["sections"] == survey["sections"] and lines_by_name(prior) == src
            assert old["railNodes"] == survey["checkedSavedNodes"] == survey["railNodes"]
            assert survey["missingSavedNodes"] == 0
            assert all(s["gaps"] == 0 for s in old["sections"].values())
            bad = [k for k, s in old["sections"].items() if s["missing"]]
            assert bad == ["n8000261_8000261_8000270"]
            assert any(bad[0] in s and "end joined to the portal" in s for s in survey["repairLog"])
            assert any("Verified reciprocal pilot portals " + bad[0] in s for s in survey["repairLog"])
            no_route = [s for s in old["routes"] if "No route" in s]
            assert len(no_route) == 2 and all("Hall's Creek" in s for s in no_route)
            failed.append([prior, seed, "Hall's Creek", "Rinadeena"])
        else:
            assert all(s.get("missing") == s.get("gaps") == 0 for s in survey["sections"].values())
        if build.endswith("RepairJ"):
            assert src == lines_by_name(repair), "Repaired and fresh railway geometries differ"
            assert len(survey["controlLines"]) == 1
            assert all(s["sameNodes"] and s["sameTrace"] for s in survey["controlLines"].values())
        if build.endswith("AutoA"):
            assert len(survey["controlLines"]) == 4
            assert all(s["sameNodes"] and s["sameTrace"] for s in survey["controlLines"].values())

        def pair(a, b, seed=seed):
            return (seed, *sorted([a, b]))

        for request in survey["requests"]:
            if " > " in request:
                key = pair(*request.split(" > "))
                requested.add(key)
                if key not in {pair(line["from"], line["to"]) for line in src.values()}:
                    failed.append([build, *key])
            else:
                runway_requested.add((seed, request))
                if not any(t["airport"] == request for t in evidence["runways"]):
                    failed.append([build, seed, request])
        for field in evidence["runways"]:
            code = field["airport"]
            assert code in survey["requests"]
            assert any(
                line.startswith("/etfind " + code + " | ") and "Placed" in line for line in survey["fields"]
            )
            assert field["n"] == field["width"] * field["length"] > 0
            assert field["obstacles"] == field["missing"] == 0
            verified_airports[(seed, code)] = field["length"]
        distance = visits = 0
        for run in runs:
            a, b = run["from"], run["to"]
            assert src[a]["to"] == b and len(src[a]["nodes"]) + 1 == run["segments"]
            for start, end in ((a, b), (b, a)):
                assert any(
                    route.startswith("/etroute " + start + " > " + end + " | ") and " · direct · " in route
                    for route in survey["routes"]
                )
            assert (
                run["done"] and not run["error"] and run["side"] == 2 and run["loaded"] == run["segments"] + 1
            )
            assert abs(run["speed"]) <= 0.05 and run["brake"] >= 0.9 and run["throttle"] == 0
            assert [leg["direction"] for leg in run["legs"]] == ["out", "return"]
            for leg in run["legs"]:
                assert leg["visited"] == run["segments"] and leg["stopDistance"] <= 10
                assert leg["waterUsed"] > 0 and leg["peak"] > 1 and leg["topPressure"] > 0
                if a in ("Mettlach", "Hojsova Stráž-Brčálník"):
                    assert leg["covered"] > 0
                if a == "Hämerten":
                    assert leg["river"] > 0
                if a == "元朗 Yuen Long":
                    assert leg["openBelow"] > 0
                distance += leg["travel"]
                visits += leg["visited"]
            finished[pair(a, b)] += 1
        summary[build] = {
            "seed": seed,
            "status": survey["status"],
            "passes": 2 * len(runs),
            "distance": round(distance, 1),
            "segments": visits,
            "nodes": evidence["savedNodes"],
            "pavement": sum(t["n"] for t in evidence["runways"]),
        }
    capture(list(reversed(trials)))
    missing = sorted(requested - set(finished))
    unbuilt = sorted(runway_requested - set(verified_airports))
    doc = {
        "runs": summary,
        "initialFailures": failed,
        "missingRoutes": missing,
        "missingAirports": unbuilt,
        "airportMoves": moved,
        "runways": sorted([*k, v] for k, v in verified_airports.items()),
        "uniqueSections": len({k[1:] for k in finished}),
        "seedSectionPairs": len(finished),
        "uniqueAirports": len({k[1] for k in verified_airports}),
        "totals": {
            key: sum(item[key] for item in summary.values())
            for key in ("passes", "distance", "segments", "nodes", "pavement")
        },
    }
    print(doc)
    write("validation.json", doc)
    assert set(finished) == requested and set(verified_airports) == runway_requested


if __name__ == "__main__":
    validate()
