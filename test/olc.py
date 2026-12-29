import urllib.request,urllib.parse,json,time,gzip,csv,io,math
UA="EgoSesliDurak/2.5 (https://github.com/buzluk28-dev/okul-form-toplama)"
def raw(u,t=60): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=t).read()
print("## rakim"); P=[]
try:
    for r in csv.DictReader(io.StringIO(raw("https://davidmegginson.github.io/ourairports-data/runways.csv").decode())):
        if r["airport_ident"] in ("LTAC","LTAB","LTAD","LTAE","LTFH","LTAN","LTAU","LTBY"):
            for e in ("le","he"):
                if r[e+"_latitude_deg"] and r[e+"_elevation_ft"]: P.append((r["airport_ident"]+" pist "+r[e+"_ident"],float(r[e+"_latitude_deg"]),float(r[e+"_longitude_deg"]),float(r[e+"_elevation_ft"])*.3048))
except Exception as e: print("pist hata",e)
try:
    for s in json.loads(gzip.decompress(raw("https://bulk.meteostat.net/v2/stations/full.json.gz"))):
        l=s["location"]
        if s["country"]=="TR" and l["elevation"] and 39<l["latitude"]<41 and 31.4<l["longitude"]<34.2: P.append(("ist "+s["name"].get("en",""),l["latitude"],l["longitude"],float(l["elevation"])))
except Exception as e: print("istasyon hata",e)
D=[("Cubuk ev yakini",40.2391,33.0345,None),("Cubuk merkez",40.2380,33.0330,None),("Kizilay",39.9208,32.8541,None),("Ulus",39.9410,32.8545,None)]
A=P+D; la=",".join("%.5f"%p[1] for p in A); ln=",".join("%.5f"%p[2] for p in A); S={}
def t(n,f):
    try: S[n]=f()
    except Exception as e: print(n,"hata",e, getattr(e,"read",lambda:b"")()[:200])
t("openmeteo",lambda: json.loads(raw("https://api.open-meteo.com/v1/elevation?latitude=%s&longitude=%s"%(la,ln)))["elevation"])
loc="|".join("%.5f,%.5f"%(p[1],p[2]) for p in A)
for d in ("eudem25m","srtm30m","mapzen","aster30m"):
    t(d,lambda: [x["elevation"] for x in json.loads(raw("https://api.opentopodata.org/v1/%s?locations=%s"%(d,loc.replace("|","%7C"))))["results"]]); time.sleep(1.5)
t("valhalla",lambda: json.loads(raw("https://valhalla1.openstreetmap.de/height?json="+urllib.parse.quote(json.dumps({"shape":[{"lat":p[1],"lon":p[2]} for p in A]}))))["height"])
print("nokta | gercek |"," | ".join(S))
for i,p in enumerate(A): print(p[0],"|","-" if p[3] is None else round(p[3]),"|"," | ".join("-" if v[i] is None else "%d"%round(v[i])+("" if p[3] is None else " (%+d)"%round(v[i]-p[3])) for v in S.values()))
for part in ("pist","ist "):
    for n,v in S.items():
        e=sorted(abs(v[i]-p[3]) for i,p in enumerate(P) if part in p[0] and v[i] is not None)
        if e: print(part,n,"ortalama fark %.1f ortanca %.1f en cok %.0f sayi %d"%(sum(e)/len(e),e[len(e)//2],e[-1],len(e)))
# cevresindeki degisim
for n,y,x,_ in D:
    q=[(y+dy/111195,x+dx/(111195*math.cos(math.radians(y)))) for dy in (-60,0,60) for dx in (-60,0,60)]
    try: v=json.loads(raw("https://api.open-meteo.com/v1/elevation?latitude=%s&longitude=%s"%(",".join("%.6f"%a for a,b in q),",".join("%.6f"%b for a,b in q))))["elevation"]; print("60 metre cevre",n,min(v),max(v))
    except Exception as e: print("cevre hata",e)
print("Post job")
