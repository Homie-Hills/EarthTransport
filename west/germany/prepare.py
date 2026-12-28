"""Build the national German transport cache from the dated Geofabrik extract."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from central import source


SIZE = 4_910_463_134
MD5 = "dfc53e94e47b8387577f82a6e3a42971"
SHA256 = "1dd41c2ea10792255350773601de034638125fef9d2315f0963a406747714471"
TRANSPORT_SHA256 = "bcf3d5687923275df6deb9fad58d9fb246570411ecad6b192b3e09bc6e781273"
JSON_SHA256 = "62df5759aac56cd4dada896d51e42b90c45a4e07fb616a02392b0cde24ab8a3d"
ARCHIVES = Path("D:/VintageModding/EarthTransport/west")
CACHE = Path(os.environ.get("LOCALAPPDATA", ".")) / "EarthTransport/BuildLV/west-cache"


def prepare(archives: Path, cache: Path):
    archives.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    # Register this snapshot in the current process only. Use the same fetch,
    # byte count, checksums and replication timestamp checks as the other inputs.
    source.SOURCES["DE"] = ("germany", SIZE, MD5, ("DE",))
    source.SHA256["DE"] = SHA256
    original, meta = source.source(archives, "DE")
    export(original, meta, cache)


def check_existing(path: Path, expected: str):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unrecognized {path}. Use a fresh --cache.")


def export(original: Path, meta: dict, cache: Path):
    """Export the verified German snapshot, reusing a matching compact PBF."""
    output = cache / "DE.json"
    pbf = cache / "DE-transport.osm.pbf"
    if pbf.exists():
        check_existing(pbf, TRANSPORT_SHA256)
    if output.exists():
        if not pbf.is_file():
            raise ValueError(f"Inconsistent Germany cache in {cache}. Use a fresh --cache.")
        check_existing(output, JSON_SHA256)
        print("Reusing", output, pbf, flush=True)
        return

    # The PBF reader needs multiple passes to keep referenced ways and nodes.
    # Only the smaller filtered file and its location index feed the JSON export.
    if cache.drive.upper() == "C:" and shutil.disk_usage(cache).free < 6 * 2**30 + 512 * 2**20:
        raise OSError("Allow 512 MiB of scratch space above a 6 GiB C: reserve.")
    tempfile.tempdir = str(cache)
    tags = source.NETWORK + [("ISO3166-1", "DE")]
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        if not pbf.exists():
            staged = Path(tmp) / pbf.name
            source.compact(original, staged, tags)
            staged.rename(pbf)
        print(pbf, pbf.stat().st_size, flush=True)
        data = source.export(pbf, tags, ("DE",), meta)
        staged = Path(tmp) / output.name
        with staged.open("x", encoding="utf8") as stream:
            json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))
        staged.rename(output)
    print(output, output.stat().st_size, len(data["rows"]), "rows",
          len(data["areas"]), "areas", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, default=ARCHIVES)
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    prepare(args.archives.resolve(), args.cache.resolve())
