"""Compile the bundled world catalogue from WPI points and OSM coastline segments."""
import argparse
import hashlib
import json
import math
import struct
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE = "https://gis.unocha.org/server/rest/services/Hosted/global_world_seaport_index_202511/FeatureServer/0/query"
ALTERNATE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_ports.geojson"
COAST = "https://osmdata.openstreetmap.de/download/coastlines-split-4326.zip"
# Existing detailed OSM port groups take precedence over their WPI equivalents.
BALTIC = {28480:"tallinn", 28505:"paldiski", 28550:"parnu", 28610:"riga",
          28620:"ventspils", 28640:"liepaja", 28660:"klaipeda",
          28605:"salacgriva", 28484:"muuga"}
# This river record lies 29 km from the detailed Lielupe marina and is
# neither a spatial match nor a reliable location for a second port.
UNRESOLVED = {28615}
FIELDS = "index_no,port_name,country,latitude,longitude,harborsize,harbortype,cargowharf,cranefixed,cranemobil,cranefloat,comm_rail,cargodepth"


def fetch():
    def request(**params):
        query = urllib.parse.urlencode(dict(where="1=1", f="json", returnGeometry="false", **params))
        with urllib.request.urlopen(SERVICE+"?"+query, timeout=60) as r:
            return json.load(r)
    rows = []
    while True:
        page = request(outFields="objectid,"+FIELDS, orderByFields="objectid ASC",
                       resultOffset=len(rows), resultRecordCount=1500)
        rows.extend(item["attributes"] for item in page["features"])
        if not page.get("exceededTransferLimit"):
            break
    if len(rows) != request(returnCountOnly="true")["count"]:
        raise ValueError("Incomplete WPI response")
    return rows


def eligible(p):
    return (p["index_no"] > 0 and p["port_name"].strip() and len(p["country"].strip()) == 2
            and -90 < p["latitude"] < 90 and -180 <= p["longitude"] <= 180
            and (p["latitude"], p["longitude"]) != (0, 0))


def features(path):
    """Stream single-part polyline records and index only near-port coastlines."""
    with zipfile.ZipFile(path) as f:
        name, = [n for n in f.namelist() if n.endswith(".shp")]
        with f.open(name) as stream:
            stream.read(100)
            while head := stream.read(8):
                record, size = struct.unpack(">ii", head)
                data = stream.read(size*2)
                kind, x0, y0, x1, y1, parts, n = struct.unpack_from("<i4dii", data)
                if kind != 3 or parts != 1:
                    raise ValueError((record, kind, parts))
                yield record, x0, y0, x1, y1, data


def shorelines(ports, path):
    # WPI positions are often rounded to minutes. Look up nearby OSM line
    # segments, never assume the reported point is the end of a pier.
    grid = defaultdict(list)
    hits = defaultdict(list)
    for p in ports:
        lat, lon = p["latitude"], p["longitude"]
        scale = math.cos(math.radians(lat))
        r = .036
        for i in range(math.floor((lon-r/scale)*10), math.floor((lon+r/scale)*10)+1):
            for j in range(math.floor((lat-r)*10), math.floor((lat+r)*10)+1):
                grid[i,j].append((p["index_no"], lon, lat, scale))
    for rec, x0, y0, x1, y1, data in features(path):
        nearby = set()
        for i in range(math.floor(x0*10), math.floor(x1*10)+1):
            for j in range(math.floor(y0*10), math.floor(y1*10)+1):
                nearby.update(grid.get((i,j), ()))
        if not nearby:
            continue
        pts = list(struct.iter_unpack("<dd", data[48:]))
        for num, lon, lat, scale in nearby:
            if y0 > lat+.036 or y1 < lat-.036 or x0 > lon+.036/scale or x1 < lon-.036/scale:
                continue
            for (x,y), (xx,yy) in zip(pts, pts[1:]):
                a,b = (x-lon)*scale, y-lat
                u,v = (xx-x)*scale, yy-y
                t = max(0, min(1, -(a*u+b*v)/(u*u+v*v or 1)))
                d = math.hypot(a+t*u, b+t*v)*111195
                if d <= 3900:
                    hits[num].append((d, round(x+t*(xx-x),7), round(y+t*v,7), rec))
    return hits


def add_alternates(ports, folder):
    # A WPI reference can be an offshore position. Never choose a city
    # centroid or a different port simply because it is nearby.
    path = folder / "naturalearth.geojson"
    if not path.exists():
        with urllib.request.urlopen(ALTERNATE, timeout=60) as response:
            path.write_bytes(response.read())
    raw = path.read_bytes()
    named = defaultdict(list)
    for feature in json.loads(raw)["features"]:
        attrs = feature["properties"]
        if attrs.get("name") and feature["geometry"]["type"] == "Point":
            named[attrs["name"].strip().casefold()].append(feature)
    names = Counter(p["port_name"].strip().casefold() for p in ports)
    for p in ports:
        name = p["port_name"].strip().casefold()
        typ = p["harbortype"].strip()
        if (names[name]!=1 or len(named[name])!=1 or p["coast"] or typ.startswith("R")
                or typ=="LC" or p["index_no"] in BALTIC or p["index_no"] in UNRESOLVED):
            continue
        f, = named[name]
        x,y = f["geometry"]["coordinates"]
        gap = math.hypot((x-p["longitude"])*math.cos(math.radians(y)), y-p["latitude"])*111195
        if 3900 <= gap <= 30000:
            p["alternate"] = dict(lon=x, lat=y, name=f["properties"]["name"], ne_id=f["properties"]["ne_id"])
    return hashlib.sha256(raw).hexdigest()


