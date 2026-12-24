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

print(adb("install", "-r", "test/eski.apk"))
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
import socket
def ver(): print("surum", re.findall(r"versionName=\S+", adb("shell", "dumpsys", "package", P)))
ver(); top(); tap("Hattı yükle"); t0 = time.time()
while time.time() - t0 < 300 and not any("hattı hazır" in n[0] or "indirilemedi" in n[0] for n in nodes()): time.sleep(3)
choose(); print(adb("install", "-r", sys.argv[1])); ver()
adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(25)
print("tarife kaydi", adb("shell", "run-as", P, "cat", "files/hat_487.json")[:260]); show("yukseltme sonrasi")
top(); tap("Otobüsüm nerede"); time.sleep(9); show("EGO acikken"); adb("shell", "input", "keyevent", "4")
print("root", adb("root")); time.sleep(5); subprocess.run(["adb", "wait-for-device"])
ips = {x[4][0] for x in socket.getaddrinfo("egocptsrvand.ego.gov.tr", 443, socket.AF_INET)}; print(ips)
for x in ips: print(adb("shell", "iptables", "-I", "OUTPUT", "-d", x, "-j", "DROP"))
def timed(name, words):
    top(); tap(name); t = time.time()
    while time.time() - t < 90 and not any(w in n[0] for n in nodes() for w in words): time.sleep(1)
    print("sure sn", round(time.time() - t)); show(name + " / EGO kapali")
timed("Otobüsüm nerede", ["yanıt vermiyor", "bağlantısı yok"]); adb("shell", "input", "keyevent", "4")
timed("Duraktan geçen", ["yanıt vermiyor", "bağlantısı yok"]); adb("shell", "input", "keyevent", "4")
adb("logcat", "-b", "main", "-c"); top(); tap("Otobüs yaklaşınca"); time.sleep(75); log("bekleme, EGO kapali")
for x in ips: adb("shell", "iptables", "-D", "OUTPUT", "-d", x, "-j", "DROP")
time.sleep(50); log("EGO geri geldi"); top(); tap("Durdur"); time.sleep(3)
for x in ips: adb("shell", "iptables", "-I", "OUTPUT", "-d", x, "-j", "DROP")
A = (40.2386, 33.0325); ask("anitkabir"); pick(0); fixes(5); t = time.time()
while time.time() - t < 120 and not any("yollar" in n[0] or "alınamadı" in n[0] for n in nodes()): geo(*A); time.sleep(1)
print("sure sn", round(time.time() - t)); show("yol, EGO kapali"); adb("shell", "input", "keyevent", "4")
S.insert(0, (40.2375, 33.0215)); choose(); top(); tap("Bineceğim"); tap("4. "); tap("İneceğim"); tap("9. ")
S = S[1:]; geo(*S[0]); adb("logcat", "-b", "main", "-c"); top(); tap("Arabada dene"); [(geo(*S[0]), time.sleep(1)) for _ in range(5)]
def fast(v):
    for (a, b), (c, d) in zip(S[:-1], S[1:]):
        L = math.hypot((c - a) * 111195, (d - b) * 111195 * math.cos(math.radians(a))); n = max(1, round(L / v))
        for k in range(n): geo(a + (c - a) * k / n, b + (d - b) * k / n + .0002); time.sleep(.97)
    for k in range(3): geo(*S[-1]); time.sleep(1)
fast(15); time.sleep(16); log("araba"); time.sleep(16); top(); tap("Son yolculuğun"); time.sleep(2)
print("== kayit\n", adb("shell", "cat", "/data/data/" + P + "/files/kayit.txt"))
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
