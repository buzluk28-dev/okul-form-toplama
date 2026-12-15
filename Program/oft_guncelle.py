# -*- coding: utf-8 -*-
"""Program içinden güncelleme.

Yeni sürümler GitHub'da yayımlanır (https://github.com/buzluk28-dev/okul-form-toplama/releases).
Program son sürümü sorar; daha yeniyse indirir, SHA-256 ile denetler ve kendini kapatıp güncelleyen küçük
bir betik çalıştırır, sonra yeniden açılır.
- Tek exe olarak kullanılan programda: exe yenisiyle değiştirilir. Veriler programın klasöründe kalır.
- Kurulu programda (kurulum dosyasıyla kurulmuş): kurulum dosyası sessizce çalıştırılır. Veriler
  Belgeler\\Rehberlik İş Takip klasöründe kalır.

Ayrıca exe değiştirmeden gelen küçük veri güncellemeleri vardır (veri/guncel_veri.json):
RİBA Google Form şablon bağlantıları ve madde metinleri gibi. Bunlar Veriler klasörüne kaydedilir.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

import oft_cekirdek as C

DEPO = "buzluk28-dev/okul-form-toplama"
SURUMLER_SAYFASI = "https://github.com/%s/releases" % DEPO
SON_SURUM_API = "https://api.github.com/repos/%s/releases/latest" % DEPO
VERI_URL = "https://raw.githubusercontent.com/%s/main/veri/guncel_veri.json" % DEPO
EXE_ADI = "RehberlikIsTakip.exe"
KURULUM_ADI = "RehberlikIsTakip_Kurulum.exe"


def surum_sayisi(metin):
    parcalar = [int(x) for x in re.findall(r"\d+", str(metin or ""))[:3]]
    return tuple(parcalar + [0] * (3 - len(parcalar)))


def _al(url, zaman_asimi=30):
    """URL'deki içeriği getirir (programın indirme yöntemleriyle: Python, olmazsa Windows)."""
    fd, gecici = tempfile.mkstemp(suffix=".indir")
    os.close(fd)
    try:
        C.indir(url, gecici, zaman_asimi, en_az=1)
        with open(gecici, "rb") as f:
            return f.read()
    finally:
        try:
            os.remove(gecici)
        except OSError:
            pass


def son_surum():
    """GitHub'daki son sürüm. Dönüş: {'surum', 'notlar', 'exe_url', 'sha_url', 'boyut', 'sayfa'}"""
    veri = json.loads(_al(SON_SURUM_API).decode("utf-8"))
    bilgi = {"surum": veri.get("tag_name", "").lstrip("vV"), "notlar": (veri.get("body") or "").strip(),
             "sayfa": veri.get("html_url") or SURUMLER_SAYFASI, "exe_url": None, "sha_url": None, "boyut": 0,
             "kurulum_url": None, "kurulum_sha_url": None, "kurulum_boyut": 0}
    for a in veri.get("assets", []):
        ad = a.get("name", "").lower()
        if ad == EXE_ADI.lower():
            bilgi["exe_url"] = a.get("browser_download_url")
            bilgi["boyut"] = a.get("size", 0)
        elif ad == (EXE_ADI + ".sha256").lower():
            bilgi["sha_url"] = a.get("browser_download_url")
        elif ad == KURULUM_ADI.lower():
            bilgi["kurulum_url"] = a.get("browser_download_url")
            bilgi["kurulum_boyut"] = a.get("size", 0)
        elif ad == (KURULUM_ADI + ".sha256").lower():
            bilgi["kurulum_sha_url"] = a.get("browser_download_url")
    return bilgi


def yeni_mi(bilgi):
    return surum_sayisi(bilgi.get("surum")) > surum_sayisi(C.SURUM)


def exe_mi():
    return bool(getattr(sys, "frozen", False))


def exe_yolu():
    return os.path.abspath(sys.executable)


def kurulum_dosyasi_yolu():
    return os.path.join(tempfile.gettempdir(), KURULUM_ADI)


