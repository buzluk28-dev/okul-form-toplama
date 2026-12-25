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
send("İşaretli nokta https://maps.app.goo.gl/TvPZdQo9HRmnfb4d8"); show("paylasim 1"); tap("KAYDET"); log("kayit 1")
send("https://maps.google.com/?q=%C3%87ubuk+Halil+%C5%9E%C4%B1vg%C4%B1n+Devlet+Hastanesi,+%C3%87ubuk/Ankara"); show("paylasim 2"); tap("KAYDET"); log("kayit 2")
send("https://example.com/x"); show("yabanci"); log("yabanci")
import zipfile
F = lambda n, la, ln, a: {"type": "Feature", "geometry": {"type": "Point", "coordinates": [ln, la]}, "properties": {"name": n, "address": a}}
with zipfile.ZipFile("/tmp/takeout.zip", "w") as z:
    z.writestr("Takeout/Haritalar/Etiketli yerler.json", json.dumps({"type": "FeatureCollection", "features": [F("Ev", 40.2391, 33.0331, "Çubuk")] + [F("Yer %d" % k, 40.23 + k / 1000, 33.03, "") for k in range(1, 9)]}))
    z.writestr("Takeout/Kaydedilenler/Favoriler.csv", "Başlık,Not,URL\nKocatepe Camii,,https://www.google.com/maps/place/Kocatepe\nZzqx Olmayan Yer,,https://www.google.com/maps/place/Zzqx\n")
adb("push", "/tmp/takeout.zip", "/sdcard/Download/takeout.zip"); adb("shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file:///sdcard/Download/takeout.zip"); time.sleep(3)
top(); tap("Google Haritalar'dan yer"); show("menu"); tap("Bütün"); show("nasil"); tap("KAPAT"); tap("Google Haritalar'dan yer"); tap("Tek yer"); show("tek"); tap("KAPAT")
tap("Google Haritalar'dan yer"); tap("İndirdiğim"); time.sleep(4); show("secici")
if not any("takeout" in n[0] for n in nodes()):
    adb("shell", "input", "tap", "70", "200"); time.sleep(2); tap("Downloads"); time.sleep(2); show("indirilenler")
anytap("takeout"); time.sleep(4); show("dosya"); tap("Aktarılacakları"); show("secim"); adb("shell", "input", "keyevent", "4"); time.sleep(1)
tap("Google Haritalar'dan yer"); tap("İndirdiğim"); time.sleep(4); anytap("takeout"); time.sleep(4); tap("Hepsini"); time.sleep(20); show("aktarma bitti"); log("aktarma"); tap("TAMAM")
top(); tap("Kayıtlı yerlerim"); show("yerlerim"); tap("Kocatepe"); tap("Buraya git"); show("yaklasik"); adb("shell", "input", "keyevent", "4"); time.sleep(1)
top(); tap("Nereye gideceksiniz"); show("nereye"); adb("shell", "input", "keyevent", "111"); time.sleep(1); adb("shell", "input", "keyevent", "4"); time.sleep(1)
top(); tap("Google Haritalar'dan yer"); tap("İndirdiğim"); time.sleep(4); anytap("takeout"); time.sleep(4); show("ikinci kez"); log("son")
back() if any("yer" in n[0] and "yeni" in n[0] for n in nodes()) else None
ask("etlik%ssehir%shastanesi"); tap("Diğer sonuçları"); show("diger"); back()
ask("cubuk%sadliyesi"); back(); ask("kizilay"); back()
A = (40.2372, 33.0290); top(); tap("Kayıtlı yerlerim"); tap("Ev"); tap("Buraya git"); fixes(1); tap("Yürüyerek"); fixes(3); time.sleep(14); show("eve yuruyus"); pick(0); show("ayr"); tap("EVDE DENE"); time.sleep(70); log("eve deneme")
print("== cokme kaydi"); print(adb("logcat", "-d", "-b", "crash")[:6000])
