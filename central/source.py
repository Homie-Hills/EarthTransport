"""Download and extract the dated Central European transport snapshots.

Usage: python source.py CACHE [PL CZ SK SN BB]. Never edit the older pilot cache.
"""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time

import osmium as osm
import requests
from shapely.geometry import shape


# Geofabrik directory, byte length and published MD5, required OSM boundaries.
SOURCES = {
    "PL": ("poland", 2134574692, "555a56f3401bcf9dd040754b16f061fd", ("PL", "PL-20")),
    "CZ": ("czech-republic", 957302072, "626f92b7b733f11992d155a265463c10", ("CZ",)),
    "SK": ("slovakia", 350694527, "307d038aef64d610a93ae4128edcfc23", ("SK",)),
    "SN": ("germany/sachsen", 271130282, "40e2fbd2fd6fdad86b2ccfe3ff113ab0", ("DE-SN",)),
    "BB": ("germany/brandenburg", 298988488, "5d3c7d2aa5aaed12a08a4faba6074607", ("DE-BB", "DE-BE")),
}
SHA256 = {
    "PL": "d2d8fc41682cae3bdff831bb291280e6c5e4e278c1cf9d038672c6351f443d9e",
    "CZ": "00db56533473fcd38f9dce1e424aa8e299133853189c1cdd185d6b54a12acde3",
    "SK": "d6df60dd753d7ea04ee762af857121e53a89b7c8e93a6c8f1c4365e9bc34b508",
    "SN": "86a82d21f81464f57648545629eb41e861d7695ea75df0598680d9830709ff06",
    "BB": "b3f0bad7d79922480cf1cdfbcbb0d827b06bd92de5d956fe80ee87d194bf6fd4",
}
NETWORK = [
    ("building", "train_station"),
    *(("railway", v) for v in ("station", "halt", "yard", "stop", "rail", "narrow_gauge")),
    *(("aeroway", v) for v in ("aerodrome", "runway", "airstrip")),
]
FACILITIES = [
    *(("railway", v) for v in ("turntable", "roundhouse", "engine_shed", "depot")),
    ("building", "roundhouse"),
    ("building", "engine_shed"),
]


def fetch(path, url, size):
    """Continue a partial transfer only if the server confirms its byte range."""
    for attempt in range(5):
        offset = path.stat().st_size if path.exists() else 0
        if offset == size:
            return
        if offset > size:
            raise ValueError(f"Oversized partial file {path}")
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with requests.get(url, headers=headers, stream=True, timeout=(30, 90)) as response:
                response.raise_for_status()
                if offset and (
                    response.status_code != 206
                    or response.headers.get("Content-Range") != f"bytes {offset}-{size - 1}/{size}"
                ):
                    raise ValueError(f"Invalid resume response for {path}")
                if int(response.headers["Content-Length"]) != size - offset:
                    raise ValueError(f"Unexpected response length for {path}")
                with path.open("ab") as out:
                    for chunk in response.iter_content(1024 * 1024):
                        out.write(chunk)
            return
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def source(cache, tag):
    directory, size, expected, _ = SOURCES[tag]
    name = f"{directory.split('/')[-1]}-261226.osm.pbf"
    url = f"https://download.geofabrik.de/europe/{directory}/{name}"
    final = cache / name
    path = final if final.exists() else cache / (name + ".part")
    if path != final:
        fetch(path, url, size)
    if path.stat().st_size != size:
        raise ValueError(f"Unexpected byte length for {path}")
    md5 = hashlib.md5(usedforsecurity=False)
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(4 * 1024 * 1024):
            md5.update(block)
            sha.update(block)
    if md5.hexdigest() != expected:
        raise ValueError(f"Published MD5 mismatch for {path}")
    if sha.hexdigest() != SHA256[tag]:
        raise ValueError(f"SHA-256 mismatch for {path}")
    if path != final:
        path.rename(final)
    stamp = osm.FileProcessor(str(final)).header.get("osmosis_replication_timestamp")
    if stamp != "2026-12-26T21:21:21Z":
        raise ValueError(f"Unexpected timestamp {stamp} in {final}")
    print(tag, name, stamp, sha.hexdigest(), flush=True)
    return final, dict(date=stamp, sha256=sha.hexdigest())


def compact(source, target, tags):
    # Keep facility features for the separate depot scan. Only index locations
    # after resolving references, so the full source node set stays off the heap.
    with osm.BackReferenceWriter(str(target), ref_src=str(source)) as writer:
        for item in osm.FileProcessor(str(source)).with_filter(osm.filter.TagFilter(*tags, *FACILITIES)):
            if item.is_relation() and item.tags.get("type") not in ("multipolygon", "boundary"):
                continue
            writer.add(item)


def export(pbf, tags, required, meta):
    geojson = osm.geom.GeoJSONFactory()
    polygons, areas, rows = {}, [], []
    reader = osm.FileProcessor(str(pbf)).with_locations().with_areas()
    for item in reader.with_filter(osm.filter.TagFilter(*tags)):
        if item.is_node():
            coords = [(item.location.lon, item.location.lat)]
        elif item.is_way():
            coords = [(n.lon, n.lat) for n in item.nodes]
        elif item.is_area() and not item.from_way():
            geom = json.loads(geojson.create_multipolygon(item))
            if item.tags.get("boundary") == "administrative":
                key = item.tags.get("ISO3166-2") or item.tags.get("ISO3166-1")
                if key in required and item.tags.get("admin_level") in ("2", "4"):
                    polygons[key] = geom
            elif item.tags.get("aeroway") == "aerodrome" or item.tags.get("railway") == "station":
                areas.append(["r" + str(item.orig_id()), dict(item.tags), geom])
            continue
        else:
            continue
        if coords:
            rows.append([item.type_str() + str(item.id), dict(item.tags), coords])
    for key in required:
        if key not in polygons:
            raise ValueError(f"Missing administrative boundary {key} in {pbf}")
        geom = shape(polygons[key])
        if geom.is_empty or not geom.is_valid:
            raise ValueError(f"Invalid administrative boundary {key} in {pbf}")
    if not rows or not any(r[1].get("railway") == "rail" for r in rows):
        raise ValueError(f"No railway data in {pbf}")
    return dict(rows=rows, areas=areas, polygons=polygons, meta=meta)


def build(cache, tag):
    required = SOURCES[tag][3]
    tags = NETWORK + [("ISO3166-2" if "-" in key else "ISO3166-1", key) for key in required]
    original, meta = source(cache, tag)
    pbf = cache / f"{tag}-transport.osm.pbf"
    output = cache / f"{tag}.json"
    if output.exists():
        old = json.loads(output.read_text(encoding="utf8"))
        if old["meta"] != meta or not pbf.exists() or not set(required) <= old["polygons"].keys():
            raise ValueError(f"Inconsistent cache for {tag}")
        print(tag, "reusing", output, flush=True)
        return
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        if not pbf.exists():
            interim = Path(tmp) / pbf.name
            compact(original, interim, tags)
            interim.rename(pbf)
        print(tag, pbf, pbf.stat().st_size, flush=True)
        data = export(pbf, tags, required, meta)
        staged = Path(tmp) / output.name
        with staged.open("x", encoding="utf8") as stream:
            json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))
        staged.rename(output)
    print(tag, output, output.stat().st_size, len(data["rows"]), len(data["areas"]), required, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("regions", nargs="*")
    args = cli.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    tempfile.tempdir = str(args.cache.resolve())
    for code in args.regions or SOURCES:
        if code not in SOURCES:
            cli.error(f"Unknown region {code}")
        build(args.cache.resolve(), code)
