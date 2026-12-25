import urllib.request,urllib.parse,re,http.cookiejar
UA={"tel":"Mozilla/5.0 (Linux; Android 14; SM-S911B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36","uyg":"EgoSesliDurak/1.8 (https://github.com/buzluk28-dev/okul-form-toplama)"}
class N(urllib.request.HTTPRedirectHandler):
    def redirect_request(s,r,fp,c,m,h,u): print("   ->",c,u[:400]); return super().redirect_request(r,fp,c,m,h,u)
def g(u,ua):
    o=urllib.request.build_opener(N,urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        r=o.open(urllib.request.Request(u,headers={"User-Agent":UA[ua],"Accept-Language":"tr"}),timeout=20); b=r.read().decode("utf8","replace"); print("  ",r.status,len(b),r.geturl()[:200])
        for p in (r'og:[a-z]+"[^>]*',r'center=[-\d.]+%2C[-\d.]+',r'!3d[-\d.]+!4d[-\d.]+',r'\[null,null,[-\d.]+,[-\d.]+\]',r'0x14[0-9a-f]{14}:0x[0-9a-f]+'): print("     ",p[:12],list(dict.fromkeys(re.findall(p,b)))[:4])
    except Exception as e: print("   hata",e)
print("## baglantilar")
for u in ("https://maps.app.goo.gl/TvPZdQo9HRmnfb4d8","https://goo.gl/maps/tkNXzF2krmR2","https://maps.google.com/?q=An%C4%B1tkabir+Ankara","https://www.google.com/maps/search/?api=1&query=Kocatepe+Camii+Ankara","https://www.google.com/maps/place/Empire/data=!4m2!3m1!1s0x89c259a9b3117469:0xd134e199a405a163"):
    for ua in UA: print("==",ua,u); g(u,ua)
print("## sema")
for p in ("local_actions","maps","saved"):
    try:
        b=urllib.request.urlopen(urllib.request.Request("https://developers.google.com/data-portability/schema-reference/"+p,headers={"User-Agent":UA["tel"]}),timeout=20).read().decode(); t=re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",re.sub(r"(?s)<(script|style).*?</\1>","",b)))
        for k in ("Starred places","abeled","Collections","CSV"):
            for m in list(re.finditer(k,t))[1:3]: print("==",p,k,t[m.start():m.start()+700])
    except Exception as e: print(p,e)
