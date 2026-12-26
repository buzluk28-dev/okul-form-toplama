import urllib.request,urllib.parse,json,time
U="EgoSesliDurak/2.0 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u,d=None): return urllib.request.urlopen(urllib.request.Request(u,data=d,headers={"User-Agent":U}),timeout=40).read().decode()
def dec(e):
    r=[];a=b=i=0
    while i<len(e):
        o=[]
        for _ in range(2):
            v=s=0
            while True:
                c=ord(e[i])-63;i+=1;v|=(c&31)<<s;s+=5
                if c<32:break
            o.append(~(v>>1) if v&1 else v>>1)
        a+=o[0];b+=o[1];r.append((a/1e6,b/1e6))
    return r
print("## veri")
for n,p,q in (("kizilay",(39.92050,32.85400),(39.9290,32.8560)),("asti",(39.91821,32.81278),(39.9190,32.8190)),("etlik",(39.969431,32.833773),(39.96363,32.82801)),("cubuk",(40.2391,33.0345),(40.246775,33.029987))):
    r={"locations":[{"lat":p[0],"lon":p[1]},{"lat":q[0],"lon":q[1]}],"costing":"pedestrian","costing_options":{"pedestrian":{"maneuver_penalty":30}},"language":"tr-TR","units":"kilometers"}
    t=json.loads(get("https://valhalla1.openstreetmap.de/route?json="+urllib.parse.quote(json.dumps(r))))["trip"]; l=t["legs"][0]; pts=dec(l["shape"])
    a="(around:35,"+",".join("%.6f,%.6f"%x for x in pts[::max(1,len(pts)//60+1)]+[pts[-1]])+")"
    Q='[out:json][timeout:15];(node[highway~"^(crossing|traffic_signals|elevator)$"]%s;node[railway=subway_entrance]%s;way[highway~"^(footway|steps|path|pedestrian|cycleway)$"][bridge][bridge!=no]%s;way[highway~"^(footway|steps|path|pedestrian|corridor)$"][tunnel][tunnel!=no][tunnel!=building_passage]%s;)->.a;way.a->.w;node(w.w)->.n;way(bn.n)[highway=steps]->.s;(.w;.s;)->.c;node(w.c)->.m;way(bn.m)[highway]->.z;(.a;.s;.z;);out body geom qt;'%(a,a,a,a)
    try: o=json.loads(get("https://overpass-api.de/api/interpreter",urllib.parse.urlencode({"data":Q}).encode()))
    except Exception as e: print("hata",n,e); continue
    for e in o["elements"]: e.pop("bounds",None)
    print("V",n,json.dumps({"n":n,"shape":l["shape"],"length":t["summary"]["length"],"maneuvers":[{"type":m["type"],"begin_shape_index":m["begin_shape_index"],"street_names":m.get("street_names",[])[:1]} for m in l["maneuvers"]],"o":o},ensure_ascii=False,separators=(",",":")))
    time.sleep(3)
print("Post job")
