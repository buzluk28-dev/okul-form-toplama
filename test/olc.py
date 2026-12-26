import urllib.request,urllib.parse,json,time,datetime,math
UA="EgoSesliDurak/2.1 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u,ua=UA):
    return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":ua} if ua else {}),timeout=40).read().decode("utf8","replace")
print("## ego")
for u in ("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=YakinDuraklar&LAT=40.2386&LNG=33.0325&MSF=%d","http://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=YakinDuraklar&LAT=40.2386&LNG=33.0325&MSF=%d","https://www.ego.gov.tr/?%d"):
    for ua in (UA,"Dalvik/2.1.0 (Linux; U; Android 14; SM-S911B)","Mozilla/5.0 (Linux; Android 14)"):
        try: x=get(u%8000,ua); print(u[:50],ua[:12],len(x),x[:300].replace("\n"," "))
        except Exception as e: print(u[:50],ua[:12],"hata",e)
print("## yol")
d=(datetime.datetime.utcnow()+datetime.timedelta(hours=12)).replace(hour=8).strftime("%Y-%m-%dT%H:%M:%SZ"); K="39.9208,32.8541"
def yol(ad,f,t,x=""):
    s=time.time()
    try:
        o=json.loads(get("https://api.transitous.org/api/v5/plan?fromPlace=%s&toPlace=%s&time=%s&numItineraries=4%s"%(f,t,d,x))); print(ad,round(time.time()-s,1),"sn yol",len(o["itineraries"]),[[(l["mode"],l.get("routeShortName"),round(l.get("distance") or 0),l["duration"],l["from"]["name"],l["to"]["name"],l["startTime"][11:16]) for l in i["legs"]] for i in o["itineraries"][:2]])
    except Exception as e: print(ad,"hata",e, getattr(e,"read",lambda:b"")()[:300])
for n,f in {"bati":"40.2386,32.9700","bati yakin":"40.2380,32.9950","dogu":"40.2300,33.0950","kuzey":"40.2900,33.0300","esenboga bati":"40.13,32.93"}.items():
    for p in (3600,5400,7200,9000): yol(n+" %d"%p,f,K,"&maxPreTransitTime=%d&maxPostTransitTime=%d&maxTransfers=1"%(p,p))
yol("ters varis uzak",K,"40.2300,33.0950","&maxPreTransitTime=1500&maxPostTransitTime=9000&maxTransfers=1")
print("## duraklar")
for u in ("https://api.transitous.org/api/v1/map/stops?min=40.20,32.93&max=40.28,33.05","https://api.transitous.org/api/v1/reverse-geocode?place=40.2386,32.9700&type=STOP","https://api.transitous.org/api/v1/map/stops?min=40.23,33.02&max=40.25,33.04"):
    try: x=json.loads(get(u)); print(u[36:80],len(x),json.dumps(x[:2],ensure_ascii=False)[:600])
    except Exception as e: print(u[36:80],"hata",e,getattr(e,"read",lambda:b"")()[:200])
print("Post job")
