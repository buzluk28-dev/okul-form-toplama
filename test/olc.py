import urllib.request,urllib.parse,json,time,datetime,math
UA="EgoSesliDurak/2.1 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=40).read().decode("utf8","replace")
E="https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC="
print("## durak")
Y={"cubuk bati 5km":(40.2386,32.9700),"cubuk dogu 5km":(40.2300,33.0950),"sirkeli yani":(40.17,32.93),"merkez":(40.2386,33.0325),"kizilcahamam":(40.47,32.65),"cok uzak":(40.35,33.20)}
near={}
for n,(a,b) in Y.items():
    for m in (1500,3000,6000,10000,20000):
        try:
            t=time.time(); j=json.loads(get(E+"YakinDuraklar&LAT=%s&LNG=%s&MSF=%d"%(a,b,m))); r=j if isinstance(j,list) else (j.get("data") or [{}])[0].get("table_durak") or next((v for k,v in ((j.get("data") or [{}])[0]).items() if isinstance(v,list)),[])
            print(n,m,len(r),round(time.time()-t,1),[(x.get("kod"),x.get("ad"),x.get("msf"),x.get("hatlar")) for x in r[:4]],"son",[(x.get("msf")) for x in r[-1:]]); near[n]=r
        except Exception as x: print(n,m,"hata",x)
if near: print(json.dumps(j,ensure_ascii=False)[:500])
print("## yol")
d=(datetime.datetime.utcnow()+datetime.timedelta(hours=12)).replace(hour=8).strftime("%Y-%m-%dT%H:%M:%SZ"); K="39.9208,32.8541"
def yol(ad,f,t,x=""):
    try:
        o=json.loads(get("https://api.transitous.org/api/v5/plan?fromPlace=%s&toPlace=%s&time=%s&numItineraries=4%s"%(f,t,d,x))); print(ad,"yol",len(o["itineraries"]),"direkt",len(o.get("direct",[])),[[(l["mode"],l.get("routeShortName"),round(l.get("distance") or 0),l["from"]["name"],l["to"]["name"]) for l in i["legs"]] for i in o["itineraries"][:2]])
    except Exception as e: print(ad,"hata",e, getattr(e,"read",lambda:b"")()[:200])
for n in list(Y)[:3]:
    f="%s,%s"%Y[n]; yol(n+" 25dk",f,K,"&maxPreTransitTime=1500"); yol(n+" 90dk",f,K,"&maxPreTransitTime=5400"); 
    if near.get(n): s=near[n][0]; yol(n+" duraktan","%s,%s"%(s["lat"],s["lng"]) if s.get("lat") else "tr-ankara_"+s["kod"],K,"&maxPreTransitTime=900&maxTransfers=1")
print("Post job")
