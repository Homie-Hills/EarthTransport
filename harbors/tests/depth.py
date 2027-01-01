"""Recheck each berth against a single recorded lab water survey."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ships.verify import check, footprints, read


def measure(root, dock):
    """A shifted window may share a site ID but never supplies just part of a plan."""
    pid = dock["id"].split("-")[0]
    boxes = footprints(dock)
    for file in sorted(root.glob(pid + "_*.depth")):
        fields = file.stem.split("_")
        if len(fields) != 5:
            continue
        x, z, level, width = map(int, fields[1:])
        if level != dock["y"] - 1:
            continue
        raw = file.read_bytes()
        height, rem = divmod(len(raw), width)
        check(not rem and (width, height) in {(288, 288), (480, 288), (288, 480)}, "Bad grid size")
        if any(a < x or b < z or c > x+width or d > z+height for a,b,c,d in boxes.values()):
            continue
        def depth(i,j):
            return raw[(j-z)*width+i-x] - 1
        minima = {}
        for key in ("Approach", "Basin"):
            a,b,c,d = boxes[key]
            minima[key] = min(depth(i,j) for i in range(a,c) for j in range(b,d))
        required = dock.get("clearance", 4)
        if min(minima.values()) < required:
            continue
        if required == 3 or dock["length"] > 140:
            if max(width, height) != 480:
                continue
        return dict(id=dock["id"], width=width, height=height, required=required, **minima)
    raise ValueError("Missing or insufficient continuous water survey at " + dock["id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Private HarborProbe directory")
    parser.add_argument("--out", type=Path, help="Save only the clearance measurements")
    args = parser.parse_args()
    results = [measure(args.folder, d) for d in read(args.folder / "ports.json")]
    check(len(results) > 0, "No observations")
    if args.out:
        args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    for d in results:
        print(d["id"], "approach", d["Approach"], "basin", d["Basin"], "required", d["required"])
