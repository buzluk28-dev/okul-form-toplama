import urllib.request, urllib.error, time, json
class N(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a): return None
o=urllib.request.build_opener(N)
B="https://egocptsrvand.ego.gov.tr/"
for ua in ("EgoSesliDurak/1.4 (Android)","Mozilla/5.0"):
    for p in ("hibrit/srv.asp?LAN=tr&FNC=Otobus&HAT=487&DURAK=40909","hibrit/srv.asp?LAN=tr&FNC=Otobusler&DURAK=40909","hibrit/srv.asp?LAN=tr&FNC=Otobusler&DURAK=11644","mblSrv14/service.asp?FNC=Otobus&VER=3.1.0&LAN=tr&HAT=487&DURAK=40909","mblSrv14/service.asp?FNC=Otobusler&VER=3.1.0&LAN=tr&DURAK=40909","hibrit/action.asp?FNC=Durak&KOD=40909","hibrit/action.asp?FNC=DuraktanGecisSaatleri&HAT=487&DURAK=40909"):
        u=B+p
        for hop in range(5):
            t=time.time()
            try: r=o.open(urllib.request.Request(u,headers={"User-Agent":ua}),timeout=25); c,h,b=r.status,r.headers,r.read()
            except urllib.error.HTTPError as e: c,h,b=e.code,e.headers,e.read()
            except Exception as e: print("##",u,"HATA",repr(e),round(time.time()-t,1)); break
            print("##",c,round(time.time()-t,2),len(b),u,"->",h.get("Location"),h.get("Content-Type"))
            if h.get("Location"): u=urllib.request.urljoin(u,h["Location"]) if hasattr(urllib.request,"urljoin") else __import__("urllib.parse").parse.urljoin(u,h["Location"]); continue
            print("     ",b[:900].decode("utf-8","replace").replace("\n"," ").replace("\r"," ")); break
