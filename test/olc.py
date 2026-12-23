# EGO'nun verdiği kalan süreyi ve iki adresin farkını canlı ölçer; otobüsün gerçek varışıyla karşılaştırır.
import urllib.request, json, time, datetime, sys
UA={"User-Agent":"EgoSesliDurak/1.1 (Android)"}
B="https://egocptsrvand.ego.gov.tr/"
def get(p):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+p,headers=UA),timeout=20); s=r.read().decode("utf-8","replace")
        return json.loads(s).get("table") or [], r.geturl(), dict(r.headers), time.time()-t
    except Exception as e: return [], "HATA "+str(e), {}, time.time()-t
def age(x):
    try: return round(time.time()-(datetime.datetime.strptime(x,"%d.%m.%Y %H:%M:%S")-datetime.timedelta(hours=3)).replace(tzinfo=datetime.timezone.utc).timestamp())
    except Exception: return None
STOPS=["40910","40796","40687","40174","30039","40598","40846"]
end=time.time()+float(sys.argv[1])*60; n=0
while time.time()<end:
    t0=time.time()
    for k in STOPS:
        a,u,h,d=get(f"hibrit/srv.asp?LAN=tr&FNC=Otobus&HAT=487&DURAK={k}")
        if n==0: print("URL",u,{x:h[x] for x in h if x.lower() in("cache-control","date","age","expires")})
        for r in a:
            if r.get("arac_no","-")!="-": print("V",int(time.time()),k,r["arac_no"],r.get("saniye"),(r.get("sure")or"").replace("\n"," ").replace(" ","_"),r.get("durak_sira_no"),r.get("secili_durak_sira_no"),r.get("lat"),r.get("lng"),r.get("hiz"),age(r.get("konum_tarihi")),json.dumps(r.get("trafik"),ensure_ascii=False).replace(" ","") if n%10==0 else "")
        if n%6==0:
            b,u,_,_=get(f"mblSrv14/service.asp?FNC=Otobus&VER=3.1.0&LAN=tr&HAT=487&DURAK={k}")
            for r in b:
                if r.get("arac_no","-")!="-": print("W",int(time.time()),k,r["arac_no"],r.get("saniye"),(r.get("sure")or"").replace(" ","_"),r.get("durak_sira_no"),age(r.get("konum_tarihi")))
        time.sleep(.3)
    n+=1; sys.stdout.flush(); time.sleep(max(0,30-(time.time()-t0)))
