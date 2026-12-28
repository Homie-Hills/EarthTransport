"""Extract only the transport outcomes from private VS Lab worlds."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
base = Path("D:/VintageModding/EarthTransport/ScaleLab/VintageStoryLab")


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


release = root / "dist/earthtransport_0.11.0.zip"

def profile_dir(profile):
    if profile.startswith("RailTerrainAutoRepair"):
        return base.parents[1] / 'DriveLab' / 'VintageStoryLab' / profile
    if profile.startswith("WestTerrainLocal"):
        return Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/ScaleLab/VintageStoryLab" / profile
    return base / profile


def inspect(profile, release=release):
    folder = profile_dir(profile)
    folder = folder / read(folder / "session.json")["world"]
    lab = folder / "DemandTest"
    result = read(lab / "result.json")
    lines = (folder / "Logs/server-main.log").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    selection = (lab / "requests.txt").read_text(encoding="utf-8-sig").splitlines()
    log = "\n".join(lines)
    summary = {
        "profile": profile,
        "finalBuild": digest(folder / "Mods" / release.name) == digest(release),
        "testedZipSHA256": digest(folder / "Mods" / release.name),
        "checkedSavedNodes": result["checkedNodes"],
        "missingSavedNodes": result["missing"],
        "requests": selection,
        "scale": int(re.search(r"Earth 1:(\d+)", str(result["replies"]))[1]),
        "status": [s for s in result["replies"] if s.startswith("/etbuild status")][-1]
        .split("| ")[1]
        .strip(),
        "routes": [s for s in result["replies"] if s.startswith("/etroute ")],
        "fields": [
            s.split("\n")[0]
            for s in result["replies"]
            if s.startswith("/etfind ") and "airport" in s.split("\n")[0]
        ],
        "storyOff": "Story locations off." in log,
        "ruinsOff": "Ruined villages off." in log,
        "loreOff": "Lore dungeons off." in log,
        "serverErrors": sum("[Error]" in s for s in lines),
        "railNodes": result["nodeCount"],
    }
    stats = {}
    for s in lines:
        if m := re.search(r"\[EarthTransport\] Mapped (\S+) ((?:tunnel|bridge) length=.+)", s):
            stats.setdefault(m[1], {}).setdefault("mappedTrials", []).append(m[2])
        if m := re.search(r"\[EarthTransport\] Route (\S+) (.+)", s):
            stats.setdefault(m[1], {})["route"] = m[2]
        if m := re.search(r"\[rnrworldgen\] line (\S+) Placed: (.*)", s):
            item = stats.setdefault(m[1], {})
            for key, pattern in {
                "length": r"^(\d+) blocks",
                "tunnel": r"tunnel (\d+)",
                "trestle": r"trestle (\d+)",
                "hosts": r"(\d+) trestle hosts",
                "portals": r"(\d+) portals",
                "missing": r"(\d+) missing",
                "gaps": r"(\d+) gaps",
            }.items():
                hit = re.search(pattern, m[2])
                if hit:
                    item[key] = int(hit[1])
    summary["sections"] = stats
    return summary


if __name__ == "__main__":
    report = []
    for profile in sys.argv[1:]:
        if profile.endswith(".json"):
            report.extend(read(Path(profile)))
            continue
        trial = inspect(profile)
        print(profile, trial["status"], trial["finalBuild"], trial["serverErrors"], len(trial["routes"]))
        report.append(trial)
    (root / "results" / "live.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
