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
    for i in d.get("itineraries",[]): print("  ",H(i["startTime"]),H(i["endTime"]),i["duration"]//60,"dk akt",i["transfers"]," | ".join("Y%d"%l["distance"] if l["mode"]=="WALK" else "%s[%s %s>%s %s]"%(l["routeShortName"],l["from"]["name"][:16],H(l["startTime"]),l["to"]["name"][:16],H(l["endTime"])) for l in i["legs"]))
for b in ("Kizilay","Anitkabir","Sehir Hastanesi","ASTI","Etlik SH","Esenboga","Kecioren"): show("Cubuk merkez",b)
show("Cubuk merkez","Kizilay",numItineraries=10,maxTransfers=1); show("Cubuk merkez","Sehir Hastanesi",maxTransfers=1,transferTimeFactor=1.5,additionalTransferTime=5)
show("Kizilay","Cubuk merkez",t="2026-12-24T14:00:00Z")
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
