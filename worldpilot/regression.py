"""Evaluate combined server placement and compare a fresh trial with the 1:10 European controls."""

import json
import sys
from pathlib import Path

from report import ROOT, hong_kong_record, inspect, offsets, profile_dir, read


def result(profile):
    d = profile_dir(profile)
    return read(d / read(d / "session.json")["world"] / "DemandTest/result.json")


def lines_by_name(profile):
    return {r["from"]: r for r in result(profile)["lines"]}


def main(profile):
    if not profile.startswith(("WestTerrain", "RailTerrainAutoRepair")) or Path(profile).name != profile:
        raise ValueError("Use a terrain trial")
    automatic = "Auto" in profile
    from versions import trial_files

    release, comparison = trial_files(profile)
    record = inspect(profile, release)
    record["nodeOffsets"] = offsets(profile)
    record["VHHH"] = hong_kong_record(profile) if "VHHH" in record["requests"] else None
    lines = lines_by_name(profile)
    original = lines_by_name("WestBore10")
    record["controlLines"] = {
        name: {
            "sameNodes": name in lines and lines[name]["nodes"] == line["nodes"],
            "sameTrace": name in lines and lines[name]["trace"] == line["trace"],
        }
        for name, line in original.items()
        if any(name in s for s in record["requests"])
    }
    path = (
        profile_dir(profile) / read(profile_dir(profile) / "session.json")["world"] / "Logs/server-main.log"
    )
    import re

    record["seed"] = int(
        re.search(r"Using world seed: (\d+)", path.read_text(encoding="utf8", errors="replace"))[1]
    )
    record["decisions"] = [
        s.split("[EarthTransport] ")[-1]
        for s in path.read_text(encoding="utf8", errors="replace").splitlines()
        if "Pilot airfield " in s
        or "coastal survey:" in s
        or "Highland" in s
        or any("[EarthTransport] " + k in s for k in ("Mountain ", "Viaduct ", "VHHH:"))
    ]
    if profile.startswith("RailTerrainAutoRepair"):
        test = path.parent.parent / "DriveTest"
        src = (test / "source.txt").read_text().strip()
        original = read(ROOT / "results" / (src + ".json"))
        assert original["testedZipSHA256"].lower() == (test / "source.sha256").read_text().strip().lower()
        assert original["seed"] == record["seed"] and original["requests"] == record["requests"]
        assert original["railNodes"] == record["checkedSavedNodes"]
        assert result(src)["revision"] == result(profile)["revision"]
        assert lines == lines_by_name(src), "Track or guide changed in the repaired save"
        assert not record["sections"], "Unexpected regeneration"
        record["geometrySource"] = src
        record["sections"] = original["sections"]
        record["repairLog"] = [s for s in path.read_text(encoding="utf8", errors="replace").splitlines()
                               if ("[EarthTransport]" in s and any(word in s.lower() for word in ("join", "repair", "portal", "restored", "reconnect")))
                               or "[rnrworldgen]" in s and "end joined to the portal" in s]
    target = ROOT / "results" / (profile + ("-restart" if record["checkedSavedNodes"] else "") + ".json")
    target.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(record["status"], record["VHHH"], record["controlLines"])
    assert record["scale"] == 10 and record["finalBuild"]
    if automatic:
        assert record["testedZipSHA256"].lower() == read(comparison)["candidate"].lower()
    assert all(record[k] for k in ("loreOff", "storyOff", "ruinsOff"))
    assert not record["serverErrors"] and not record["missingSavedNodes"]
    requests = [s for s in record["requests"] if ">" in s]
    assert len(requests) == len(lines)
    assert {frozenset(s.split(" > ")) for s in requests} == {
        frozenset((s["from"], s["to"])) for s in lines.values()
    }
    assert len(record["routes"]) == len(requests) * 2 and all(
        " · direct · " in route for route in record["routes"]
    )
    assert len(record["fields"]) == len(record["requests"]) - len(requests) and all(
        "Placed" in field for field in record["fields"]
    )
    assert len(record["nodeOffsets"]) == len(requests)
    assert all(t["sameNodes"] and t["sameTrace"] for t in record["controlLines"].values())
    if record["checkedSavedNodes"]:
        assert record["checkedSavedNodes"] == record["railNodes"]
    else:
        sections = record["sections"]
        assert len(sections) == len(requests) and all(
            t.get("missing") == t.get("gaps") == 0 for t in sections.values()
        )
    if not record["checkedSavedNodes"] and record["VHHH"]:
        if "元朗 Yuen Long" in lines:
            hk = sections["l8000231_8000231_8000241"]
            assert hk["hosts"] > 0 and hk["trestle"] > 0
        tas = sections["n8000261_8000261_8000270"]
        assert tas["length"] < 400
        assert (
            next(s for s in record["nodeOffsets"] if s["to"] == "Rinadeena")["median_p95_max_blocks"][1] < 80
        )
    print("Server checks passed", target.name)


if __name__ == "__main__":
    main(sys.argv[1])
