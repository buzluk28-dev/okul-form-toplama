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
    r = [n for n in nodes() if n[0] and n[0] not in ("Hangisi?", "VAZGEÇ") and "yollar" not in n[0] and "için yürüyüş" not in n[0]]
    n, (a, b, c, d) = r[i]; print("SECILEN:", n); adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); time.sleep(1)
def fixes(k):
    for _ in range(k): geo(*A); time.sleep(1)
def typ(hint, text):
    for n, (a, b, c, d) in nodes():
        if n.startswith(hint): adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); break
    else: print("KUTU YOK", hint)
    time.sleep(1); adb("shell", "input", "text", text); time.sleep(2); adb("shell", "input", "keyevent", "111"); time.sleep(1)
def wait_line():
    t = time.time()
    while time.time() - t < 200 and not any("hattı hazır" in n[0] or "indirilemedi" in n[0] for n in nodes()): time.sleep(3)
top(); tap("Hattı listeden"); time.sleep(8); typ("Numara ya da", "487"); tap("487, "); wait_line(); choose()
# Evden 130 m batı, sonra sola (güney) 110 m; durak yolun solunda.
E0 = (40.23986, 33.03297); K = 111195 * math.cos(math.radians(40.24)); T = (40.238875, 33.031557)
def yol():
    la0 = T[0] + 110 / 111195; ln0 = T[1] - 7 / K
    for m in range(0, 131, 2): yield la0, ln0 + (130 - m) / K
    for m in range(2, 111, 2): yield la0 - m / 111195, ln0
Y = list(yol())
def stand(p, n=4):
    for _ in range(n): geo(*p); time.sleep(1)
stand(Y[0]); top(); tap("Yürüdüğüm yolu"); show("kayit aciklama"); tap("BAŞLAT"); stand(Y[0], 4)
for p in Y: geo(*p); time.sleep(1)
stand(Y[-1], 3); log("yol kaydi"); top(); tap("Yol kaydını"); show("bitti"); typ("Yolun ad", "Evden%sduraga"); tap("DEVAM"); time.sleep(7); show("hangi durak"); pick(1); show("yan"); tap("Sol tara"); time.sleep(1); log("kaydedildi")
top(); tap("Kayıtlı yollarım"); show("yollarim"); tap("Evden"); show("yol menusu"); tap("GERI") if False else adb("shell", "input", "keyevent", "4"); time.sleep(1); adb("shell", "input", "keyevent", "4") if any(n[0].startswith("Kayıtlı yollarım") for n in nodes()[:2]) else None
stand(Y[0]); top(); tap("Biniş durağına"); stand(Y[0], 3); time.sleep(9); show("yuruyus secenekleri"); tap("Kendi yolum"); show("ayrinti"); log("oncesi"); tap("YÜRÜYÜŞÜ")
stand(Y[0], 3)
for p in Y: geo(*p); time.sleep(1)
stand(Y[-1], 12); log("kendi yolunda yuruyus"); show("bitis")
top(); tap("Durdur"); A = Y[0]; tap("Kayıtlı yollarım"); tap("Evden"); tap("Ters"); fixes(3); time.sleep(2); show("ters"); tap("EVDE DENE"); time.sleep(45); log("ters deneme"); top(); tap("Durdur")
ask("adliye"); pick(0); time.sleep(1); show("kip"); fixes(1); tap("Yürüyerek"); fixes(3); time.sleep(10); show("adliye yuruyus"); pick(0); show("ayr"); adb("shell", "input", "keyevent", "4"); time.sleep(1)
ask("adliye"); pick(0); time.sleep(1); tap("Toplu"); fixes(4); time.sleep(20); show("toplu"); pick(0); time.sleep(8); show("toplu ayrinti"); log("son")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
