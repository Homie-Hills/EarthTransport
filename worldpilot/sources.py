"""Cache pilot extracts on the data volume. Keep source and checksums with each snapshot."""

import hashlib
import json
import sys
from pathlib import Path

import osmium
import requests

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "central"))
import source

DATA = Path("D:/VintageModding/EarthTransport/world-pilot")
regions = {
    "US-DE": "north-america/us/delaware",
    "BW": "africa/botswana",
    "HK": "asia/china/hong-kong",
    "AU-TAS": "australia-oceania/australia/tasmania",
    "UY": "south-america/uruguay",
}


def fetch(tag):
    folder = regions[tag]
    url = "https://download.geofabrik.de/" + folder + "/" + folder.split("/")[-1] + "-latest.osm.pbf"
    out = DATA / (tag + ".json")
    if out.exists():
        return
    r = requests.get(url + ".md5", timeout=75)
    r.raise_for_status()
    md5 = r.text.split()[0].lower()
    if len(md5) != 32:
        raise ValueError("Missing fingerprint")
    pbf = DATA / f"{tag}-{md5}.osm.pbf"
    if not pbf.exists():
        with requests.get(url, stream=True, timeout=(25, 75)) as stream:
            stream.raise_for_status()
            print(tag, stream.url, stream.headers.get("Content-Length"), flush=True)
            partial = pbf.with_suffix(".part")
            with partial.open("wb") as f:
                for block in stream.iter_content(1 << 20):
                    f.write(block)
            with partial.open("rb") as f:
                if hashlib.file_digest(f, "md5").hexdigest() != md5:
                    raise ValueError("Snapshot mismatch")
            partial.rename(pbf)
    with pbf.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != md5:
            raise ValueError("Corrupt snapshot")
        f.seek(0)
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    date = osmium.FileProcessor(str(pbf)).header.get("osmosis_replication_timestamp")
    meta = {"source": url, "date": date, "md5": md5, "sha256": sha}
    target = DATA / f"{tag}-{md5}-transport.osm.pbf"
    if target.exists():
        doc = source.export(target, source.NETWORK, [], meta)
    else:
        # Use a sparse location index for the small pilot extracts. The
        # full regional back-reference writer can reserve multiple GiB.
        doc = source.export(pbf, source.NETWORK, [], meta)
    out.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    print(tag, date, len(doc["rows"]), flush=True)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True, parents=True)
    for tag in sys.argv[1:] or regions:
        fetch(tag)
