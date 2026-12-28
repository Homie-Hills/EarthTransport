"""Check what survived a server restart and what actually moved under steam."""

import json
import os
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def verify(profile, drive):
    local = (
        Path(os.environ["LOCALAPPDATA"]) / "EarthTransport"
        if drive.startswith("RailTerrainLocal")
        else Path("D:/VintageModding/EarthTransport")
    )
    directory = local / "DriveLab/VintageStoryLab" / drive
    directory /= read(directory / "session.json")["world"]
    suffix = "-restart" if profile.startswith("RailTerrainAutoRepair") else ""
    survey = read(root / "results" / f"{profile}{suffix}.json")
    motion = read(directory / "DriveTest/motion.json")
    runways = read(directory / "DriveTest/runways.json")
    log = (directory / "Logs/server-main.log").read_text(encoding="utf-8-sig", errors="replace")
    nodes, missing = map(
        int, re.search(r"\[DemandProbe\] Checked (\d+) saved nodes, missing (\d+)", log).groups()
    )
    release = (directory / "DriveTest/terrain.sha256").read_text().strip()
    results = {
        "profile": profile,
        "drive": drive,
        "zipSHA256": release,
        "serverErrors": log.count("[Error]"),
        "savedNodes": nodes,
        "missingNodes": missing,
        "runways": runways,
        "motion": motion,
    }
    automatic_fields = set()
    if "AutoFit" in drive or "AutoSurvey" in drive:
        # VP Airfields can build a nearby mapped runway while a rail request
        # loads its chunks. Require independent build evidence for every extra.
        from versions import trial_files
        archive = trial_files(profile)[0]
        version = Path(archive).stem.removeprefix("earthtransport_")
        catalogue = read(root / "results" / f"international-{version}.json")
        folder = local / "ScaleLab/VintageStoryLab" / profile
        source = folder / read(folder/"session.json")["world"] / "Logs/server-main.log"
        built = set(re.findall(r"\[vpairfields\] Platz (\d+,\d+) gebaut:", source.read_text(encoding="utf-8-sig",errors="replace")))
        automatic_fields = {f["code"] for f in catalogue["fields"] if f["Key"] in built}
        results["builtInSourceLog"] = sorted(automatic_fields)
        results["spans"] = read(directory / "DriveTest/spans.json")
        assert {(s["from"],s["to"]) for s in results["spans"]} == {(s["from"],s["to"]) for s in motion["runs"]}
    (root / "results" / f"{drive}.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(nodes, "saved nodes", missing, "missing")
    from versions import trial_files

    expected = read(trial_files(profile)[1])
    assert survey["testedZipSHA256"].lower() == release.lower() == expected["candidate"].lower()
    assert nodes == survey["railNodes"] and missing == results["serverErrors"] == 0
    airports = {r for r in survey["requests"] if ">" not in r}
    airports.update(automatic_fields)
    saved_airports = {r["airport"] for r in runways}
    for r in runways:
        print(r["airport"], r["n"], r["missing"], r["obstacles"])
        assert r["n"] == r["length"] * r["width"] and r["n"] > 0
        assert r["missing"] == r["obstacles"] == 0
    assert motion["final"] and not motion["error"]
    controls = {s["from"]: s for s in survey["nodeOffsets"]}
    count = sum(">" in s for s in survey["requests"])
    assert len(controls) == len(motion["runs"])
    distance = visits = 0
    for run in motion["runs"]:
        name = run["from"]
        section = controls.pop(name)
        assert run["to"] == section["to"] and run["segments"] == section["nodes"] + 1
        assert run["done"] and not run["error"] and run["side"] == 2 and run["loaded"] == run["segments"] + 1
        assert abs(run["speed"]) <= 0.05 and run["brake"] >= 0.9 and run["throttle"] == 0
        assert [leg["direction"] for leg in run["legs"]] == ["out", "return"]
        for leg in run["legs"]:
            assert leg["visited"] == run["segments"] and leg["stopDistance"] <= 10
            assert leg["topPressure"] > 0 and leg["waterUsed"] > 0 and leg["peak"] > 1
            if name in ("Mettlach", "Hojsova Stráž-Brčálník"):
                assert leg["covered"] > 0
            if name == "Hämerten":
                assert leg["river"] > 0
            if name == "元朗 Yuen Long":
                assert leg["openBelow"] > 0
            distance += leg["travel"]
            visits += leg["visited"]
    print(2 * len(motion["runs"]), "passes", round(distance), "blocks", visits, "segment visits")
    assert len(motion["runs"]) == count, "One or more requested lines could not be driven"
    assert saved_airports == airports and len(runways) == len(airports), airports ^ saved_airports


if __name__ == "__main__":
    verify(*sys.argv[1:])
