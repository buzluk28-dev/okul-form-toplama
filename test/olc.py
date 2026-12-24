import urllib.request, json, collections
def T(q):
    r=json.loads(urllib.request.urlopen(urllib.request.Request("https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC="+q,headers={"User-Agent":"EgoSesliDurak/1.5 (Android)"}),timeout=40).read().decode()); return r.get("table") or []
r=T("HatAra&QUERY="); print("## adet",len(r),"tekil",len({x["kod"] for x in r})); print("##",json.dumps(r[:3],ensure_ascii=False)); print("## tur",collections.Counter(x.get("tur") for x in r))
print("## harfli",[(x["kod"],x["ad"],x.get("tur")) for x in r if not x["kod"][0].isdigit()][:30]); print("## 487",[(x["kod"],x["ad"]) for x in r if x["kod"].startswith("48")])
for k in [x["kod"] for x in r if not x["kod"][0].isdigit()][:8]: print("## durak",k,len(T("DuraklardanGecisSaatleri&HAT="+k)))
