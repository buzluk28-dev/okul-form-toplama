import urllib.request,urllib.parse,json,time,collections
U="EgoSesliDurak/2.0 (https://github.com/buzluk28-dev/okul-form-toplama)"
H=("https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://maps.mail.ru/osm/tools/overpass/api/interpreter")
def ask(h,q):
    t=time.time(); r=urllib.request.urlopen(urllib.request.Request(h,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":U}),timeout=40).read(); return json.loads(r),time.time()-t,len(r)
print("## gecitler")
L={"cubuk ptt-sebanozu":"40.2391,33.0345,40.2380,33.0318,40.2359,33.0328","cubuk ana cadde":"40.2391,33.0331,40.2372,33.0290,40.2467,33.0299","kizilay-sihhiye":"39.9205,32.8540,39.9290,32.8560","asti-emek":"39.9182,32.8128,39.9190,32.8190","etlik":"39.9694,32.8338,39.9636,32.8280"}
def q(p,m): a="(around:%d,%s)"%(m,p); return '[out:json][timeout:20];(node[highway~"^(crossing|traffic_signals|elevator)$"]%s;node[railway=subway_entrance]%s;way[highway~"^(footway|steps|path|pedestrian|cycleway)$"][bridge][bridge!=no]%s;way[highway~"^(footway|steps|path|pedestrian|corridor)$"][tunnel][tunnel!=no][tunnel!=building_passage]%s;)->.a;.a out body geom;way.a;node(w);way(bn)[highway~"^(steps|elevator)$"];out body geom;'%(a,a,a,a)
for h in H[1:]:
    try: d,t,n=ask(h,q(L["etlik"],35)); print("sunucu",h,round(t,1),n,len(d["elements"]))
    except Exception as e: print("sunucu",h,"hata",e)
for k,p in L.items():
    try:
        d,t,n=ask(H[0],q(p,35)); c=collections.Counter()
        for e in d["elements"]:
            g=e.get("tags",{}); c[(e["type"],g.get("highway") or g.get("railway"),"kopru" if "bridge" in g else "tunel" if "tunnel" in g else "",g.get("crossing",""),g.get("crossing:signals",""),g.get("crossing:markings",""),g.get("traffic_signals:sound",""))]+=1
        print("==",k,round(t,1),"sn",n,"bayt"); [print("  ",v,x) for x,v in c.most_common()]
        for e in [e for e in d["elements"] if e["type"]=="way"][:5]: print("   W",json.dumps(e,ensure_ascii=False)[:420])
    except Exception as e: print("==",k,"hata",e)
    time.sleep(3)
b="(40.20,32.98,40.28,33.08)"; d,t,n=ask(H[0],'[out:json];(node[highway~"^(crossing|traffic_signals)$"]%s;way[highway~"footway|steps"][bridge]%s;way[highway~"footway|steps"][tunnel]%s;);out tags;'%(b,b,b)); print("cubuk toplam",collections.Counter((e["type"],e["tags"].get("highway"),e["tags"].get("crossing"),e["tags"].get("bridge"),e["tags"].get("tunnel")) for e in d["elements"]))
print("Post job")
