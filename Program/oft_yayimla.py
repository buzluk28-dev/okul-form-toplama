# -*- coding: utf-8 -*-
"""Geliştirici aracı: Program klasöründeki değişiklikleri GitHub'a gönderip yeni sürüm yayımlar.

Yalnızca program Python ile (py) çalıştırıldığında kullanılır. Bilgisayarda Git for Windows kurulu olmalıdır;
ilk gönderimde Git, GitHub hesabıyla oturum açmak için tarayıcı penceresi açar (bir kez).

Çalışma biçimi: deponun bir kopyası %LOCALAPPDATA%\\RehberlikIsTakip\\depo klasöründe tutulur. Yükle denince
kopya GitHub'dan güncellenir, Program klasöründeki dosyalar oraya aktarılır, değişen dosyalar gösterilir.
Onaylanınca sürüm numarası ve sürüm notları yazılır, GitHub'a gönderilir. GitHub exe'yi oluşturup yayımlar.
"""
import os
import re
import shutil
import subprocess
import sys

DEPO_URL = "https://github.com/buzluk28-dev/okul-form-toplama.git"
ACTIONS_SAYFASI = "https://github.com/buzluk28-dev/okul-form-toplama/actions"
SURUMLER_SAYFASI = "https://github.com/buzluk28-dev/okul-form-toplama/releases"
# Program klasöründen depoya aktarılacak dosyalar
AKTARILAN_UZANTILAR = (".py", ".bat", "yonetici.json")
HARIC = ("test_", "ekran", "katalog_cikar")


class YayimlaHatasi(Exception):
    pass


def program_klasoru():
    return os.path.dirname(os.path.abspath(__file__))


def kullanilabilir_mi():
    """Exe değilse ve Program klasörü kaynak kodsa True."""
    return not getattr(sys, "frozen", False) and os.path.exists(os.path.join(program_klasoru(), "rehberlik_is_takip.py"))


def git_yolu():
    yol = shutil.which("git")
    if yol:
        return yol
    for aday in (r"C:\Program Files\Git\cmd\git.exe", r"C:\Program Files (x86)\Git\cmd\git.exe",
                 os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe")):
        if os.path.exists(aday):
            return aday
    return None


def depo_klasoru():
    taban = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(taban, "RehberlikIsTakip", "depo")


def _git(*arg, cwd=None, zaman_asimi=600):
    git = git_yolu()
    if not git:
        raise YayimlaHatasi("Bu bilgisayarda Git kurulu değil.")
    s = subprocess.run([git] + list(arg), cwd=cwd or depo_klasoru(), capture_output=True,
                       timeout=zaman_asimi, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="always"))
    cikti = (s.stdout or b"").decode("utf-8", "replace") + (s.stderr or b"").decode("utf-8", "replace")
    if s.returncode != 0:
        raise YayimlaHatasi("Git komutu başarısız (git %s):\n%s" % (" ".join(arg), cikti.strip()[-1500:]))
    return cikti


def surum_oku(yol):
    with open(yol, encoding="utf-8") as f:
        m = re.search(r'^SURUM = "([^"]+)"', f.read(), re.M)
    return m.group(1) if m else "0.0.0"


def surum_yaz(yol, surum):
    with open(yol, encoding="utf-8") as f:
        metin = f.read()
    metin = re.sub(r'^SURUM = "[^"]+"', 'SURUM = "%s"' % surum, metin, count=1, flags=re.M)
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin)


def sayi(s):
    p = [int(x) for x in re.findall(r"\d+", str(s))[:3]]
    return tuple(p + [0] * (3 - len(p)))


def sonraki_surum(s):
    a, b, c = sayi(s)
    return "%d.%d.%d" % (a, b, c + 1)