def indir_ve_denetle(bilgi, hedef=None, kurulum=None):
    """Yeni sürümü indirir ve SHA-256'sını denetler. Kurulu programda (ya da kurulum=True ise) kurulum dosyası
    geçici klasöre, tek exe'de yeni exe programın yanına '.yeni' uzantısıyla indirilir. Dönüş: dosya yolu."""
    if kurulum is None:
        kurulum = C.kurulu_mu()
    if kurulum:
        url, sha_url, boyut = bilgi.get("kurulum_url"), bilgi.get("kurulum_sha_url"), bilgi.get("kurulum_boyut")
        hedef = hedef or kurulum_dosyasi_yolu()
    else:
        url, sha_url, boyut = bilgi.get("exe_url"), bilgi.get("sha_url"), bilgi.get("boyut")
        hedef = hedef or exe_yolu() + ".yeni"
    if not url:
        raise ValueError("Bu sürümde %s bulunamadı." % ("kurulum dosyası" if kurulum else "program dosyası"))
    C.indir(url, hedef, 900)
    with open(hedef, "rb") as f:
        icerik = f.read()
    if not icerik.startswith(b"MZ"):
        os.remove(hedef)
        raise ValueError("İndirilen dosya bir Windows programı değil.")
    if boyut and len(icerik) != boyut:
        os.remove(hedef)
        raise ValueError("İndirme yarım kaldı (boyut tutmuyor).")
    if sha_url:
        beklenen = _al(sha_url).decode("ascii", "ignore").split()[0].strip().lower()
        gercek = hashlib.sha256(icerik).hexdigest()
        if beklenen != gercek:
            os.remove(hedef)
            raise ValueError("İndirilen dosyanın doğrulaması tutmadı; güncelleme yapılmadı.")
    return hedef


def _bekleme_satirlari(pid, ust):
    return [
        "set SAYAC=0",
        ":bekle",
        "set /a SAYAC+=1",
        "if %SAYAC% GEQ 120 goto vazgec",
        'tasklist /FI "PID eq %d" 2>nul | find "%d" >nul' % (pid, pid),
        "if not errorlevel 1 goto uyu",
        'tasklist /FI "PID eq %d" 2>nul | find "%d" >nul' % (ust, ust),
        "if not errorlevel 1 goto uyu",
        "goto devam",
        ":uyu",
        "ping -n 2 127.0.0.1 >nul",
        "goto bekle",
        ":devam",
    ]


def _betigi_calistir(ad, satirlar, cwd):
    betik = os.path.join(tempfile.gettempdir(), "%s_%d.bat" % (ad, os.getpid()))
    with open(betik, "w", encoding="utf-8") as f:
        f.write("\r\n".join(satirlar) + "\r\n")
    akis = 0x08000000 if sys.platform.startswith("win") else 0  # CREATE_NO_WINDOW
    subprocess.Popen(["cmd", "/c", betik], creationflags=akis, close_fds=True, cwd=cwd, env=temiz_ortam())


_ORTAM_SATIRLARI = [
    "@echo off",
    "chcp 65001 >nul",
    # Tek dosyalık exe'nin (PyInstaller) kendi ortam değişkenleri yeni exe'ye geçmesin; geçerse yeni exe
    # eski sürecin silinmiş geçici klasöründen python DLL'ini arar ('Failed to load Python DLL' hatası).
    "set PYINSTALLER_RESET_ENVIRONMENT=1",
    "set _MEIPASS2=",
    "set _PYI_APPLICATION_HOME_DIR=",
    "set _PYI_ARCHIVE_FILE=",
    "set _PYI_PARENT_PROCESS_LEVEL=",
    "set _PYI_SPLASH_IPC=",
]


def _ust_surec():
    try:
        return os.getppid()  # tek dosyalık exe'de dosyayı tutan başlatıcı süreç
    except Exception:
        return os.getpid()


