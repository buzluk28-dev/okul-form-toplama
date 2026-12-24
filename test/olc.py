import urllib.request, time
from concurrent.futures import ThreadPoolExecutor
def g(u,t=25):
    s=time.time()
    try: r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"EgoSesliDurak/1.4 (Android)"}),timeout=t); b=r.read(); return "TAMAM %d %.1fsn %d %s"%(r.status,time.time()-s,len(b),r.geturl()[:90]),b
    except Exception as e: return "HATA %.1fsn %s"%(time.time()-s,str(e)[:90]),b""
for u in ("https://www.ego.gov.tr/","https://www.ego.gov.tr/otobusnerede","https://egocptngapi.ego.gov.tr/api/geocode?q=kizilay","https://www.google.com/generate_204","https://api.transitous.org/api/v1/geocode?text=kizilay"): print("##",u,g(u)[0])
L="https://egocptsrvand.ego.gov.tr/hibrit/srv.asp?LAN=tr&FNC=Otobus&HAT=487&DURAK=40909"
ok=0
for i in range(14):
    r,b=g(L,15); ok+=r.startswith("TAMAM"); print("## canli",time.strftime("%H:%M:%S",time.gmtime(time.time()+10800)),r,b[:160].decode("utf-8","replace").replace("\n"," ") if b else ""); time.sleep(10)
print("## basarili",ok,"/ 14")
