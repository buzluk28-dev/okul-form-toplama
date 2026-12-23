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
import json, math
A = (40.2386, 33.0325)
def ask(q):
    for _ in range(3): geo(*A); time.sleep(1)
    top(); tap("Nereye gideceksiniz"); 
    for n, (a, b, c, d) in nodes():
        if n == "Yer adı ya da adres": adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2))
    time.sleep(1); adb("shell", "input", "text", q); time.sleep(1); adb("shell", "input", "keyevent", "111"); time.sleep(1); show("soru"); tap("ARA"); time.sleep(9); show("sonuclar " + q)
def pick(i):
    r = [n for n in nodes() if n[0] and n[0] not in ("Hangisi?", "VAZGEÇ") and "yollar" not in n[0]]
    n, (a, b, c, d) = r[i]; print("SECILEN:", n); adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); time.sleep(1)
def fixes(k):
    for _ in range(k): geo(*A); time.sleep(1)
ask("anitkabir"); pick(0); fixes(12); show("anitkabir yollari"); pick(0); time.sleep(1); show("ayrinti"); adb("shell", "input", "keyevent", "4")
ask("esenboga%sjandarma"); pick(0); fixes(12); show("yollar"); 
bus = next((i for i, n in enumerate([n for n in nodes() if n[0] and n[0] != "VAZGEÇ" and "yollar" not in n[0]]) if "otobüsü" in n[0]), 0); pick(bus); show("ayrinti")
adb("logcat", "-b", "main", "-c"); tap("YÖNLENDİRMEYİ"); time.sleep(3)
plan = json.loads(adb("shell", "run-as", P, "cat", "files/plan.json")); print("adimlar", [(l["mode"], l.get("routeShortName"), l.get("distance"), len(l.get("intermediateStops", []))) for l in plan["legs"]])
def dec(e, p):
    i = a = b = 0; r = []
    while i < len(e):
        d = []
        for _ in range(2):
            v = s = 0
            while True:
                c = ord(e[i]) - 63; i += 1; v |= (c & 31) << s; s += 5
                if c < 32: break
            d.append(~(v >> 1) if v & 1 else v >> 1)
        a += d[0]; b += d[1]; r.append((a / 10**p, b / 10**p))
    return r
def go(pts, step):
    for p, q in zip(pts, pts[1:]):
        d = math.hypot((q[0] - p[0]) * 111195, (q[1] - p[1]) * 111195 * math.cos(math.radians(p[0]))); n = max(1, round(d / step))
        for k in range(1, n + 1): geo(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n); time.sleep(.95)
adb("shell", "input", "keyevent", "223")
for j, l in enumerate(plan["legs"]):
    g = dec(l["legGeometry"]["points"], l["legGeometry"].get("precision", 6))
    if l["mode"] == "WALK": go(g, 3)
    else:
        S2 = [l["from"], *l.get("intermediateStops", []), l["to"]]; go([(x["lat"], x["lon"]) for x in S2], 45)
    for _ in range(5): geo(l["to"]["lat"], l["to"]["lon"]); time.sleep(1)
    log("adim %d %s" % (j + 1, l["mode"]))
adb("shell", "input", "keyevent", "224"); adb("shell", "wm", "dismiss-keyguard"); time.sleep(20)
ask("cubuk%sdevlet%shastanesi"); pick(0); fixes(12); show("yollar"); pick(0); tap("EVDE DENE"); time.sleep(100); log("evde dene"); top(); tap("Sonraki adıma"); time.sleep(4); log("sonraki adim"); top(); tap("Durdur"); time.sleep(6); show("son")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[-5000:])
