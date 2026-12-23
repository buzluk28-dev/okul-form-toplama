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
choose(); show("secim sonrasi")
if "tam" in sys.argv:
    top(); tap("Otobüsüm nerede"); time.sleep(6); show("otobusum nerede"); adb("shell", "input", "keyevent", "4")
    top(); tap("Duraktan geçen"); time.sleep(6); show("butun hatlar"); adb("shell", "input", "keyevent", "4")
    top(); tap("Otobüs yaklaşınca"); time.sleep(12); log("bekleme"); top(); tap("Durdur"); time.sleep(2)
    geo(40.2398, 33.0310); time.sleep(2); top(); tap("Biniş durağına yön")
    for k in range(24): geo(40.2398 + (S[0][0] - 40.2398) * k / 24, 33.0310 + (S[0][1] - 33.0310) * k / 24); time.sleep(1)
    for _ in range(5): geo(*S[0]); time.sleep(1)
    log("duraga yurume"); time.sleep(9)
    top(); tap("Yolculuğu başlat"); [ (geo(*S[0]), time.sleep(1)) for _ in range(14)]
    adb("shell", "input", "keyevent", "223"); print("ekran:", re.findall(r"mWakefulness=\w+", adb("shell", "dumpsys", "power"))[:1])
    drive(18); log("gercek GPS yolculugu, ekran kapali")
    print(adb("shell", "dumpsys", "notification", "--noredact").count("durağında otobüsten indim"), "indim bildirimi")
    time.sleep(26); adb("shell", "input", "keyevent", "224"); adb("shell", "wm", "dismiss-keyguard"); time.sleep(2)
    show("ekran acildi")
tap("Aktarma ekle"); show("aktarma"); adb("shell", "input", "text", "487-3"); adb("shell", "input", "keyevent", "111"); time.sleep(1); top(); tap("Hattı yükle"); t0 = time.time()
while time.time() - t0 < 300:
    if any("hattı hazır" in n[0] or "indirilemedi" in n[0] for n in nodes()): break
    time.sleep(3)
top(); tap("Bineceğim"); tap("30. "); tap("İneceğim"); tap("32. "); show("aktarma secildi")
tap("Bu yolculuğu kaydet"); adb("shell", "input", "text", "Ise-git"); adb("shell", "input", "keyevent", "111"); tap("KAYDET"); show("kayit"); tap("KISAYOL KOY"); time.sleep(2); show("kisayol"); 
for n, (a, b, c, d) in nodes():
    if "Add" in n and d - b > 40 and n != "Add to home screen": adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2))
time.sleep(2); adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(2); top()
tap("Deneme yolculuğu"); time.sleep(15); adb("shell", "input", "keyevent", "85"); time.sleep(3); log("kulaklik dugmesi"); time.sleep(65); log("aktarmali deneme")
top(); tap("Durdur"); time.sleep(6)
ids = re.findall(r"id=(y\d+)", adb("shell", "dumpsys", "shortcut")); print("kisayol sayisi:", len(set(ids)))
if ids: adb("shell", "am", "force-stop", P); time.sleep(1); adb("logcat", "-b", "main", "-c"); print(adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity", "-a", "baslat", "--es", "id", ids[0])); time.sleep(6); log("kisayolla baslatma")
top(); tap("Durdur"); time.sleep(6); geo(40.2359, 33.0330); time.sleep(2); top(); adb("shell","input","keyevent","111"); tap("Bulunduğum durağın")
for _ in range(8): geo(40.2359, 33.0330); time.sleep(1)
show("duzeltme listesi"); tap("8. "); show("duzeltme onayi"); tap("EVET"); top(); show("duzeltme sonucu")
top(); tap("Nasıl kullanılır"); show("yardim")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[-5000:])
