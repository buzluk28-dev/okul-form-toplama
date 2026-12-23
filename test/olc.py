import urllib.request, json, urllib.parse, time
UA={"User-Agent":"EgoSesliDurak/1.4 (https://github.com/buzluk28-dev/okul-form-toplama)"}
def g(u,body=None):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,data=body,headers={**UA,"Content-Type":"application/json"}),timeout=60).read().decode())
    except Exception as e: return {"hata":str(e)}
B="https://api.transitous.org/api/v5/plan?"
H=lambda s:"%02d:%s"%((int(s[11:13])+3)%24,s[14:16])
P={"Cubuk merkez":(40.2386,33.0325),"Kizilay":(39.9208,32.8541),"Anitkabir":(39.9250,32.8369),"Sehir Hastanesi":(39.9017,32.7576),"ASTI":(39.9185,32.8120),"Etlik SH":(39.9640,32.8280),"Esenboga":(40.1140,32.9930),"Pursaklar":(40.0390,32.8950),"Kecioren":(39.9990,32.8640),"Ulus":(39.9420,32.8545)}
def show(a,b,t="2026-12-24T06:00:00Z",**k):
    d=g(B+urllib.parse.urlencode({**dict(fromPlace="%f,%f"%P[a],toPlace="%f,%f"%P[b],time=t,numItineraries=6),**k})); print("##",a,"->",b,t[11:16],k,d.get("hata",""))
    for i in d.get("itineraries",[]): print("  ",H(i["startTime"]),H(i["endTime"]),i["duration"]//60,"dk akt",i["transfers"]," | ".join("Y%d/%ddk"%(l.get("distance",0),l["duration"]//60) if l["mode"]=="WALK" else "%s[%s %s>%s %s]"%(l["routeShortName"],l["from"]["name"][:16],H(l["startTime"]),l["to"]["name"][:16],H(l["endTime"])) for l in i["legs"]))
K=dict(numItineraries=4,maxPreTransitTime=1500,maxPostTransitTime=1800,additionalTransferTime=3)
for a,b in (("Cubuk merkez","Kizilay"),("Cubuk merkez","Anitkabir"),("Cubuk merkez","Sehir Hastanesi"),("Cubuk merkez","ASTI"),("Cubuk merkez","Etlik SH"),("Kizilay","Cubuk merkez")):
    for mt in (0,1,2): show(a,b,maxTransfers=mt,**K)
E="https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=DuraktanGecisSaatleri&HAT=%s&DURAK=%s"
for h,k in (("487","40909"),("487-3","40909"),("474","40692"),("M1-D","M1")):
    r=g(E%(h,k)).get("table",[]); print("EGO",h,k,r[:1],len(r)," ".join(sorted(x["saat"]+":"+x["dakika"] for x in r)))
for k in ("40909",):
    d=g("https://api.transitous.org/api/v5/stoptimes?"+urllib.parse.urlencode(dict(stopId="tr-ankara_"+k,time="2026-12-23T03:00:00Z",n=150)))
    L={}
    for x in d.get("stopTimes",[]): L.setdefault(x["routeShortName"],[]).append(H(x["place"].get("departure") or x["place"]["arrival"]))
    print("TRANSITOUS",k,str(d)[:200] if not L else ""); [print("   ",a,len(b)," ".join(b)) for a,b in L.items()]
# yuruyus karsilastirmasi
W=[((40.2386,33.0325),(40.2300,33.0290)),((40.2425,33.0290),(40.2378,33.0326)),((39.9208,32.8541),(39.9250,32.8369)),((40.2330,33.0250),(40.2404,33.0287))]
for a,b in W:
    print("## YURU",a,b)
    d=g(B+urllib.parse.urlencode(dict(fromPlace="%f,%f"%a,toPlace="%f,%f"%b,directModes="WALK",transitModes="",maxDirectTime=5400)))
    for x in d.get("direct",[])[:1]:
        l=x["legs"][0]; print("  T",l["distance"],"adim",len(l["steps"]),[ (s["streetName"],s["distance"],s["relativeDirection"][:4]) for s in l["steps"]])
    v=g("https://valhalla1.openstreetmap.de/route",json.dumps({"locations":[{"lat":a[0],"lon":a[1]},{"lat":b[0],"lon":b[1]}],"costing":"pedestrian","costing_options":{"pedestrian":{"type":"blind"}},"directions_options":{"language":"tr-TR"},"units":"kilometers"}).encode())
    if "trip" in v:
        print("  V",v["trip"]["summary"]["length"],v["trip"].get("language")); [print("     ",m["type"],m["instruction"],"|",m.get("verbal_pre_transition_instruction"),round(m["length"]*1000)) for m in v["trip"]["legs"][0]["maneuvers"]]
    else: print("  V",str(v)[:300])
