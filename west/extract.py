"""Run per-country network extraction in separate processes, using local cache files."""
import argparse
import os
import pickle
import sys
from pathlib import Path
import shapely as sh

ROOT = Path(__file__).resolve().parent
CENTRAL = ROOT.parent / "central"
sys.path.insert(0, str(CENTRAL))
import compile as source
from rail import rail_graph
import depots

CACHE = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/BuildLV/west-cache"
depots.REGIONS["DE"] = ("DE",)

def load(tag):
    data = source.read(CACHE / (tag + ".json"))
    if tag=="DE":
        from germany.normalize import normalize
        normalize(data)
    if tag=="CZ":
        from cz.normalize import normalize
        normalize(data)
    area = sh.geometry.shape(data["polygons"][tag])
    sh.prepare(area)
    return data, area

def extract(tag, rail=True, fields=True):
    data, area = load(tag)
    if rail:
        old = source.read(source.BASE / "network.json")["stations"] if tag=="PL" else []
        raw = rail_graph(data,area,tag,old)
        if tag=="DE":
            from germany.normalize import apply
            apply(data,*raw[:3])
        if tag=="CZ":
            from cz.normalize import restore_branch
            restore_branch(data,raw[0],raw[1])
        if tag=="SK":
            from sk.normalize import apply
            apply(data,*raw[:3])
        with (CACHE / (tag+".pkl")).open("wb") as f:
            pickle.dump(raw[:3], f)
        del raw
    if fields:
        air = source.fields(data,area,tag)
        (CACHE/(tag+"-air.json")).write_text(source.b.canonical(air), encoding="utf8")
        print(tag,len(air),"eligible airfields",flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tag", choices=depots.REGIONS)
    parser.add_argument("--air-only",action="store_true")
    parser.add_argument("--depots",action="store_true")
    args=parser.parse_args()
    if args.depots:
        print(args.tag,len(depots.evidence(CACHE,args.tag)["places"]),"depot features")
    else:
        extract(args.tag,not args.air_only)
