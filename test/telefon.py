# Sanal telefonda ekranı metinlerinden okuyarak dener.
import subprocess, re, time, sys, html
def adb(*a): return subprocess.run(["adb", *a], capture_output=True, text=True).stdout
P = "tr.buzluk.seslidurak"
W, H = map(int, re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size"))[-1])
def nodes():
    for _ in range(5):
        adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); x = adb("shell", "cat", "/sdcard/u.xml")
        r = [(html.unescape(m[1]), tuple(map(int, m.group(2, 3, 4, 5)))) for m in re.finditer(r'<node[^>]*? text="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)]
        if r: return r
        time.sleep(2)
    return []
def show(t): print("==", t); [print("  ", n[0][:300]) for n in nodes() if n[0]]; sys.stdout.flush()
def swipe(a, b): adb("shell", "input", "swipe", str(W // 2), str(int(H * a)), str(W // 2), str(int(H * b)), "300"); time.sleep(1)
def top(): [swipe(.35, .85) for _ in range(4)]
def tap(t):
    for _ in range(9):
        for n, (a, b, c, d) in nodes():
            if n.startswith(t) and d - b > 60 and d < H * .97: adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); time.sleep(2); return True
        swipe(.75, .5)
    print("BULUNAMADI:", t); return False
def log(t): print("== SES:", t); print("\n".join(l[l.index("SesliDurak:"):] for l in adb("logcat", "-d", "-s", "SesliDurak:*").splitlines() if "SesliDurak:" in l)); adb("logcat", "-b", "main", "-c"); sys.stdout.flush()
def geo(la, ln): adb("emu", "geo", "fix", str(ln), str(la))
S = [(40.238875,33.031557),(40.237762,33.03264),(40.235904,33.032783),(40.231405,33.033397),(40.229636,33.033582)]
def drive(n):
    for (a, b), (c, d) in zip(S, S[1:]):
        for k in range(n): geo(a + (c - a) * k / n, b + (d - b) * k / n); time.sleep(1)
    for _ in range(6): geo(*S[-1]); time.sleep(1)
def choose():
    top(); tap("Bineceğim"); tap("6. "); tap("İneceğim"); tap("10. ")

print(adb("install", "-r", sys.argv[1]))
for p in ("ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "POST_NOTIFICATIONS"): adb("shell", "pm", "grant", P, "android.permission." + p)
adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(5); show("acilis")
tap("Hattı yükle"); t0 = time.time()
while time.time() - t0 < 300:
    if any("hattı hazır" in n[0] or "indirilemedi" in n[0] for n in nodes()): break
    time.sleep(3)
import urllib.request, json
def ego():
    q = urllib.request.Request("https://egocptsrvand.ego.gov.tr/hibrit/srv.asp?LAN=tr&FNC=Otobusler&DURAK=11644", headers={"User-Agent": "EgoSesliDurak/1.2 (test)"})
    t = json.loads(urllib.request.urlopen(q, timeout=20).read().decode())["table"]
    return [(r["hat_kod"], r["arac_no"], r["saniye"], r["sure"], r["durak_sira_no"] + "/" + r["secili_durak_sira_no"]) for r in t if r.get("arac_no", "-") != "-" and r["sure"] != "Geçti"]
top(); tap("Bineceğim"); 
for n, (a, b, c, d) in nodes():
    if n == "Durak ara": adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2))
time.sleep(1); adb("shell", "input", "text", "opera"); time.sleep(1); tap("81. "); 
top(); tap("Duraktan geçen"); time.sleep(4)
for k in range(5):
    print("-- program:", [n[0] for n in nodes() if " dakika" in n[0] or "durakta" in n[0] or "gelmek" in n[0]][:6]); print("   EGO    :", sorted(ego(), key=lambda x: int(x[2]))[:6]); sys.stdout.flush(); time.sleep(16)
row = [n[0] for n in nodes() if re.search(r": [3-6] dakika", n[0])]; print("secilen:", row[:1])
tap((row or [n[0] for n in nodes() if " dakika" in n[0]])[0]); time.sleep(3); show("secim sonrasi")
adb("logcat", "-b", "main", "-c"); hat = (row or ["?"])[0].split(":")[0]
for k in range(30):
    print(time.strftime("%H:%M:%S"), [x for x in ego() if x[0] == hat][:3]); time.sleep(15)
    for l in adb("logcat", "-d", "-v", "time", "-s", "SesliDurak:*").splitlines():
        if "SesliDurak" in l: print("   SES", l[6:14], l.split("): ", 1)[-1])
    adb("logcat", "-b", "main", "-c"); sys.stdout.flush()
top(); tap("Neredeyim"); time.sleep(5); log("neredeyim"); top(); tap("Durdur"); time.sleep(2)
top(); tap("Duraktan geçen"); time.sleep(4); row = [n[0] for n in nodes() if "sonraki hareket" in n[0]]
for _ in range(4):
    if row: break
    swipe(.7, .4); row = [n[0] for n in nodes() if "sonraki hareket" in n[0]]
print("sefer:", row[:1]); tap(row[0][:14]) if row else None; time.sleep(15); log("sonraki sefer")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[-5000:])
