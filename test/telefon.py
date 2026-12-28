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

adb("shell","settings","put","global","hide_error_dialogs","1"); time.sleep(30)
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
ST = lambda: adb("shell", "am", "start", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", "-n", P + "/.MainActivity")
adb("logcat", "-c"); A = (40.2391, 33.0345)

import time
def go2(ad, at, q, steps=True):
    global A
    A = at; adb("shell", "am", "force-stop", P); fixes(3); ST(); fixes(5); adb("logcat", "-c"); print("######", ad); ask(q)
    pick(0); time.sleep(4); show("secim " + ad)
    anytap("Hayır") and anytap("Toplu")
    for _ in range(24): fixes(3)
    show("sonuc " + ad); log("ses " + ad)
BATI=(40.2386,32.9700); DOGU=(40.2300,33.0950); CUBUK=(40.2391,33.0345)

def dead(ad): print("COKME", ad, "\n".join(adb("logcat","-d","-b","crash,system,main").splitlines()[-4000:]) and "\n".join(l[:300] for l in adb("logcat","-d","-b","crash,system,main").splitlines() if any(w in l for w in ("E AndroidRuntime","ANR in","OutOfMemory")))[:5000]); sys.stdout.flush()
def yolla(ad):
    pick(0)
    for k in range(6): fixes(5); show("ayrinti %d %s" % (k, ad)) if k > 1 and k % 2 else None
    dead(ad); anytap("YÖNLENDİRMEYİ") or anytap("Yönlendirmeyi") or anytap("YÖNLENDIRMEYI"); fixes(25); show("yolculuk " + ad); log("yolculuk " + ad); dead(ad)


def tabs(n):
    for x,(a,b,c,d) in nodes():
        if x==n and b < H*.3: adb("shell","input","tap",str((a+c)//2),str((b+d)//2)); time.sleep(1.5); return
    print("SEKME YOK", n)
def line(h):
    for x,(a,b,c,d) in nodes():
        if x and x.replace("-","").isdigit(): break
    else:
        top(); i=[k for k,z in enumerate(nodes()) if z[0].startswith("Hat numaras")][0]; q=nodes()[i][1]; a,b,c,d=q[0],q[3],q[2],q[3]+100
    adb("shell","input","tap",str((a+c)//2),str((b+d)//2)); time.sleep(1); adb("shell","input","keyevent","123")
    for _ in range(6): adb("shell","input","keyevent","67")
    adb("shell","input","text",h); time.sleep(1); adb("shell","input","keyevent","111"); time.sleep(1); tap("Yazdığım"); wait_line(); show("hat "+h)
def stop(btn, q, want):
    tap(btn); time.sleep(1); anytap("Hattın bütün")
    for x,(a,b,c,d) in nodes():
        if x=="Durak ara": adb("shell","input","tap",str((a+c)//2),str((b+d)//2))
    time.sleep(1); adb("shell","input","text",q); time.sleep(2); adb("shell","input","keyevent","111") ; time.sleep(1); anytap(want) or show("durak bulunamadi")
adb("shell","am","force-stop",P); A=CUBUK; fixes(2); ST(); fixes(5); adb("logcat","-c")


def ayakta(ad):
    pid=adb("shell","pidof",P).strip(); print("AYAKTA", ad, pid or "YOK")
    if not any("EGO Sesli" in x or x in ("Neredeyim","Kaydet","KAPAT") for x,_ in nodes()):
        print("\n".join(l[:260] for l in adb("logcat","-d","-b","crash,system,main,events").splitlines() if any(w in l for w in ("E AndroidRuntime","ANR in","seslidurak","has died","am_proc_died","am_kill","am_crash","lowmemorykiller")))[-7000:]); sys.stdout.flush(); ST(); fixes(5)
def wheretest(ad, at):
    global A
    A=at; tabs("Git"); fixes(6); adb("logcat","-c"); tap("Neredeyim"); fixes(16); show("neredeyim "+ad); log("neredeyim "+ad); ayakta("neredeyim "+ad)
TT=("Git","Otobüs","Yürüyüş","Ayarlar")
wheretest("cubuk",(40.2391,33.0345)); anytap("KAPAT")
A=(40.2391,33.0345); fixes(6)
tabs("Otobüs"); line("487"); stop("Bineceğim","sabanozu","7."); show("binis"); stop("İneceğim","fruko","68."); show("inis"); adb("shell","input","swipe","500","1800","500","600","300"); time.sleep(2); show("otobus alt")
top(); tap("Hattın hareket"); fixes(8); show("saatler"); back(); time.sleep(1)
tabs("Ayarlar"); adb("shell","input","swipe","500","1800","500","300","200"); time.sleep(1); adb("shell","input","swipe","500","1800","500","300","200"); time.sleep(2); anytap("Deneme yolc"); fixes(12); show("yolculuk ekrani"); back(); time.sleep(2); tabs("Git"); show("git yolculukta"); tap("Durumu"); time.sleep(4); log("durum"); tap("Durdur"); time.sleep(8); show("durduktan sonra")

tabs("Git"); ask("kizilay"); pick(0); time.sleep(5); anytap("Hayır"); anytap("Toplu"); fixes(45); pick(0); fixes(25); show("ayrinti"); anytap("YÖNLENDIRMEYI") or anytap("YÖNLENDİRMEYİ"); fixes(15); show("yolculuk2"); log("yolculuk2"); back(); time.sleep(2); show("git yolculukta 2"); adb("logcat","-c"); tap("Neredeyim"); fixes(16); show("yolculukta neredeyim"); log("yolculukta neredeyim"); anytap("KAPAT"); tap("Durdur"); time.sleep(6); dead("son")
