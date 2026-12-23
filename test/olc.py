import urllib.request, json, urllib.parse, time
def g(u,h={}):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"EgoSesliDurak/1.3 (Android)",**h}),timeout=30); s=r.read().decode("utf-8","replace"); return r.status,s,round(time.time()-t,2)
    except Exception as e: return "HATA",str(e),round(time.time()-t,2)
E="https://egocptsrvand.ego.gov.tr/hibrit/"
def T(q):
    c,s,t=g(E+q)
    try: r=json.loads(s).get("table") or []
    except Exception: r=[]; print("  ??",c,s[:200])
    print("##",q,"adet",len(r),"sn",t); return r
for n in ("Ankara Şehir Hastanesi","Atatürk Bulvarı 100 Çankaya","Anıtkabir"):
    for u in ("https://egocptngapi.ego.gov.tr/api/geocode?"+urllib.parse.urlencode({"address":n}),"https://egocptngapi.ego.gov.tr/api/geocode?"+urllib.parse.urlencode({"q":n}),"https://nominatim.openstreetmap.org/search?"+urllib.parse.urlencode({"q":n,"format":"json","limit":3,"viewbox":"31.5,40.8,34.0,38.7","bounded":1}),"https://photon.komoot.io/api/?"+urllib.parse.urlencode({"q":n,"limit":3,"lat":39.92,"lon":32.85})):
        c,s,t=g(u); print(u[:60],c,t,s[:500].replace("\n"," "))
for la,ln,m in ((39.92077,32.85411,500),(39.9017,32.7576,800),(40.2386,33.0325,1000)):
    r=T(f"action.asp?FNC=YakinDuraklar&LAT={la}&LNG={ln}&MSF={m}"); print(json.dumps(r[:1],ensure_ascii=False)); print([x for x in r if not x["kod"].isdigit()][:4]); L=sorted({h.strip() for x in r for h in x["hatlar"].split(",")}); print(len(L),L[:200])
for h in ("M1","M4","A1","ANKARAY","101","442","220-7"):
    r=T("action.asp?FNC=DuraklardanGecisSaatleri&HAT="+h); print([(x["sira"],x["kod"],x["ad"],x["saat"][:12]) for x in r[:3]], r and len(r[0]["saat"]))
r=T("action.asp?FNC=HatAra&QUERY="); print([(x["kod"],x["ad"],x["tur"]) for x in r if "OTOB" not in x["tur"]]); print(r[:2])
f="39.9612,32.8770"; 
for base in ("https://api.transitous.org/api/v5/plan","https://api.transitous.org/api/v1/plan"):
    c,s,t=g(base+"?fromPlace=40.2386,33.0325&toPlace=39.92077,32.85411&transitModes=TRANSIT"); print(base,c,t,s[:1500])
c,s,t=g("https://api.transitous.org/api/v1/map/stops?min=39.915,32.845&max=39.925,32.86"); print("stops",c,t,s[:800])