GUNCELLEME_LOGU = os.path.join(tempfile.gettempdir(), "RehberlikIsTakip_guncelleme.log")


def kurulumu_calistir_ve_yeniden_baslat(kurulum_dosyasi):
    """Kurulu programın güncellemesi: kurulum dosyası hemen, sessiz olarak başlatılır; program kapanınca dosyaları
    yeniler ve programı kendisi yeniden açar (/GUNCELLEME). Arada betik kullanılmaz. Kurulumun ayrıntılı kaydı
    geçici klasördeki RehberlikIsTakip_guncelleme.log dosyasına yazılır."""
    akis = 0
    if sys.platform.startswith("win"):
        akis = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([kurulum_dosyasi, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS",
                      "/GUNCELLEME", "/LOG=" + GUNCELLEME_LOGU],
                     creationflags=akis, close_fds=True, cwd=tempfile.gettempdir(), env=temiz_ortam())


def kuruluma_gec(kurulum_dosyasi):
    """Tek exe'den kurulu sürüme geçiş: program kapanınca kurulum dosyası (pencereli) çalışır. Kurulu program ilk
    açılışta bu klasördeki bilgileri Belgeler\\Rehberlik İş Takip klasörüne taşımayı önerir."""
    satirlar = list(_ORTAM_SATIRLARI) + _bekleme_satirlari(os.getpid(), _ust_surec()) + [
        'start "" "%s"' % kurulum_dosyasi,
        ":vazgec",
        '(goto) 2>nul & del "%~f0"',
    ]
    _betigi_calistir("rehberlikistakip_gecis", satirlar, tempfile.gettempdir())


def degistir_ve_yeniden_baslat(yeni_dosya):
    """Program kapanınca eski exe'yi yenisiyle değiştirip programı yeniden açan betiği başlatır (kurulu programda
    kurulum dosyasını çalıştırır). Bu çağrıdan sonra program hemen kapanmalıdır."""
    if C.kurulu_mu():
        return kurulumu_calistir_ve_yeniden_baslat(yeni_dosya)
    eski = exe_yolu()
    yedek = eski + ".eski"
    pid = os.getpid()
    try:
        ust = os.getppid()  # tek dosyalık exe'de dosyayı tutan başlatıcı süreç
    except Exception:
        ust = pid
    betik = os.path.join(tempfile.gettempdir(), "okulformtoplama_guncelle_%d.bat" % pid)
    satirlar = [
        "@echo off",
        "chcp 65001 >nul",
        # Tek dosyalık exe'nin (PyInstaller) kendi ortam değişkenleri yeni exe'ye geçmesin; geçerse yeni exe
        # eski sürecin silinmiş geçici klasöründen python DLL'ini arar ('Failed to load Python DLL' hatası).
        "set PYINSTALLER_RESET_ENVIRONMENT=1",
        "set _MEIPASS2=",
        "set _PYI_APPLICATION_HOME_DIR=",
        "set _PYI_ARCHIVE_FILE=",
        "set _PYI_PARENT_PROCESS_LEVEL=",
        "set _PYI_SPLASH_IPC=",
        "set SAYAC=0",
        ":bekle",
        "set /a SAYAC+=1",
        "if %SAYAC% GEQ 120 goto vazgec",
        'tasklist /FI "PID eq %d" 2>nul | find "%d" >nul' % (pid, pid),
        "if not errorlevel 1 goto uyu",
        'tasklist /FI "PID eq %d" 2>nul | find "%d" >nul' % (ust, ust),
        "if not errorlevel 1 goto uyu",
        "goto degistir",
        ":uyu",
        "ping -n 2 127.0.0.1 >nul",
        "goto bekle",
        ":degistir",
        "set DENEME=0",
        ":tasi",
        "set /a DENEME+=1",
        'if exist "%s" del /f /q "%s"' % (yedek, yedek),
        'move /y "%s" "%s" >nul 2>nul' % (eski, yedek),
        'if not exist "%s" goto koy' % eski,
        "if %DENEME% GEQ 20 goto vazgec",
        "ping -n 2 127.0.0.1 >nul",
        "goto tasi",
        ":koy",
        'move /y "%s" "%s" >nul' % (yeni_dosya, eski),
        'if not exist "%s" move /y "%s" "%s" >nul' % (eski, yedek, eski),
        'start "" "%s"' % eski,
        "goto son",
        ":vazgec",
        'if exist "%s" del /f /q "%s"' % (yeni_dosya, yeni_dosya),
        'start "" "%s"' % eski,
        ":son",
        '(goto) 2>nul & del "%~f0"',
    ]
    with open(betik, "w", encoding="utf-8") as f:
        f.write("\r\n".join(satirlar) + "\r\n")
    akis = 0x08000000 if sys.platform.startswith("win") else 0  # CREATE_NO_WINDOW
    subprocess.Popen(["cmd", "/c", betik], creationflags=akis, close_fds=True,
                     cwd=os.path.dirname(eski), env=temiz_ortam())


