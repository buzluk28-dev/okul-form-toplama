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
def typ(hint, text):
    for n, (a, b, c, d) in nodes():
        if n.startswith(hint): adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); break
    else: print("KUTU YOK", hint)
    time.sleep(1); adb("shell", "input", "text", text); time.sleep(2); adb("shell", "input", "keyevent", "111"); time.sleep(1)
def wait_line():
    t = time.time()
    while time.time() - t < 200 and not any("hattı hazır" in n[0] or "indirilemedi" in n[0] for n in nodes()): time.sleep(3)
top(); tap("Hattı listeden"); time.sleep(8); show("tum hatlar")
typ("Numara ya da", "487"); show("487 arama"); 
adb("shell", "input", "keyevent", "4"); time.sleep(1); top(); tap("Hattı listeden"); time.sleep(3); typ("Numara ya da", "cubuk%sulus"); show("cubuk ulus arama"); tap("487-3"); wait_line(); top(); show("listeden secildi"); print("kutu", [n[0] for n in nodes() if "487" in n[0]])
top(); tap("Hattı listeden"); time.sleep(3); show("yuklu ustte"); adb("shell", "input", "keyevent", "4"); time.sleep(1)
def save(name, at):
    for _ in range(4): geo(*at); time.sleep(1)
    top(); tap("Bulunduğum yeri")
    for _ in range(4): geo(*at); time.sleep(1)
    show("kaydet"); typ("Bu yerin adı", name); tap("KAYDET"); time.sleep(1); show("kaydedildi")
save("Is", (40.2386, 33.0325)); save("Ev", (40.2300, 33.0290)); save("ev", (40.2301, 33.0291)); tap("ESKISI"); time.sleep(1)
top(); tap("Nereye gideceksiniz"); show("nereye"); tap("Kayıtlı yer: Is"); 
for _ in range(25): geo(40.2300, 33.0290); time.sleep(1)
show("kayitli yere yol"); adb("shell", "input", "keyevent", "4"); time.sleep(1)
top(); tap("Kayıtlı yerlerim"); show("yerlerim"); tap("Ev"); show("secenekler"); tap("Adını"); adb("shell", "input", "text", "Yuva"); adb("shell", "input", "keyevent", "111"); tap("KAYDET"); time.sleep(1); top(); tap("Kayıtlı yerlerim"); tap("Yuva"); tap("Sil"); tap("SIL"); time.sleep(1); top(); tap("Kayıtlı yerlerim"); show("silindikten sonra"); adb("shell", "input", "keyevent", "4")
def yol(q, at, k=0):
    global A
    A = at; ask(q); pick(k); t = time.time()
    while time.time() - t < 60 and not any("yollar" in n[0] or "bulunamadı" in n[0] for n in nodes()): geo(*A); time.sleep(1)
    print("sure sn", round(time.time() - t)); show("YOL " + q)
yol("anitkabir", (40.2386, 33.0325)); adb("shell", "input", "keyevent", "4"); time.sleep(1)
yol("asti", (40.2386, 33.0325)); adb("shell", "input", "keyevent", "4"); time.sleep(1)
yol("batikent%smetro", (39.9205, 32.8545)); c = [n[0] for n in nodes() if n[0] and n[0] != "VAZGEÇ" and "yollar" not in n[0]]; pick(next((i for i, x in enumerate(c) if "metrosu" in x), 0)); time.sleep(8); show("ayrinti"); adb("logcat", "-b", "main", "-c"); tap("EVDE DENE"); time.sleep(100); log("metro")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
