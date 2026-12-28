import osmium as o,os,sys,json
os.chdir(sys.argv[1])
f=o.FileProcessor("latvia.pbf").with_areas().with_filter(o.filter.EntityFilter(o.osm.AREA)).with_filter(o.filter.TagFilter(("ISO3166-1","LV"),('aeroway','aerodrome')))
for a in f:
 if a.from_way(): continue
 print(a.orig_id(),a.tags.get('name'))
 json.dump(json.loads(o.geom.GeoJSONFactory().create_multipolygon(a)),open(str(a.orig_id())+'.json','w'))
