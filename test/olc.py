import urllib.request,urllib.parse,json,time,collections,math
U="EgoSesliDurak/2.0 (https://github.com/buzluk28-dev/okul-form-toplama)"
def ask(q):
    for h in ("https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter"):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(h,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":U}),timeout=60).read())["elements"]
        except Exception as e: print("hata",h,e)
    return []
b="(40.19,32.96,40.29,33.09)"
print("## isik")
for e in ask('[out:json][timeout:40];(nwr[~"signal"~"."]%s;nwr[~"."~"traffic_signals"]%s;nwr[crossing]%s;nwr[highway=crossing]%s;nwr[junction]%s;);out tags center;'%((b,)*5)): print(e["type"],e.get("lat") or e.get("center",{}).get("lat"),e.get("lon") or e.get("center",{}).get("lon"),json.dumps(e.get("tags"),ensure_ascii=False)[:200])
print("## kopru")
for e in ask('[out:json];way[highway~"footway|steps|path|pedestrian"][bridge]%s->.a;.a out body geom;'%b):
    g=e["geometry"]; L=sum(math.hypot((g[i]["lat"]-g[i-1]["lat"])*111195,(g[i]["lon"]-g[i-1]["lon"])*85000) for i in range(1,len(g))); print(e["id"],g[0],round(L),"m",e["tags"])
    print("   yakin",[(x["tags"].get("highway"),x["tags"].get("waterway"),x["tags"].get("name")) for x in ask('[out:json];(way(around:6,%f,%f)[highway];way(around:12,%f,%f)[waterway];);out tags;'%((g[len(g)//2]["lat"],g[len(g)//2]["lon"])*2))]); time.sleep(1)
print("## kavsak")
w=ask('[out:json][timeout:40];way[highway~"^(trunk|primary|secondary|tertiary|unclassified|residential)(_link)?$"](40.215,33.005,40.265,33.055);out body geom;'); R={"trunk":5,"primary":4,"secondary":3,"tertiary":2,"unclassified":1,"residential":1}
n=collections.defaultdict(list); pos={}
for x in w:
    for i,g in zip(x["nodes"],x["geometry"]): n[i].append(x["tags"]); pos[i]=(g["lat"],g["lon"])
print(collections.Counter(x["tags"]["highway"] for x in w))
o=[]
for i,t in n.items():
    names={z.get("name") for z in t if z.get("name")}; r=sorted((R[z["highway"].replace("_link","")] for z in t),reverse=True)
    if len(names)>1 and sum(x>=2 for x in r)>=2: o.append((r[:3],pos[i],sorted(names)))
o.sort(reverse=True); print(len(o)); [print(x) for x in o[:60]]
print("Post job")
