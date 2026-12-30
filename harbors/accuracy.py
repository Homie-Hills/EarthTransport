"""Compare a lab world's HarborProbe/ports.json with mapped ports and stations."""
import argparse
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def metres(a, b):
    """Great-circle distance on the mean Earth sphere, pairs in (lon, lat)."""
    lon, lat, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat) / 2) ** 2
    h += math.cos(lat) * math.cos(lat2) * math.sin((lon2 - lon) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(min(1.0, h)))


def osm(ref, label):
    kind = {"n": "node", "w": "way", "r": "relation"}[ref[0]]
    return f"[{label}](https://www.openstreetmap.org/{kind}/{ref[1:]})"


def report(files, ports, stations):
    # Combine batches from one world, refusing ambiguous inputs from two seeds.
    built = {}
    for path in files:
        rows = read(path)
        if not isinstance(rows, list):
            raise ValueError(f"Expected a list of built docks in {path.name}")
        for row in rows:
            pid = row["id"]
            root, _, num = pid.partition("-")
            if root not in ports or (pid != root and (not num.isdigit() or int(num) < 2 or
                                   pid != f"{root}-{int(num)}" or ports[root]["kind"] != "commercial")):
                raise ValueError(f"Unknown port ID {pid}")
            if pid in built and built[pid] != row:
                raise ValueError(f"Conflicting observations for {pid}. Run each world separately.")
            built[pid] = row

    table = [
        "| Port | Selected OSM anchor | Bank latitude, longitude | From anchor | From first choice | Pier (blocks) | Nearest mapped station or stop | From bank |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | ---: |",
    ]
    offsets = []
    roots = {key.split("-")[0] for key in built}
    expanded = any(p.get("country") in ("EE", "LT") for p in ports.values())
    commercial = expanded or any("-" in key for key in built)
    profiles = {p["id"]: p for p in read(HERE / "data/industry/industry.json")["ports"]} if commercial else {}
    if expanded:
        profiles.update({p["id"]: p for p in read(HERE / "data/baltic/industry.json")["ports"]})
    for key in roots:
        if key not in built:
            raise ValueError(f"Missing primary berth for {key}")
    for pid in [i for key in ports for i in [key, *sorted(k for k in built if k.startswith(key + "-"))]]:
        root, _, number = pid.partition("-")
        port = ports[root]
        name = port["name"] + (" " + number if number else "")
        if expanded:
            name += f" ({port.get('country', 'LV')})"
        if pid not in built:
            table.append(f"| {name} | Unobserved | — | — | — | — | — | — |")
            continue
        dock = built[pid]
        source = dock["source"]
        candidates = {c["ref"]: (c["lon"], c["lat"]) for c in port["candidates"]}
        if source not in candidates:
            raise ValueError(f"{name} used {source} from a different catalogue")
        anchor = osm(source, source)
        length = dock["length"]
        lon, lat = dock.get("bankLon"), dock.get("bankLat")
        if lon is None or lat is None or (lon == 0 and lat == 0):
            table.append(f"| {name} | {anchor} | Unmeasured | — | — | {length} | — | — |")
            continue
        if not (19 < lon < 30 and 53 < lat < 60.5):
            raise ValueError(f"Invalid Baltic bank coordinates at {name}: {lat}, {lon}")
        bank = lon, lat
        delta = metres(bank, candidates[source])
        first_ref = next(iter(candidates))
        if root in profiles:
            first_ref = max(profiles[root]["candidates"], key=lambda item: item["score"])["ref"]
        first = metres(bank, candidates[first_ref])
        offsets.append(delta)
        location = f"[{lat:.6f}, {lon:.6f}](https://www.openstreetmap.org/#map=16/{lat:.6f}/{lon:.6f})"
        nearby = distance = "—"
        if stations:
            stop = min(stations, key=lambda s: metres(bank, s["coord"]))
            nearby = osm(stop["ref"], stop["name"].replace("|", "&#124;"))
            distance = f"{metres(bank, stop['coord']) / 1000:.2f} km"
        table.append(
            f"| {name} | {anchor} | {location} | {delta:.0f} m | {first:.0f} m | "
            f"{length} | {nearby} | {distance} |"
        )

    summary = f"Observed {len(roots)} of {len(ports)} ports. Measured {len(offsets)} banks."
    if offsets:
        summary += (f" Median displacement from the selected anchor was "
                    f"{statistics.median(offsets):.0f} m and the maximum was {max(offsets):.0f} m.")
    return "\n".join([
        "# Baltic harbor placement" if expanded else "# Latvian harbor placement", "", summary, "", *table, "",
        "Distances are geographic straight-line estimates from the landward end of the pier. "
        "They use the world's reported coordinates and account for latitude. Only pier length "
        "is in game blocks. First choice means the port's primary search position, even when "
        "a different anchor succeeded.",
        "",
        "Station distances use mapped positions of stations, halts and stops. They do not "
        "measure a road or railway route or verify that the stop was built. Unobserved ports "
        "were absent from the supplied diagnostics.",
        "",
        *(["Commercial sites are ordered by mapped industrial activity. All additional berths "
           "are measured against the same survey anchor as the first pier at that terminal. "
           "These offsets measure site placement, not agreement with individual quay walls.", ""] if commercial else []),
        "Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).", "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+", help="One or more lab batches from one world")
    parser.add_argument("--out", type=Path, help="Write Markdown here instead of stdout")
    args = parser.parse_args()
    ports = {p["id"]: p for p in read(HERE / "data/ports.json")["ports"]}
    extra = {p["id"]: p for p in read(HERE / "data/baltic/ports.json")["ports"]}
    if any(row["id"].split("-")[0] in extra for path in args.files for row in read(path)):
        ports.update(extra)
    network = read(HERE.parent / "worldpilot/data/network.json")
    stations = [s for s in network["stations"]
                if s["kind"] in ("station", "halt", "stop") and s["ref"] and s["name"]]
    try:
        result = report(args.files, ports, stations)
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    if args.out:
        args.out.write_text(result, encoding="utf-8", newline="\n")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(result)


if __name__ == "__main__":
    main()
