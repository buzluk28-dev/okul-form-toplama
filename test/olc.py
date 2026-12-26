import urllib.request,urllib.parse,json,time,datetime
UA="EgoSesliDurak/2.2 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=40).read().decode("utf8","replace")
print("## yol"); seen=set()
def yol(ad,f,d,p,x):
    s=time.time()
    try:
        o=json.loads(get("https://api.transitous.org/api/v5/plan?fromPlace=%s&toPlace=39.9208,32.8541&time=%s&numItineraries=5&maxPreTransitTime=%d&maxPostTransitTime=9000%s"%(f,d,p,x))); print(ad,d,p,x,round(time.time()-s,1),"sn",len(o["itineraries"]))
        for i in o["itineraries"][:3]:
            print("   ",[(l["mode"],l.get("routeShortName"),round(l.get("distance") or 0),l["duration"],l["from"].get("stopId"),l["from"]["name"],l["startTime"][11:16]) for l in i["legs"]])
            for l in i["legs"]:
                if l["mode"]!="WALK": seen.add((l["routeShortName"],l["from"]["stopId"].split("_")[-1]))
    except Exception as e: print(ad,"hata",e)
for f in ("40.2386,32.9700","40.2300,33.0950"):
    for d in ("2026-12-26T19:00:00Z","2026-12-27T03:00:00Z","2026-12-27T06:00:00Z","2026-12-27T08:00:00Z"):
        for x in ("&maxTransfers=0","&maxTransfers=1&additionalTransferTime=3"): yol(f,f,d,9000,x)
print("## ego")
for h,k in sorted(seen):
    try: x=get("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=DuraktanGecisSaatleri&HAT=%s&DURAK=%s"%(h,k)); print(h,k,len(x),x[:160].replace("\n"," "),x.count("saat"))
    except Exception as e: print(h,k,"hata",e)
print("Post job")
