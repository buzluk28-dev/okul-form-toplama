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
top(); tap("Hattı yükle"); t0 = time.time()
while time.time() - t0 < 300 and not any("hattı hazır" in n[0] or "indirilemedi" in n[0] for n in nodes()): time.sleep(3)
choose(); geo(*S[0]); adb("logcat", "-b", "main", "-c"); top(); tap("Arabada dene"); [(geo(*S[0]), time.sleep(1)) for _ in range(6)]
adb("shell", "input", "keyevent", "223")
def fast(v):
    for (a, b), (c, d) in zip(S, S[1:]):
        L = math.hypot((c - a) * 111195, (d - b) * 111195 * math.cos(math.radians(a))); n = max(1, round(L / v))
        for k in range(n): geo(a + (c - a) * k / n, b + (d - b) * k / n + .0002); time.sleep(.97)
    for k in range(5): geo(S[-1][0] - k * .0002, S[-1][1] + .0002); time.sleep(1)
fast(20); time.sleep(4); log("araba 72 km, ekran kapali"); time.sleep(24)
adb("shell", "input", "keyevent", "224"); adb("shell", "wm", "dismiss-keyguard"); time.sleep(2); top(); tap("Son yolculuğun"); show("kayit"); adb("shell", "input", "keyevent", "4")
A = (40.2386, 33.0325); ask("ankara%ssehir%shastanesi"); adb("shell", "input", "keyevent", "4")
A = (40.2425, 33.0290); ask("cubuk%sdevlet%shastanesi"); pick(0); fixes(18); show("yollar"); pick(0); time.sleep(8); show("ayrinti"); adb("logcat", "-b", "main", "-c"); tap("EVDE DENE"); time.sleep(150); log("evde dene")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
