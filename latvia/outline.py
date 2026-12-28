# Clip the national sea boundary to the OpenStreetMap coastline for the offline viewer.
import osmium as o,shapely as sh,sys,os,json
from pathlib import Path
from shapely.geometry import LineString,Point,shape
from shapely.ops import polygonize,unary_union,snap
dst=Path(__file__).resolve().parent/'data'/'border.json'
os.chdir(sys.argv[1])
border=shape(json.load(open('72594.json')))
coast=[]
for way in o.FileProcessor('latvia.pbf').with_locations().with_filter(o.filter.TagFilter(('natural','coastline'))):
 if not way.is_way():continue
 coords=[(n.lon,n.lat) for n in way.nodes if n.location.valid()]
 if len(coords)>1:coast.append(LineString(coords))
pieces=list(polygonize(unary_union([border.boundary]+coast)))
land=next(p for p in pieces if p.contains(Point(25,57)))
print('Land',land.bounds,land.area,border.area)
if land.area < .97*border.area and land.area>.65*border.area:
 dst.write_text(sh.to_geojson(land.simplify(.001)),encoding='utf8')
