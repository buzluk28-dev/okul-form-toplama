import urllib.request,urllib.parse,json,collections
U="EgoSesliDurak/2.0 (https://github.com/buzluk28-dev/okul-form-toplama)"
def ask(q):
    for h in ("https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter"):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(h,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":U}),timeout=60).read())["elements"]
        except Exception as e: print("hata",h,e)
    return []
print("## cadde")
w=ask('[out:json][timeout:40];way[highway][name~"Sina|Ali Çakır|^Ankara Bulvarı|Çankırı Bulvarı|Esenboğa"](40.15,32.95,40.29,33.09);out body geom;')
print(collections.Counter(x["tags"]["name"] for x in w)); n=collections.defaultdict(set); pos={}
for x in w:
    for i,g in zip(x["nodes"],x["geometry"]): n[i].add(x["tags"]["name"]); pos[i]=(g["lat"],g["lon"])
for i,s in n.items():
    if len(s)>1: print(pos[i],sorted(s))
print("## bulvar kesisim")
w=ask('[out:json][timeout:40];way[highway][name="Ankara Bulvarı"](40.20,32.98,40.29,33.09)->.a;node(w.a)->.n;(.a;way(bn.n)[highway][name];);out body geom;'); n=collections.defaultdict(set); pos={}
for x in w:
    for i,g in zip(x["nodes"],x["geometry"]): n[i].add(x["tags"]["name"]); pos[i]=(g["lat"],g["lon"])
for i,s in sorted(n.items(),key=lambda z:pos[z[0]]):
    if len(s)>1: print(pos[i],sorted(s))
print("Post job")
