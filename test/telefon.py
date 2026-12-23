# Sanal telefonda ekranı metinlerinden okuyarak dener.
import subprocess, re, time, sys, html
def adb(*a): return subprocess.run(["adb", *a], capture_output=True, text=True).stdout
P = "tr.buzluk.seslidurak"
def nodes():
    for _ in range(5):
        adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); x = adb("shell", "cat", "/sdcard/u.xml")
        r = [(html.unescape(m[1]), tuple(map(int, m.group(2, 3, 4, 5)))) for m in re.finditer(r'<node[^>]*? text="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)]
        if r: return r
        time.sleep(2)
    return []
def show(t): print("==", t); [print("  ", n[0]) for n in nodes() if n[0]]; sys.stdout.flush()
def tap(t, scroll=True):
    for _ in range(6):
        for n, (a, b, c, d) in nodes():
            if n.startswith(t) and d > b: adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); time.sleep(2); return True
        if not scroll: break
        adb("shell", "input", "swipe", "160", "480", "160", "250", "400"); time.sleep(1)
    print("BULUNAMADI:", t); return False
print(adb("install", "-r", sys.argv[1]))
for p in ("ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "POST_NOTIFICATIONS"): adb("shell", "pm", "grant", P, "android.permission." + p)
adb("logcat", "-c"); adb("shell", "am", "start", "-W", "-n", P + "/.MainActivity"); time.sleep(5); show("acilis")
tap("Hattı yükle"); t0 = time.time()
while time.time() - t0 < 420:
    s = " | ".join(n[0] for n in nodes())
    if "hattı hazır" in s or "indirilemedi" in s: break
    time.sleep(5)
print("indirme saniye:", round(time.time() - t0)); show("indirme sonrasi")
if "hattı hazır" in s:
    tap("Bineceğim"); show("binis listesi"); tap("6. ")
    tap("İneceğim"); show("inis listesi"); tap("10. ")
    show("secim sonrasi"); tap("Deneme yolculuğu"); time.sleep(4)
    print(adb("shell", "dumpsys", "activity", "services", P)[:1500])
    time.sleep(50); print(adb("shell", "dumpsys", "vibrator_manager")[-1500:])
print("== cokme kaydi"); print(adb("logcat", "-d", "-s", "AndroidRuntime:E", "TextToSpeech:*", "SesliDurak:*")[-5000:])
print("SUREC:", adb("shell", "pidof", P))
