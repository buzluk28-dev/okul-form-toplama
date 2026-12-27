import urllib.request,json,time
UA="EgoSesliDurak/2.3 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=60).read().decode("utf8","replace"))
C="40.2391,33.0345"
yer={"Baglum meydan":"40.0488,32.8423","Ufuktepe":"40.0149,32.8573","Etlik Sehir H":"39.9790,32.8290","Bilkent Sehir H":"39.9010,32.7590","ASTI":"39.9180,32.8130","Batikent":"39.9680,32.7300","Mamak":"39.9330,32.9120","Dikmen":"39.8800,32.8420","Akyurt":"40.1330,33.0870","Sincan":"39.9660,32.5800","Kecioren":"39.9980,32.8650","Eryaman":"39.9800,32.6400"}
print("## yol")
for d in ("2026-12-28T06:00:00Z",):
  for ad,k in yer.items():
    for f,t,y in ((C,k,"gidis"),(k,C,"donus")):
      print("==",ad,y)
      for pre,post in ((1500,1800),(3600,3600)):
        for n,x in ((0,""),(1,"&additionalTransferTime=3"),(2,"&additionalTransferTime=4")):
          try: o=get("https://api.transitous.org/api/v5/plan?fromPlace=%s&toPlace=%s&time=%s&numItineraries=5&maxPreTransitTime=%d&maxPostTransitTime=%d&maxTransfers=%d%s"%(f,t,d,pre,post,n,x))
          except Exception as e: print("  hata",pre,n,e); continue
          r={}
          for i in o["itineraries"]:
            w=round(sum(l.get("distance") or 0 for l in i["legs"] if l["mode"]=="WALK")); q="+".join(l.get("routeShortName") or "?" for l in i["legs"] if l["mode"]!="WALK"); r.setdefault(q,(round(i["duration"]/60),w))
          print("  ",pre,"en cok",n,"aktarma:",r)
          time.sleep(.3)
print("Post job")