def yenilikler_oku(yol, surum):
    """oft_kilavuz.py içinde bu sürüm için yazılmış notlar varsa döndürür."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("_kilavuz_oku", yol)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for s, _, maddeler in getattr(mod, "YENILIKLER", []):
            if s == surum:
                return list(maddeler)
    except Exception:
        pass
    return []


def yenilikler_yaz(yol, surum, tarih, maddeler):
    """oft_kilavuz.py içindeki YENILIKLER listesinin başına bu sürümü ekler (varsa yerini değiştirir)."""
    with open(yol, encoding="utf-8") as f:
        metin = f.read()
    metin = re.sub(r'    \("%s", "[^"]*", \[.*?\]\),\n' % re.escape(surum), "", metin, flags=re.S)
    satirlar = ["    (%r, %r, [" % (surum, tarih)] + ["        %s," % _tr_repr(m) for m in maddeler] + ["    ]),"]
    metin = metin.replace("YENILIKLER = [\n", "YENILIKLER = [\n" + "\n".join(satirlar) + "\n", 1)
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin)


def _tr_repr(m):
    return '"%s"' % m.replace("\\", "\\\\").replace('"', '\\"')


def hazirla():
    """Depo kopyasını GitHub'dan günceller, Program klasöründeki dosyaları aktarır.
    Dönüş: {'degisen': [dosyalar], 'github_surum', 'yerel_surum', 'onerilen', 'notlar'}"""
    depo = depo_klasoru()
    if not os.path.isdir(os.path.join(depo, ".git")):
        os.makedirs(os.path.dirname(depo), exist_ok=True)
        if os.path.isdir(depo):
            shutil.rmtree(depo, ignore_errors=True)
        _git("clone", DEPO_URL, depo, cwd=os.path.dirname(depo))
    _git("fetch", "origin", "main")
    _git("reset", "--hard", "origin/main")
    _git("config", "user.name", "Mustafa Buzluk")
    _git("config", "user.email", "buzluk28@gmail.com")
    kaynak = program_klasoru()
    hedef = os.path.join(depo, "Program")
    github_surum = surum_oku(os.path.join(hedef, "oft_cekirdek.py"))
    for ad in os.listdir(kaynak):
        yol = os.path.join(kaynak, ad)
        if os.path.isfile(yol) and ad.lower().endswith(AKTARILAN_UZANTILAR) and not ad.startswith(HARIC):
            shutil.copy2(yol, os.path.join(hedef, ad))
    ornek = os.path.join(kaynak, "Ornekler")
    if os.path.isdir(ornek):
        os.makedirs(os.path.join(hedef, "Ornekler"), exist_ok=True)
        for ad in os.listdir(ornek):
            if ad.lower().endswith(".xlsx"):
                shutil.copy2(os.path.join(ornek, ad), os.path.join(hedef, "Ornekler", ad))
    durum = _git("status", "--porcelain", "--", "Program")
    degisen = [s[3:].strip().strip('"') for s in durum.splitlines() if s.strip()]
    yerel_surum = surum_oku(os.path.join(kaynak, "oft_cekirdek.py"))
    onerilen = yerel_surum if sayi(yerel_surum) > sayi(github_surum) else sonraki_surum(github_surum)
    notlar = yenilikler_oku(os.path.join(kaynak, "oft_kilavuz.py"), onerilen)
    return {"degisen": degisen, "github_surum": github_surum, "yerel_surum": yerel_surum,
            "onerilen": onerilen, "notlar": notlar}


def yayimla(surum, maddeler, tarih):
    """Sürüm numarasını ve notlarını yazar (hem Program klasörüne hem depoya), GitHub'a gönderir."""
    depo = depo_klasoru()
    for klasor in (program_klasoru(), os.path.join(depo, "Program")):
        surum_yaz(os.path.join(klasor, "oft_cekirdek.py"), surum)
        if maddeler:
            yenilikler_yaz(os.path.join(klasor, "oft_kilavuz.py"), surum, tarih, maddeler)
    _git("add", "-A", "Program")
    _git("commit", "-m", "Sürüm %s\n\n%s" % (surum, "\n".join("- " + m for m in maddeler)))
    _git("push", "origin", "HEAD:main", zaman_asimi=900)
    return ACTIONS_SAYFASI


def yerel_exe_yolu():
    """Bu bilgisayardaki exe: Program klasörünün bir üstündeki RehberlikIsTakip.exe."""
    return os.path.join(os.path.dirname(program_klasoru()), "RehberlikIsTakip.exe")


def exe_hazir_olunca_degistir(surum, bekleme=1200, aralik=30, durum=None):
    """GitHub'da 'surum' yayımlanınca exe'yi indirip bu bilgisayardaki exe'nin yerine koyar.
    Dönüş: exe yolu. Exe açıksa yeni dosya '.yeni' adıyla bırakılır ve hata verilir."""
    import time
    import oft_guncelle as GN
    son = time.time() + bekleme
    bilgi = None
    while time.time() < son:
        try:
            b = GN.son_surum()
            if sayi(b.get("surum")) >= sayi(surum) and b.get("exe_url"):
                bilgi = b
                break
        except Exception:
            pass
        if durum:
            durum("GitHub exe'yi hazırlıyor, bekleniyor...")
        time.sleep(aralik)
    if not bilgi:
        raise YayimlaHatasi("GitHub %d dakika içinde yeni exe'yi yayımlamadı. Actions sayfasından durumu "
                            "kontrol edin; exe daha sonra programın kendi güncellemesiyle de gelir." % (bekleme // 60))
    hedef = yerel_exe_yolu()
    yeni = GN.indir_ve_denetle(bilgi, hedef + ".yeni", kurulum=False)
    try:
        if os.path.exists(hedef):
            os.replace(hedef, hedef + ".eski")
        os.replace(yeni, hedef)
    except OSError:
        raise YayimlaHatasi("Yeni exe indirildi ama eskisi açık olduğu için yerine konamadı. Exe'yi kapatıp "
                            "'%s' dosyasının adını RehberlikIsTakip.exe yapın ya da exe'yi açıp "
                            "Yardım > Güncellemeleri denetle'yi seçin." % os.path.basename(yeni))
    try:
        os.remove(hedef + ".eski")
    except OSError:
        pass
    return hedef
