"""Quantify horizontal deviations separately for reference guides, yards and in-game track."""

import json
import re
import sys
from collections import defaultdict

import numpy as np
import shapely as sh
from merge import SOURCE, WORK
from regression import ROOT, lines_by_name, read


def xy(ll):
    return [(16384 + (x + 169.25) * 4007936 / 360, 1001984 - y * 1001936 / 90) for x, y in ll]


def summary(values):
    return [round(float(x), 2) for x in np.percentile(values, [50, 95, 100])]


def write(name, doc):
    (ROOT / "results" / name).write_text(
        json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


def audit():
    p = read(WORK / "panel/network.json")
    inputs = read(ROOT / "results/panel.json")
    st = p["stations"]
    registered = read(WORK / "auto/runtime/pilot-plan.json")
    assert registered == {
        "stations": len(st),
        "lines": len(p["links"]),
        "exits": 2 * len(p["links"]),
        "fields": len(p["airports"]),
    }
    report = {}
    outliers = []
    for tag, d in inputs.items():
        paths = {
            r: sh.LineString(xy(c))
            for r, t, c in read(SOURCE / (tag + ".json"))["rows"]
            if t.get("railway") in ("rail", "narrow_gauge") and len(c) > 1
        }
        errors = []
        moves = []
        worst = []
        for s in st:
            if s["country"] != tag or not s["ref"]:
                continue
            a, b = xy([s["coord"], s["build"]])
            moves.append(float(np.linalg.norm(np.subtract(a, b))))
            if moves[-1] > 100:
                outliers.append(
                    {
                        "site": s["name"],
                        "region": tag,
                        "uid": s["uid"],
                        "kind": s["kind"],
                        "blocks": round(moves[-1], 2),
                        "source": s["coord"],
                        "plan": s["build"],
                    }
                )
        for i, e in enumerate(p["links"]):
            if st[e["a"]]["country"] != tag:
                continue
            guide = sh.LineString(xy(e["trace"]))
            source = sh.MultiLineString([paths[r] for r in e["ways"] if r in paths])
            assert not source.is_empty
            samples = sh.points(sh.get_coordinates(sh.segmentize(guide, 10)))
            offsets = sh.distance(samples, source)
            assert np.isfinite(offsets).all()
            errors.extend(offsets)
            worst.append((float(max(offsets)), i))
        assert len(worst) == d["links"]
        report[tag] = {
            "links": len(worst),
            "samples": len(errors),
            "guide": summary(errors),
            "stationShift": summary(moves),
            "over10": sum(d > 10 for d, _ in worst),
            "worstLink": max(worst)[1],
            "named": d["named"],
            "isolated": d["isolated"],
            "components": d["components"],
        }
        print(tag, len(worst), summary(errors), summary(moves))
    outliers.sort(key=lambda s: -s["blocks"])
    write("accuracy.json", {"plan": registered, "regions": report, "stationsOver100": outliers})


def spans_checked(mapped, section):
    """Only credit the final accepted planning attempt. Keep unverified spans explicit."""
    eligible = [
        (k, sh.LineString(path).length)
        for k, path in mapped
        if sh.LineString(path).length >= (8 if k == 1 else 5)
    ]
    if not eligible:
        return []
    log = section.get("mappedTrials", [])[-len(eligible) :]
    result = []
    for j, (k, length) in enumerate(eligible):
        kind = "tunnel" if k == 1 else "bridge"
        row = {
            "kind": ["", "tunnel", "bridge", "viaduct"][k],
            "length": round(length, 1),
            "matched": None,
            "classified": None,
        }
        if len(log) == len(eligible):
            m = re.match(r"(\w+) length=([0-9.]+) matched=(\d+) native=(\d+).*rejected=False", log[j])
            if m and m[1] == kind and abs(float(m[2]) - length) < 0.06:
                row.update(matched=int(m[3]), classified=int(m[4]))
        result.append(row)
    return result


def capture(pairs):
    p = read(WORK / "auto/network.json")
    st = p["stations"]
    keys = {}
    for i, e in enumerate(p["links"]):
        a, b = st[e["a"]], st[e["b"]]
        sid = a["sid"]
        key = ("n" if e["ns"] else "l") + f"{sid}_{sid}_{b['sid']}"
        keys[a["name"], b["name"]] = (key, a["country"], i)
    spans = defaultdict(list)
    for i, k, coords in read(WORK / "auto/structures.json"):
        spans[i].append([k, xy(coords)])
    data = []
    # The panel validator provides newest successful observations first.
    # Count a repeated link once, even across seeds and recovery checks.
    pilot = set(read(ROOT / "results/panel.json"))
    unique = {}
    for build, drive in pairs:
        from versions import trial_files

        digest = read(trial_files(build)[1])["candidate"].lower()
        suffix = "-restart" if build.startswith("RailTerrainAutoRepair") else ""
        r = read(ROOT / "results" / f"{build}{suffix}.json")
        d = read(ROOT / "results" / f"{drive}.json") if drive != "-" else None
        assert r["testedZipSHA256"].lower() == digest
        if d:
            assert d["zipSHA256"].lower() == digest and d["profile"] == build
        for l in lines_by_name(build).values():
            a, b = l["from"], l["to"]
            key, country, i = keys[a, b]
            track = np.array(l["nodes"])
            if len(track) < 2:
                continue
            trace = sh.LineString(l["trace"])
            section = r["sections"][key]
            error = sh.distance(sh.points(track[:, [0, 2]]), trace)
            assert np.allclose(l["trace"], xy(p["links"][i]["trace"]), rtol=0, atol=0.01)
            if country in pilot:
                unique.setdefault((a, b), (country, build, error))
            run = (
                next((s for s in d["motion"]["runs"] if s["from"] == a and s["to"] == b), None) if d else None
            )
            route = next(
                (
                    s
                    for s in r["routes"]
                    if " · direct · " in s and s.startswith("/etroute " + a + " > " + b + " | ")
                ),
                None,
            )
            length = float(route.split(" · direct · ")[1].split()[0]) if route else None
            checks = spans_checked(spans[i], section)
            flags = []
            if not length:
                flags.append("No direct route")
            elif length / trace.length > 1.5:
                flags.append("Detour")
            if np.percentile(error, 95) > 50:
                flags.append("Offset over 50")
            if any(x["kind"] == "tunnel" for x in checks) and not section["tunnel"]:
                flags.append("No tunnel")
            if (
                any(k == 2 and sh.LineString(path).length >= 5 for k, path in spans[i])
                and not section["trestle"]
            ):
                flags.append("Bridge without trestle")
            if any(k == 3 for k, path in spans[i]) and not section["trestle"]:
                flags.append("No trestle")
            if any(x["classified"] is None for x in checks):
                flags.append("Unverified span")
            elif any(x["classified"] == 0 for x in checks) and any(x["classified"] for x in checks):
                flags.append("Partial span match")
            elif checks and not any(x["classified"] for x in checks):
                flags.append("No span match")
            passes = (
                sum(
                    leg["visited"] == run["segments"]
                    and leg["stopDistance"] <= 10
                    and leg["waterUsed"] > 0
                    and leg["topPressure"] > 0
                    and leg["peak"] > 1
                    for leg in run["legs"]
                )
                if run and run["done"] and not run["error"]
                else 0
            )
            data.append(
                {
                    "build": build,
                    "seed": r["seed"],
                    "region": country,
                    "start": a,
                    "end": b,
                    "guide": round(trace.length, 1),
                    "route": length,
                    "section": section["length"],
                    "trestle": section["trestle"],
                    "tunnel": section["tunnel"],
                    "offsets": summary(error),
                    "passes": passes,
                    "flags": flags,
                    "checks": checks,
                    "nodes": l["nodes"],
                    "trace": l["trace"],
                    "spans": spans[i],
                }
            )
            print(country, a, b, summary(error), length, round(trace.length), flags)
    if unique:
        all_nodes = np.concatenate([v[2] for v in unique.values()])
        write("built-offsets.json", {
            "selection": "First occurrence of each international section in comparison order",
            "sections": len(unique),
            "interiorNodes": len(all_nodes),
            "median_p95_max_blocks": summary(all_nodes),
            "over50": int((all_nodes > 50).sum()),
            "over100": int((all_nodes > 100).sum()),
            "observations": [
                dict(region=region, start=a, end=b, survey=profile, nodes=len(err),
                     median_p95_max_blocks=summary(err))
                for (a, b), (region, profile, err) in unique.items()
            ],
        })
    write("traces.json", data)
    template = (ROOT / "automatic.in.html").read_text(encoding="utf8")
    (ROOT / "Automatic.html").write_text(
        template.replace("__ROUTES__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")),
        encoding="utf8",
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        assert len(sys.argv) % 2
        capture(list(zip(sys.argv[1::2], sys.argv[2::2])))
