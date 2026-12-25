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
def anytap(t):
    for n, (a, b, c, d) in nodes():
        if n.startswith(t): adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); time.sleep(3); return True
    print("BULUNAMADI:", t); return False
def back(): adb("shell", "input", "keyevent", "4"); time.sleep(1)
def send(t): adb("shell", "am start -a android.intent.action.SEND -t text/plain -n " + P + "/.MainActivity --es android.intent.extra.TEXT '" + t + "'"); time.sleep(9)
def home():
    for _ in range(4):
        if any(n[0] == "EGO Sesli Durak" for n in nodes()) and any(n[0].startswith("Nereye gid") or n[0].startswith("Bir yere") for n in nodes()): return
        adb("shell", "am", "force-stop", P); adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(3); top()
S = S[:5]
top(); tap("Hattı listeden"); time.sleep(8); typ("Numara ya da", "487"); tap("487, "); wait_line(); choose(); show("secim")
for _ in range(3): geo(*S[0]); time.sleep(1)
top(); tap("Yolculuğu başlat"); time.sleep(4); show("ekran basta")
def go(i, n):
    (a, b), (c, d) = S[i], S[i + 1]
    for k in range(1, n + 1): geo(a + (c - a) * k / n, b + (d - b) * k / n); time.sleep(1)
go(0, 12); show("ekran 1"); go(1, 14); go(2, 30); show("ekran 3"); adb("logcat", "-b", "main", "-c"); go(3, 45); show("ekran son"); print(adb("logcat", "-d", "-v", "time", "-s", "SesliDurak:*")); time.sleep(30); show("bitti")
adb("shell", "am", "force-stop", P); home()
send("Ev https://maps.google.com/?q=40.2391,33.0331"); tap("KAYDET"); A = (40.2372, 33.0290); fixes(3)
top(); tap("Kayıtlı yerlerim"); tap("Ev"); tap("Buraya git"); tap("Yürüyerek"); fixes(3); time.sleep(16); pick(0); tap("EVDE DENE"); time.sleep(40); show("yuruyus ekrani"); tap("Yolculuğu durdur"); time.sleep(3); show("durdu")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