def temiz_ortam():
    """Yeni başlatılacak exe için ortam: PyInstaller'ın bu sürece ait değişkenleri çıkarılır."""
    ortam = {k: v for k, v in os.environ.items() if not k.upper().startswith(("_MEI", "_PYI"))}
    ortam["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return ortam


def eski_kopyayi_temizle():
    """Önceki güncellemeden kalan '.eski' ve yarım '.yeni' dosyalarını siler."""
    if not exe_mi():
        return
    for uz in (".eski", ".yeni"):
        try:
            if os.path.exists(exe_yolu() + uz):
                os.remove(exe_yolu() + uz)
        except OSError:
            pass


# ---------------------------------------------------------------- veri güncellemesi
def veri_dosyasi(yollar):
    return os.path.join(yollar.veri, "guncel_veri.json")


def veri_guncelle(yollar):
    """Küçük veri güncellemesini indirir. Dönüş: değişen anahtarlar listesi (değişiklik yoksa boş)."""
    yeni = json.loads(_al(VERI_URL).decode("utf-8"))
    if surum_sayisi(yeni.get("en_dusuk_program_surumu", "0")) > surum_sayisi(C.SURUM):
        return []  # bu veri daha yeni bir program sürümü istiyor; program güncellenince gelecek
    yol = veri_dosyasi(yollar)
    eski = {}
    if os.path.exists(yol):
        try:
            with open(yol, encoding="utf-8") as f:
                eski = json.load(f)
        except (OSError, ValueError):
            eski = {}
    degisen = [k for k in yeni if eski.get(k) != yeni.get(k)]
    if degisen:
        with open(yol + ".tmp", "w", encoding="utf-8") as f:
            json.dump(yeni, f, ensure_ascii=False, indent=1)
        os.replace(yol + ".tmp", yol)
    return degisen


def veri_uygula(yollar):
    """Kayıtlı veri güncellemesini programa uygular (RİBA Google Form bağlantıları, madde metinleri)."""
    yol = veri_dosyasi(yollar)
    if not os.path.exists(yol):
        return
    try:
        with open(yol, encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        return
    import oft_riba_maddeler as M
    if isinstance(veri.get("google_form_sablonlari"), dict) and veri["google_form_sablonlari"]:
        M.GOOGLE_FORM_SABLONLARI.clear()
        M.GOOGLE_FORM_SABLONLARI.update(veri["google_form_sablonlari"])
    ram = veri.get("ram")
    if isinstance(ram, dict):
        import oft_cekirdek as C
        if C.eposta_gecerli_mi(ram.get("eposta")):
            C.RAM_EPOSTA = ram["eposta"].strip()
        if str(ram.get("ad") or "").strip():
            C.RAM_ADI = ram["ad"].strip()
    if isinstance(veri.get("riba_maddeler"), dict) and veri["riba_maddeler"]:
        M.RIBA_MADDELER.clear()
        M.RIBA_MADDELER.update(veri["riba_maddeler"])
