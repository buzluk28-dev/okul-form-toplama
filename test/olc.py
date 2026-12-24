import urllib.request, json, urllib.parse, time, math, itertools
UA={"User-Agent":"EgoSesliDurak/1.7 (https://github.com/buzluk28-dev/okul-form-toplama)"}
def g(u):
    for _ in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode())
        except Exception as e: err=str(e)+(e.read().decode()[:200] if hasattr(e,"read") else ""); time.sleep(1.5)
    return {"hata":err}
D=lambda a,b:math.hypot((a[0]-b[0])*111195,(a[1]-b[1])*111195*math.cos(math.radians(a[0])))
P={"Kurbantepe":(40.239363,33.025679),"Koprubasi":(40.238903,33.027844),"SehirMuzesi":(40.238875,33.031557),"EskiSabanozu":(40.237762,33.03264),"CubukLisesi":(40.235904,33.032783),"TapuKadastro":(40.239598,33.032659),"PasaMezarligi":(40.237343,33.036906),"PTT":(40.241309,33.028736),"AbdulhamitHan":(40.246488,33.035415),"Adliye":(40.246775,33.029987),"SehitAhmetCam":(40.240586,33.021316),"Hastane":(40.229794,33.033927),"YavuzSelim":(40.240933,33.032713)}
def turns(m): return sum(1 for x in m if x["type"] in (10,11,12,13,14,15))
def V(a,b,ped,full=False):
    q={"locations":[{"lat":a[0],"lon":a[1]},{"lat":b[0],"lon":b[1]}],"costing":"pedestrian","costing_options":{"pedestrian":ped},"language":"tr-TR"}
    d=g("https://valhalla1.openstreetmap.de/route?json="+urllib.parse.quote(json.dumps(q))); time.sleep(.6)
    if "trip" not in d: return d.get("hata","?")[:80] if not full else None
    m=d["trip"]["legs"][0]["maneuvers"]; return (round(d["trip"]["summary"]["length"]*1000),turns(m)) if not full else m
def O(a,b):
    d=g("https://routing.openstreetmap.de/routed-foot/route/v1/foot/%f,%f;%f,%f?steps=true&overview=false"%(a[1],a[0],b[1],b[0])); time.sleep(.6)
    if "routes" not in d: return d.get("hata")
    s=d["routes"][0]; return round(s["distance"]),sum(1 for x in s["legs"][0]["steps"] if x["maneuver"].get("modifier","") in ("left","right","sharp left","sharp right"))
def T(a,b):
    d=g("https://api.transitous.org/api/v5/plan?"+urllib.parse.urlencode(dict(fromPlace="%f,%f"%a,toPlace="%f,%f"%b,directModes="WALK",transitModes="",maxDirectTime=5400))); x=d.get("direct") or []
    return round(x[0]["legs"][0]["distance"]) if x else None
pairs=[("Hastane","EskiSabanozu"),("PTT","EskiSabanozu"),("Adliye","SehirMuzesi"),("AbdulhamitHan","YavuzSelim"),("SehitAhmetCam","PTT"),("PasaMezarligi","SehirMuzesi"),("Kurbantepe","TapuKadastro"),("Adliye","PasaMezarligi"),("CubukLisesi","Koprubasi"),("PTT","Hastane"),("SehitAhmetCam","CubukLisesi"),("AbdulhamitHan","PTT")]

def A(a,b,ped,alt=0):
    q={"locations":[{"lat":a[0],"lon":a[1]},{"lat":b[0],"lon":b[1]}],"costing":"pedestrian","costing_options":{"pedestrian":ped},"language":"tr-TR"}
    if alt: q["alternates"]=alt
    d=g("https://valhalla1.openstreetmap.de/route?json="+urllib.parse.quote(json.dumps(q))); time.sleep(.6)
    if "trip" not in d: return [str(d)[:80]]
    r=[]
    for t in [d]+[x for x in d.get("alternates",[])]:
        m=t["trip"]["legs"][0]["maneuvers"]; r.append((round(t["trip"]["summary"]["length"]*1000),turns(m)," > ".join("%s%d"%((x.get("street_names") or ["?"])[0][:14]+" ",round(x["length"]*1000)) for x in m if x["length"]>0)))
    return r
for a,b in pairs:
    print("##",a,"->",b)
    for n,p,alt in (("simdi",{"type":"blind"},0),("mp60",{"maneuver_penalty":60},0),("mp120",{"maneuver_penalty":120},0),("alt",{"maneuver_penalty":30},2)):
        for x in A(P[a],P[b],p,alt): print("    ",n,x)
