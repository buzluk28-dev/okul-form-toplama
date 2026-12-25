import urllib.request,urllib.parse,json,math,time
U="EgoSesliDurak/1.8 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":U}),timeout=30).read().decode("utf8","replace")
for q in ("Etlik Şehir Hastanesi","Bilkent Şehir Hastanesi","Çubuk Devlet Hastanesi","Çubuk Adliyesi","Kızılay","Ankara Garı","Anıtkabir","AŞTİ","Çubuk Lisesi","Forum Ankara","Hacettepe Hastanesi","Atatürk Caddesi Çubuk"):
    print("##",q); e=urllib.parse.quote(q)
    try:
        for f in json.loads(get("https://photon.komoot.io/api/?limit=10&lat=39.93&lon=32.86&bbox=31.4,38.6,34.1,40.9&q="+e))["features"]:
            p=f["properties"]; x,y=f["geometry"]["coordinates"]; print("P|%.5f,%.5f|%s|%s=%s|%s|%s|%s|%s"%(y,x,p.get("name"),p.get("osm_key"),p.get("osm_value"),p.get("type"),p.get("street"),p.get("district"),p.get("city")))
    except Exception as x: print("photon",x)
    try: print("E",get("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=Duraklar&QUERY="+e)[:1500])
    except Exception as x: print("ego",x)
    time.sleep(1)
print("Post job")
