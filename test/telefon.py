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
    r = [n for n in nodes() if n[0] and n[0] not in ("Hangisi?", "Bulunan yer", "Yürüyüş yolu", "VAZGEÇ") and "yollar" not in n[0] and "için yürüyüş" not in n[0]]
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
def loc(on): adb("shell", "cmd", "location", "set-location-enabled", "true" if on else "false")
import re as _re
G = "com.google.android.apps.maps"
def go(u, f, ad):
    adb("shell", "am start " + f + " -a android.intent.action.VIEW -d '" + u + "' -p " + G); time.sleep(14)
    print("== ONCE", [l.strip()[-90:] for l in adb("shell", "dumpsys", "window").splitlines() if "mCurrentFocus" in l][-1:]); show(ad)
    for t in ("GOT IT", "Got it", "SKIP", "Skip", "ACCEPT", "Accept & continue", "OK", "CONTINUE", "Continue", "While using the app", "START", "Start"):
        if any(n[0] == t for n in nodes()): tap(t); time.sleep(5); show(ad + " sonra " + t)
    print(adb("shell", "dumpsys", "notification", "--noredact")[:0]); print("BILDIRIM", _re.findall(r"android.(?:title|text|subText|bigText)=\\w+ \\(([^)]*)\\)", adb("shell", "dumpsys", "notification", "--noredact"))[:12])
print("TALKBACK", adb("shell", "pm list packages | grep -i -E 'talkback|marvin|accessibility'"))
adb("shell", "am", "force-stop", P); adb("shell", "pm", "clear", P); adb("logcat", "-c"); A = (40.2391, 33.0345); fixes(3); adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(4); show("ilk acilis izin")
for t in ("While using the app", "Allow"): tap(t); time.sleep(2)
fixes(4); time.sleep(3); log("ilk acilis")
adb("shell", "input", "keyevent", "3"); time.sleep(4); adb("shell", "am", "start", "-n", P + "/.MainActivity"); fixes(3); time.sleep(4); log("yeniden acilis")
adb("shell", "input", "keyevent", "3"); time.sleep(2); adb("shell", "cmd", "location", "set-location-enabled", "false"); adb("shell", "am", "start", "-n", P + "/.MainActivity"); time.sleep(6); log("konum kapali acilis"); adb("shell", "cmd", "location", "set-location-enabled", "true"); fixes(6); log("konum acildi")
top(); tap("Hattı listeden"); time.sleep(8); typ("Numara ya da", "487"); tap("487, "); wait_line(); choose(); adb("shell", "am", "force-stop", P); adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(3); top()
swipe(.75, .3); swipe(.75, .3)
print("DURAKLAR", [n[0] for n in nodes() if "durak" in n[0]])
top(); tap("Işıklı kavşakları"); fixes(3); time.sleep(9); show("kavsak listesi"); pick(1); show("kavsak secim"); tap("Işıklı"); time.sleep(1); show("kavsak sonra"); tap("BITTI"); time.sleep(1)
ask("cubuk%sadliyesi"); tap("Çubuk Adliyesi"); time.sleep(4); show("google sorusu"); tap("Hayır"); show("program kipi"); tap("Yürüyerek"); fixes(3); time.sleep(16); pick(0); time.sleep(8); show("ozet"); adb("logcat", "-c"); tap("EVDE DENE"); time.sleep(75); log("cubuk yuruyus"); tap("Yolculuğu durdur"); tap("EVET"); time.sleep(6)
A = (39.92050, 32.85400); fixes(4)
for _ in range(3):
    go("google.navigation:q=39.7767,30.5206&mode=d", "", "hazirlik")
    for t in ("Dismiss", "Got it"): tap(t) if any(n[0] == t for n in nodes()) else None
def dene(ad, u, f=""):
    adb("shell", "am start " + f + " -a android.intent.action.VIEW -d '" + u + "' -p " + G); time.sleep(13); t = []
    for k in range(4):
        t = [n[0].replace("\n", " ")[:60] for n in nodes() if n[0].strip()]
        for z in ("Dismiss", "Got it", "GOT IT"): tap(z) if z in t else None
        if any(" km" in x or x == "Start" for x in t): break
        time.sleep(3)
    print("SONUC", ad, "=>", t[:8])
N = "google.navigation:q=%s&mode=d"; D = "https://www.google.com/maps/dir/?api=1&destination=%s&travelmode=driving"; E_, K_, I_, T_ = "39.7767,30.5206", "37.8715,32.4846", "41.0054,28.9768", "36.8987,30.8005"

def harita(ad, q, sec, kip):
    adb("shell", "input", "keyevent", "3"); time.sleep(3); adb("shell", "am", "start", "-n", P + "/.MainActivity"); time.sleep(3); top(); ask(q); tap(sec); time.sleep(5); show("soru " + ad); tap("Evet"); time.sleep(1); tap(kip); time.sleep(15); print("SONUC", ad, "=>", [n[0].replace("\n", " ")[:70] for n in nodes() if n[0].strip()][:11]); (tap("Start"), time.sleep(9), print("SONUC basladi", [n[0].replace("\n", " ")[:50] for n in nodes() if n[0].strip()][:5])) if any(n[0] == "Start" for n in nodes()) else None
harita("eskisehir 233", "eskisehir%sgari", "Eskişehir", "Arabayla"); harita("ayasofya 445", "istanbul%sayasofya", "Ayasofya", "Arabayla"); harita("anitkabir yuru", "anitkabir", "Anıtkabir", "Yürüyerek"); harita("eskisehir 233 yine", "eskisehir%sgari", "Eskişehir", "Arabayla"); harita("ayasofya 445 yine", "istanbul%sayasofya", "Ayasofya", "Arabayla"); harita("etlik toplu", "etlik%ssehir%shastanesi", "Ankara Etlik", "Toplu")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
