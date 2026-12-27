import urllib.request,json,time
UA="EgoSesliDurak/2.2 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(q):
    for k in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC="+q,headers={"User-Agent":UA}),timeout=40).read().decode("utf8","replace")).get("table") or []
        except Exception as e: err=e; time.sleep(2)
    print("hata",q,err); return []
pos={}
print("## veri")
def f(x):
    try: return float(str(x).replace(",","."))
    except: return None
for h in ("266","487","M1"):
    t=get("DuraklardanGecisSaatleri&HAT="+h); m={}
    for o in t: m.setdefault(int(o["sira"]),(o["kod"].strip(),o["ad"].strip()))
    r=[]
    for s in sorted(m):
        k,a=m[s]
        if k not in pos:
            d=get("Durak&KOD="+k)
            if d and f(d[0]["lat"]): pos[k]=(f(d[0]["lat"]),f(d[0]["lng"]))
            if k in pos:
                for o in get("YakinDuraklar&LAT=%f&LNG=%f&MSF=1000"%pos[k]):
                    if f(o["lat"]): pos[o["kod"].strip()]=(f(o["lat"]),f(o["lng"]))
        r.append("%d|%s|%s|%s"%(s,k,a,"%f,%f"%pos[k] if k in pos else ""))
    print("HAT",h,len(r))
    for x in r: print(x)
print("Post job")
