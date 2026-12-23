import urllib.request, json, urllib.parse, time, datetime, math
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"EgoSesliDurak/1.4 (https://github.com/buzluk28-dev/okul-form-toplama)"}
def g(u):
    for _ in range(2):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode())
        except Exception as e: err=str(e); time.sleep(1)
    return {"hata":err}
B="https://api.transitous.org/api/v5/plan?"; E="https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=DuraktanGecisSaatleri&HAT=%s&DURAK=%s"
P={"Cubuk":(40.2386,33.0325),"Kizilay":(39.9208,32.8541),"Anitkabir":(39.9250,32.8369),"Sehir Hastanesi":(39.9017,32.7576),"ASTI":(39.9185,32.8120),"Etlik SH":(39.9640,32.8280),"Esenboga":(40.1140,32.9930),"Kecioren":(39.9990,32.8640),"Batikent":(39.9685,32.7300),"Umitkoy":(39.9000,32.7000),"Akyurt":(40.1310,33.0860)}
mn=lambda s:((int(s[11:13])+3)%24)*60+int(s[14:16]); H=lambda m:"%02d:%02d"%(m//60%24,m%60)
memo={}
def times(h,k):
    if (h,k) not in memo:
        t=[]
        for x in g(E%(urllib.parse.quote(h),k)).get("table",[]) or []:
            v=int(x["saat"])*60+int(x["dakika"]); t.append(v+1440 if v<180 else v)
        memo[h,k]=sorted(set(t))
    return memo[h,k]
def suggest(a,b,start=9*60):
    A,Z=P[a],P[b]; t="2026-12-24T%02d:%02d:00Z"%(start//60-3,start%60); its=[]
    near=g("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=YakinDuraklar&LAT=%f&LNG=%f&MSF=1300"%Z).get("table",[]) or []
    rail=[x for x in near if not x["kod"].isdigit() and not x["kod"].startswith("B")][:2]; busst=[x for x in near if x["kod"].isdigit()][:1]
    base=dict(fromPlace="%f,%f"%A,time=t,maxPreTransitTime=1500)
    ks=[dict(base,toPlace="%f,%f"%Z,maxPostTransitTime=1800,numItineraries=5,maxTransfers=m,**({"additionalTransferTime":2+m} if m else {})) for m in (0,1,2)]
    ks+=[dict(base,toPlace="tr-ankara_"+x["kod"],numItineraries=4,maxTransfers=2,additionalTransferTime=3) for x in rail+busst]
    ext=[0,0,0]+[float(x["msf"])*1.3 for x in rail+busst]
    def q(k): return g(B+urllib.parse.urlencode(k))
    with ThreadPoolExecutor(6) as ex: rs=list(ex.map(q,ks))
    out={}
    for d,extra in zip(rs,ext):
        for i in d.get("itineraries",[]):
            L=[dict(l) for l in i["legs"]]; bad=False
            if extra: L.append(dict(mode="WALK",distance=extra,duration=extra/1.2))
            T=[l for l in L if l["mode"]!="WALK"]
            sig=tuple((l["routeShortName"],l["from"].get("stopId"),l["to"].get("stopId")) for l in T)
            w=sum(l.get("distance",0) for l in L if l["mode"]=="WALK")
            if sig in out and out[sig] and out[sig][2]<=w: continue
            now=start; txt=[]; dep0=None
            for l in L:
                dur=max(1,round(l["duration"]/60))
                if l["mode"]=="WALK": now+=round(l.get("distance",0)/70)+(1 if l.get("distance",0)>20 else 0); 
                else:
                    ts=times(l["routeShortName"],l["from"]["stopId"].split("_")[-1]); n=[x for x in ts if x>=now+(1 if not txt else 3)]
                    if not n: bad=True; break
                    if dep0 is None: dep0=n[0]; pre=now-start
                    now=n[0]+dur; txt.append("%s[%s %s>%s %s %dd]"%(l["routeShortName"],l["from"]["name"][:14],H(n[0]),l["to"]["name"][:14],H(now),len(l.get("intermediateStops",[]))+1))
            if bad: out[sig]=None; continue
            short=sum(1 for l in T if l["duration"]<=300 or len(l.get("intermediateStops",[]))<3)
            cost=(now-start)+12*(len(T)-1)+w/100+(10*short if len(T)>1 else 0)
            out[sig]=(cost,now,w,txt,len(T)-1,dep0-pre)
    r=sorted(x for x in out.values() if x); keep=[]
    for x in r:
        if keep and x[0]>keep[0][0]*1.35+10: continue
        if any(y[4]<x[4] and y[1]<=x[1]+12 for y in keep): continue
        keep.append(x)
    print("##",a,"->",b,H(start),"aday",len(out),"gecerli",len(r))
    for c,arr,w,txt,n,d in keep[:5]: print("   maliyet %d cikis %s varis %s aktarma %d yurume %d  %s"%(c,H(d),H(arr),n,w,"  +  ".join(txt)))
for b in ("Kizilay","Anitkabir","Sehir Hastanesi","ASTI","Etlik SH","Esenboga","Kecioren","Batikent","Umitkoy","Akyurt"): suggest("Cubuk",b)
suggest("Kizilay","ASTI"); suggest("Kizilay","Anitkabir"); suggest("Sehir Hastanesi","Cubuk",16*60); suggest("Batikent","Kizilay")
for k in ("A1","A2","M1"):
    d=g("https://api.transitous.org/api/v5/stoptimes?"+urllib.parse.urlencode(dict(stopId="tr-ankara_"+k,time="2026-12-24T06:00:00Z",n=12))); print(k,[(x["routeShortName"],x["headsign"][:20],(x["place"].get("departure") or "")[11:16]) for x in d.get("stopTimes",[])][:8],d.get("hata"))
print("A1-D",times("A1-D","A2")[:5],"A1-G",times("A1-G","A2")[:5])
r=g("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=DuraklardanGecisSaatleri&HAT=A1-D").get("table",[]); print("A1-D duraklar",[(x["sira"],x["kod"],x["ad"]) for x in r])
