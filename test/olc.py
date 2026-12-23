import urllib.request, json, urllib.parse, time
def g(u):
    t=time.time(); r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"EgoSesliDurak/1.3 (github.com/buzluk28-dev/okul-form-toplama)"}),timeout=60); s=r.read().decode(); print("##",u[:170],len(s),round(time.time()-t,2)); return json.loads(s)
def short(x,d=0):
    if isinstance(x,dict): return {k:short(v,d+1) for k,v in x.items()}
    if isinstance(x,list): return [short(v,d+1) for v in x[:3]]+([f"..{len(x)}"] if len(x)>3 else [])
    return x[:120] if isinstance(x,str) else x
B="https://api.transitous.org/api/v5/plan?"
def plan(a,b,**k): return g(B+urllib.parse.urlencode(dict(fromPlace=a,toPlace=b,**k)))
def show(p):
    for d in p.get("direct",[]): print("  DIREKT",d["duration"],[(l["mode"],l.get("distance")) for l in d["legs"]])
    for i in p["itineraries"]:
        print("  --",i["startTime"],i["endTime"],i["duration"],"aktarma",i["transfers"])
        for l in i["legs"]: print("     ",l["mode"],l.get("routeShortName"),l.get("headsign"),l["from"]["name"],l["from"].get("stopId"),"->",l["to"]["name"],l["to"].get("stopId"),l["startTime"][11:16],l["endTime"][11:16],"dist",l.get("distance"),"ara",len(l.get("intermediateStops",[])),"adim",len(l.get("steps",[])))
p=plan("40.2300,33.0290","39.9017,32.7576",time="2026-12-24T06:00:00Z",numItineraries=5); show(p)
i=p["itineraries"][0]; ls=i["legs"]
w=[l for l in ls if l["mode"]=="WALK"][0]; print(json.dumps(short(w),ensure_ascii=False))
print(json.dumps(w.get("steps",[])[:12],ensure_ascii=False)[:5000])
b=[l for l in ls if l["mode"]=="BUS"][0]; print(json.dumps(short(b),ensure_ascii=False)[:3500])
p=plan("39.99,32.78","39.9250,32.8369",time="2026-12-24T06:00:00Z",maxTransfers=1); show(p)
p=plan("40.2386,33.0325","40.2300,33.0290",time="2026-12-24T06:00:00Z",directModes="WALK"); show(p); print(json.dumps(short(p.get("direct",[])[:1]),ensure_ascii=False)[:3000])
rd=set()
def walk(x):
    if isinstance(x,dict):
        if "relativeDirection" in x: rd.add((x["relativeDirection"],x.get("exit"),x.get("stayOn"),x.get("area"),str(x.get("osmWay"))[:3]!="Non",x.get("toll"),x.get("stairs"),x.get("elevationUp")is not None))
        [walk(v) for v in x.values()]
    elif isinstance(x,list): [walk(v) for v in x]
for a,b in (("39.9208,32.8541","39.9250,32.8369"),("39.9400,32.8650","39.9300,32.8560")): walk(plan(a,b,directModes="WALK"))
print(rd)
f=g("https://photon.komoot.io/api/?"+urllib.parse.urlencode({"q":"Çubuk Rehberlik ve Araştırma Merkezi","limit":5,"lat":39.92,"lon":32.85,"bbox":"31.4,38.6,34.1,40.9"})); print([(x["properties"].get("name"),x["properties"].get("street"),x["properties"].get("district"),x["properties"].get("city"),x["geometry"]["coordinates"]) for x in f["features"]])
f=g("https://photon.komoot.io/api/?"+urllib.parse.urlencode({"q":"Kızılay AVM","limit":5,"lat":39.92,"lon":32.85,"bbox":"31.4,38.6,34.1,40.9"})); print([(x["properties"].get("name"),x["properties"].get("street"),x["properties"].get("district"),x["properties"].get("city"),x["geometry"]["coordinates"]) for x in f["features"]])
