import urllib.request,urllib.parse,json,time
U="EgoSesliDurak/1.8 (https://github.com/buzluk28-dev/okul-form-toplama)"
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":U}),timeout=40).read().decode())
Y={"ev1":(40.2391,33.0345),"ev2":(40.2372,33.0290),"ev3":(40.2330,33.0370),"ev4":(40.2435,33.0335),"ev5":(40.2290,33.0300)}
D={"muze":(40.238875,33.031557),"lise":(40.235904,33.032783),"adliye":(40.246775,33.029987),"hastane":(40.23039,33.03314)}
P=[(a,b,Y[a],D[b]) for a in Y for b in D]+[("kizilay","sihhiye",(39.92050,32.85400),(39.9290,32.8560)),("etlikdurak","etlikhast",(39.969431,32.833773),(39.96363,32.82801)),("ulus","gar",(39.9415,32.8545),(39.93604,32.84380)),("asti","emek",(39.91821,32.81278),(39.9190,32.8190))]
print("## yollar")
for a,b,p,q in P:
    for ad,o in (("a30",{"maneuver_penalty":30}),("b200",{"maneuver_penalty":200}),("c200y",{"maneuver_penalty":200,"walkway_factor":1.3,"alley_factor":4,"driveway_factor":8,"step_penalty":60})):
        r={"locations":[{"lat":p[0],"lon":p[1]},{"lat":q[0],"lon":q[1]}],"costing":"pedestrian","costing_options":{"pedestrian":o},"alternates":2,"language":"tr-TR","units":"kilometers"}
        try:
            j=get("https://valhalla1.openstreetmap.de/route?json="+urllib.parse.quote(json.dumps(r)))
            for k,t in enumerate([j["trip"]]+[x["trip"] for x in j.get("alternates",[])]):
                l=t["legs"][0]; print("J",json.dumps({"n":a+">"+b,"o":ad,"k":k,"shape":l["shape"],"length":t["summary"]["length"],"maneuvers":[{"type":m["type"],"begin_shape_index":m["begin_shape_index"],"street_names":m.get("street_names",[])[:1]} for m in l["maneuvers"]]},ensure_ascii=False))
        except Exception as x: print("hata",a,b,ad,x)
        time.sleep(1.1)
print("Post job")