def build(p, hits):
    num, lat, lon = p["index_no"], p["latitude"], p["longitude"]
    size, typ = p["harborsize"].strip(), p["harbortype"].strip()
    key = f"wpi{num}"
    wharf = p["cargowharf"] == "Y"
    cranes = sum(p[k] == "Y" for k in ("cranefixed","cranemobil","cranefloat"))
    large = size == "L"
    working = (wharf or cranes > 0) and (size in ("L","M") or (size=="S" and cranes > 0))
    profile = None
    if working:
        profile = dict(id=key, cargo="general", berths=3 if large else 2 if size=="M" else 1,
                       warehouses=2 if large and wharf else 1, cranes=2 if large and cranes>=2 else 1,
                       stacks=4 if large else 3 if size=="M" else 2, dx=0, dz=0, candidates=[])
    point = (0,lon,lat,0)
    # River and lake sites can be far from the marine coastline. Keep the
    # WPI location primary for them and never pull them to a distant coast.
    inland = typ.startswith("R") or typ=="LC"
    ranked = sorted(h for h in hits if not inland or h[0]<1500)
    near = ranked[0][0] if ranked else math.inf
    if inland or near > 1300:
        ranked.insert(0,point)
    choices = []
    for dist, x, y, rec in ranked:
        if any(math.hypot((a["lon"]-x)*math.cos(math.radians(lat)),a["lat"]-y)*111195 < 1150
               for a in choices):
            continue
        choices.append(dict(lon=x,lat=y,ref=f"{key}/shore{rec}/{len(choices)}" if rec else key))
        if len(choices)>=4:
            break
    if p.get("alternate"):
        alt = p["alternate"]
        choices.append(dict(lon=alt["lon"],lat=alt["lat"],ref=f"{key}/ne{alt['ne_id']}"))
    name = " ".join(p["port_name"].split()).title()
    return dict(id=key,name=name,country=p["country"],kind="commercial" if working else "port",
                candidates=choices), profile


def save(name, data, check):
    path = ROOT/name
    raw = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",",":"))+"\n" for r in data)
    if check:
        if path.read_text(encoding="utf8") != raw:
            raise ValueError(f"{name} changed")
    else:
        path.write_text(raw, encoding="utf8", newline="\n")


def emit(ports, check):
    sites, industry = [], []
    for p in ports:
        if p["index_no"] in BALTIC or p["index_no"] in UNRESOLVED:
            continue
        site, profile = build(p,p["coast"])
        sites.append(site)
        if profile:
            industry.append(profile)
    for name, rows in (("ports.json",sites),("industry.json",industry)):
        raw = '{"ports":[\n'+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(",",":")) for r in rows)+'\n]}\n'
        if check:
            if (ROOT/name).read_text(encoding="utf8") != raw:
                raise ValueError(name+" differs")
        else:
            (ROOT/name).write_text(raw, encoding="utf8",newline="\n")
    print(len(sites),"additional sites,",len(industry),"commercial,",len(set(s["country"] for s in sites)),"codes")
    print("Candidates per site",Counter(len(p["candidates"]) for p in sites))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,help="Re-extract wpi.json and coast.zip from a local directory")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    if args.source:
        path=args.source/"wpi.json"
        if not path.exists():
            path.write_text(json.dumps(fetch()), encoding="utf8")
        source=json.loads(path.read_text(encoding="utf8"))
        ports=sorted(({k:p[k] for k in FIELDS.split(",")} for p in source if eligible(p)),key=lambda p:p["index_no"])
        if len(ports)!=len(set(p["index_no"] for p in ports)):
            raise ValueError("Repeated WPI number")
        shore=args.source/"coast.zip"
        hits=shorelines([p for p in ports if p["index_no"] not in BALTIC and p["index_no"] not in UNRESOLVED],shore)
        for p in ports:
            # Retain the selected segments for an offline rebuild.
            selected=build(p,hits[p["index_no"]])[0]["candidates"]
            keep={(a["lon"],a["lat"]) for a in selected}
            p["coast"]=[list(h) for h in sorted(set(hits[p["index_no"]])) if (h[1],h[2]) in keep]
        alt_hash=add_alternates(ports,args.source)
        save("evidence.jsonl",ports,args.check)
        with shore.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        save("manifest.jsonl",[dict(service=SERVICE,coast=COAST,sha256=digest,rows=len(source),
             alternate=ALTERNATE,alternate_sha256=alt_hash,
             omitted=[{k:p[k] for k in ("index_no","port_name","latitude","longitude","country")} for p in source if not eligible(p)])],args.check)
    else:
        ports=[json.loads(line) for line in (ROOT/"evidence.jsonl").read_text(encoding="utf8").splitlines()]
    emit(ports,args.check)
