import osmium as o,sys,os,json,collections
os.chdir(sys.argv[1])
rows=[]
f=o.FileProcessor('latvia.pbf').with_locations().with_filter(o.filter.TagFilter(('railway','station'),('railway','halt'),('railway','rail'),('railway','narrow_gauge'),('aeroway','aerodrome'),('aeroway','runway'),('aeroway','airstrip'),('railway','stop')))
print(f.header.get('osmosis_replication_timestamp'))
for t in f:
 if t.is_node(): coords=[(t.location.lon,t.location.lat)]
 elif t.is_way(): coords=[(n.lon,n.lat) for n in t.nodes if n.location.valid()]
 else: continue
 if coords:rows.append([t.type_str()+str(t.id),dict(t.tags),coords])
json.dump(rows,open('osm.json','w'))
print(collections.Counter((t.get('railway',t.get('aeroway')),t.get('service')) for _,t,c in rows))
