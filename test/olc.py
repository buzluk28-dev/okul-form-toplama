import urllib.request, json, urllib.parse, time, math
UA={"User-Agent":"EgoSesliDurak/1.6 (https://github.com/buzluk28-dev/okul-form-toplama)"}
def g(u):
    for _ in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode())
        except Exception as e: err=str(e)+(e.read().decode()[:200] if hasattr(e,"read") else ""); time.sleep(1)
    return {"hata":err}
E="https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC="; B="https://api.transitous.org/api/v5/plan?"
RAIL={}
for h in ("M1-D","M4-D","A1-D","B1-D"): RAIL[h]=[(x["kod"],x["ad"]) for x in g(E+"DuraklardanGecisSaatleri&HAT="+h).get("table",[])]; print("## HAT",h," ".join(k for k,_ in RAIL[h])); print("##    ",", ".join(a for _,a in RAIL[h]))
P={"Cubuk":(40.2386,33.0325),"Kizilay":(39.9208,32.8541),"Anitkabir":(39.9250,32.8369),"Sehir Hastanesi":(39.9017,32.7576),"ASTI":(39.9185,32.8120),"Kecioren":(39.9990,32.8640),"Batikent":(39.9685,32.7300),"Umitkoy":(39.9000,32.7000),"Kolej":(39.9235,32.8640),"Etlik SH":(39.9640,32.8280)}
H=lambda s:"%02d:%s"%((int(s[11:13])+3)%24,s[14:16])
def show(d,n=3):
    if "hata" in d: print("     HATA",d["hata"][:300]); return
    for i in d.get("itineraries",[])[:n]: print("     ",H(i["startTime"]),H(i["endTime"])," | ".join("Y%d"%l.get("distance",0) if l["mode"]=="WALK" else "%s:%s[%s>%s %dd %ddk]"%(l["mode"],l["routeShortName"],l["from"]["name"][:14],l["to"]["name"][:14],len(l.get("intermediateStops",[]))+1,l["duration"]//60) for l in i["legs"]))
    if not d.get("itineraries"): print("     yok")
def go(a,b):
    A,Z=P[a],P[b]; base=dict(fromPlace="%f,%f"%A,time="2026-12-25T06:00:00Z",numItineraries=3)
    near=[x for x in g(E+"YakinDuraklar&LAT=%f&LNG=%f&MSF=1800"%Z).get("table",[]) if not x["kod"].isdigit()][:3]
    print("##",a,"->",b,[(x["kod"],x["ad"],x["msf"]) for x in near])
    print("##   yalniz rayli"); show(g(B+urllib.parse.urlencode(dict(base,toPlace="%f,%f"%Z,transitModes="SUBWAY,TRAM,RAIL,SUBURBAN",maxPreTransitTime=1800,maxPostTransitTime=1800))))
    for x in near[:2]:
        for h,L in RAIL.items():
            K=[k for k,_ in L]
            if x["kod"] in K:
                i=K.index(x["kod"])
                for j in (i-1,i+1):
                    if 0<=j<len(K): print("##   via",K[j],"->",x["kod"]); show(g(B+urllib.parse.urlencode(dict(base,toPlace="tr-ankara_"+x["kod"],via="tr-ankara_"+K[j],maxPreTransitTime=1500,maxTransfers=3,additionalTransferTime=3))),2)
for a,b in (("Cubuk","Anitkabir"),("Cubuk","ASTI"),("Cubuk","Sehir Hastanesi"),("Cubuk","Kizilay"),("Cubuk","Kecioren"),("Kizilay","Anitkabir"),("Batikent","Sehir Hastanesi"),("Kecioren","Batikent"),("Cubuk","Etlik SH")): go(a,b)
