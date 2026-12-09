# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - rehber öğretmene yaklaşan işleri hatırlatma.

- Öğretmen ayarlardan ne zaman hatırlatılacağını seçer (kaç gün önce, saat, tarihi geçenler, hangi işler).
- Program Windows açılınca bildirim alanında (sistem tepsisi) başlar; pencere kapatılınca orada çalışmaya devam eder.
- Vadesi gelen hatırlatmalar Windows bildirimi olarak gösterilir. "Hatırlatma" türündeki bildirim kullanıcı
  kapatana kadar ekranda kalır.
- Her hatırlatma veritabanına kaydedilir; öğretmen "Gördüm" demedikçe bekleyen sayılır, programın her açılışında
  ve belli aralıklarla yeniden gösterilir. Bilgisayar o saatte kapalıysa açılınca gösterilir.
- İsteğe bağlı: öğretmenin kendi telefonuna WhatsApp mesajı (yalnızca kullanıcı bilgisayarı birkaç dakikadır
  kullanmıyorsa; gönderim sırasında program fareyi ve klavyeyi kullandığı için).
Bu modül arayüzden bağımsızdır.
"""
import base64
import datetime
import os
import subprocess
import sys
from xml.sax.saxutils import escape

import oft_cekirdek as C

AUMID = "CubukRAM.RehberlikIsTakip"
PROTOKOL = "rehberlikistakip"
BASLANGIC_ADI = "RehberlikIsTakip"
TEKRAR_SAAT = 3  # görülmeyen hatırlatma kaç saatte bir yeniden gösterilir
BOSTA_DAKIKA = 2  # WhatsApp için kullanıcının bilgisayarı kullanmadığı süre
GECIKME_SINIRI = 60  # bu kadar günden eski gecikmiş işler artık hatırlatılmaz

GUN_SECENEKLERI = [(14, "2 hafta önce"), (7, "1 hafta önce"), (3, "3 gün önce"), (2, "2 gün önce"),
                   (1, "1 gün önce"), (0, "İşin günü")]
KAYNAK_SECENEKLERI = [("RAM", "RAM takvimi"), ("Kullanıcı", "Kendi eklediğim işler"),
                      ("is", "İş Takibi'ndeki işler (şubelerden beklenenler)"),
                      ("Plan-oneri", "Yıllık plandan: şubelerden istenebilecek çalışmalar"),
                      ("Plan-hepsi", "Yıllık plandan: bütün çalışmalar")]
VARSAYILAN = {"hat_ozel": "1", "hat_toplanti": "1", "hat_randevu": "1",
              "hat_acik": "1", "hat_gunler": "3,0", "hat_saat": "08:30", "hat_gecikmis": "1",
              "hat_kaynaklar": "RAM,Kullanıcı,is,Plan-oneri", "hat_whatsapp": "0", "hat_whatsapp_tel": "",
              "oto_baslat": "1", "tepside_calis": "1"}

SEMA = """
CREATE TABLE IF NOT EXISTS hatirlatmalar (
    anahtar TEXT PRIMARY KEY, kod TEXT, ad TEXT, tarih TEXT, neden TEXT, olusma TEXT,
    son_gosterim TEXT, gosterim_sayisi INTEGER DEFAULT 0, goruldu TEXT, whatsapp TEXT);
"""


# ---------------------------------------------------------------- ayarlar
def ayar(veri, anahtar):
    return veri.ayar(anahtar, VARSAYILAN.get(anahtar, ""))


def ayarlar(veri):
    gunler = sorted({int(x) for x in ayar(veri, "hat_gunler").split(",") if x.strip().isdigit()}, reverse=True)
    try:
        s, d = [int(x) for x in ayar(veri, "hat_saat").split(":")[:2]]
        saat = datetime.time(s, d)
    except (ValueError, TypeError):
        saat = datetime.time(8, 30)
    return {"acik": ayar(veri, "hat_acik") == "1", "gunler": gunler, "saat": saat,
            "gecikmis": ayar(veri, "hat_gecikmis") == "1",
            "kaynaklar": set(filter(None, ayar(veri, "hat_kaynaklar").split(","))),
            "ozel": ayar(veri, "hat_ozel") == "1", "toplanti": ayar(veri, "hat_toplanti") == "1",
            "randevu": ayar(veri, "hat_randevu") == "1",
            "whatsapp": ayar(veri, "hat_whatsapp") == "1", "whatsapp_tel": ayar(veri, "hat_whatsapp_tel"),
            "oto_baslat": ayar(veri, "oto_baslat") == "1", "tepside_calis": ayar(veri, "tepside_calis") == "1"}


def hazirla(veri):
    with veri.kilit:
        veri.db.executescript(SEMA)
        veri.db.commit()


# ---------------------------------------------------------------- vadesi gelenler
def _kaynak_uygun(r, kaynaklar, ozel=True, toplanti=True, randevu=True):
    if r["kaynak"] == "Özel eğitim":
        return ozel
    if r["kaynak"] == "Toplantı":
        return toplanti
    if r["kaynak"] == "Randevu":
        return randevu
    if r["tur"] == "is":
        return "is" in kaynaklar
    if r["kaynak"] == "Plan":
        return "Plan-hepsi" in kaynaklar or ("Plan-oneri" in kaynaklar and bool(r.get("oneri")))
    return r["kaynak"] in kaynaklar


def neden_metni(kalan):
    if kalan < 0:
        return "Tarihi %d gün önce geçti" % -kalan
    if kalan == 0:
        return "Bugün son gün"
    if kalan == 1:
        return "Yarın son gün"
    if kalan % 7 == 0:
        return "%d hafta kaldı" % (kalan // 7)
    return "%d gün kaldı" % kalan


def vadesi_gelenler(veri, simdi=None, ay=None):
    """Şu an gösterilmesi gereken hatırlatmalar: [{anahtar, kod, ad, tarih, kalan, neden, satir}]
    Her iş için yalnızca en güncel hatırlatma döner (ör. 3 gün önceki görülmediyse ve bugün işin günüyse yalnızca
    'Bugün son gün')."""
    simdi = simdi or datetime.datetime.now()
    ay = ay or ayarlar(veri)
    if not ay["acik"]:
        return []
    bugun = simdi.date()
    saati_geldi = simdi.time() >= ay["saat"]
    sonuc = []
    import oft_ozel as O
    oz = O.ayarlar(veri)
    for r in C.yaklasan_isler(veri):
        if r["tamam"] or not _kaynak_uygun(r, ay["kaynaklar"], ay["ozel"], ay.get("toplanti", True),
                                                   ay.get("randevu", True)):
            continue
        ozel = r["kaynak"] == O.KAYNAK
        gunler = ay["gunler"]
        if ozel:
            # İlk hatırlatma takvimdeki başlangıç günü; sonra 2 gün, 1 gün önce ve son gün
            try:
                ilk = (datetime.date.fromisoformat(r["tarih"]) - datetime.date.fromisoformat(r["baslangic"])).days
            except (TypeError, ValueError):
                ilk = oz["hazirlik"]
            gunler = sorted({max(ilk, 0), 2, 1, 0}, reverse=True)
        elif r["kaynak"] == "Randevu":
            gunler = [1, 0]  # bir gün önce ve randevu günü
        elif r["kaynak"] == "Toplantı":
            gunler = sorted(set(gunler) | {7, 1, 0}, reverse=True)  # bir hafta önce, bir gün önce, toplantı günü
        try:
            tarih = datetime.date.fromisoformat(r["tarih"])
        except (TypeError, ValueError):
            continue
        kalan = (tarih - bugun).days
        kod = "%s:%s" % (r["tur"], r["id"])
        if kalan >= 0:
            gecmis = [d for d in gunler if d >= kalan]
            if not gecmis:
                continue
            d = min(gecmis)
            if d == kalan and not saati_geldi:
                # bugünkü hatırlatmanın saati gelmedi; daha önceki gün varsa o geçerli
                daha_once = [x for x in gecmis if x > kalan]
                if not daha_once:
                    continue
                d = min(daha_once)
            anahtar = "%s|%s|%d" % (kod, r["tarih"], d)
        else:
            if -kalan > (O.gecikme_siniri(r.get("anahtar"), oz) if ozel else GECIKME_SINIRI):
                continue  # özel eğitim: randevu / rapor bitişi geçince hatırlatma biter
            gunluk = (ay["gecikmis"] or ozel) and r["kaynak"] != "Plan"
            if gunluk:
                gun = bugun if saati_geldi else bugun - datetime.timedelta(days=1)
                if gun <= tarih:
                    continue
                anahtar = "%s|%s|gec|%s" % (kod, r["tarih"], gun.isoformat())
            else:
                anahtar = "%s|%s|gec" % (kod, r["tarih"])
        sonuc.append({"anahtar": anahtar, "kod": kod, "ad": r["ad"], "tarih": r["tarih"], "kalan": kalan,
                      "neden": neden_metni(kalan), "satir": r})
    return sorted(sonuc, key=lambda h: (h["kalan"], h["ad"]))


def bekleyenler(veri, simdi=None):
    """Vadesi gelmiş ve 'Gördüm' denmemiş hatırlatmalar (veritabanına da kaydedilir).
    Dönüş: (bekleyen listesi, ilk kez gösterilecekler, yeniden gösterilecekler)."""
    simdi = simdi or datetime.datetime.now()
    hazirla(veri)
    gelenler = vadesi_gelenler(veri, simdi)
    kayitli = {r["anahtar"]: r for r in veri.sorgu("SELECT * FROM hatirlatmalar")}
    bekleyen, yeni, tekrar = [], [], []
    for h in gelenler:
        k = kayitli.get(h["anahtar"])
        if not k:
            veri.calistir("INSERT INTO hatirlatmalar (anahtar, kod, ad, tarih, neden, olusma) VALUES (?,?,?,?,?,?)",
                          (h["anahtar"], h["kod"], h["ad"], h["tarih"], h["neden"], simdi.isoformat(timespec="seconds")))
            k = {"goruldu": None, "son_gosterim": None, "whatsapp": None}
        if k.get("goruldu"):
            continue
        h["whatsapp"] = k.get("whatsapp")
        bekleyen.append(h)
        if not k.get("son_gosterim"):
            yeni.append(h)
        else:
            try:
                son = datetime.datetime.fromisoformat(k["son_gosterim"])
            except ValueError:
                son = None
            if not son or simdi - son >= datetime.timedelta(hours=TEKRAR_SAAT):
                tekrar.append(h)
    return bekleyen, yeni, tekrar


def gosterildi_isaretle(veri, hatirlatmalar, simdi=None):
    z = (simdi or datetime.datetime.now()).isoformat(timespec="seconds")
    for h in hatirlatmalar:
        veri.calistir("UPDATE hatirlatmalar SET son_gosterim=?, gosterim_sayisi=gosterim_sayisi+1 WHERE anahtar=?",
                      (z, h["anahtar"]))


def goruldu_isaretle(veri, anahtarlar):
    z = C.simdi_iso()
    for a in anahtarlar:
        veri.calistir("UPDATE hatirlatmalar SET goruldu=? WHERE anahtar=?", (z, a))


def whatsapp_isaretle(veri, anahtarlar, durum):
    for a in anahtarlar:
        veri.calistir("UPDATE hatirlatmalar SET whatsapp=? WHERE anahtar=?", (durum, a))


def ozet_metni(hatirlatmalar, en_cok=5):
    """Bildirim ve WhatsApp için kısa metin."""
    satirlar = ["%s: %s (%s)" % (h["neden"], h["ad"], C.okunur_tarih(h["tarih"], saatli=False))
                for h in hatirlatmalar[:en_cok]]
    if len(hatirlatmalar) > en_cok:
        satirlar.append("ve %d iş daha" % (len(hatirlatmalar) - en_cok))
    return satirlar


@C.otomatik
def temizle(veri, gun=120):
    """Çok eski hatırlatma kayıtlarını siler."""
    sinir = (datetime.date.today() - datetime.timedelta(days=gun)).isoformat()
    veri.calistir("DELETE FROM hatirlatmalar WHERE tarih < ?", (sinir,))


# ---------------------------------------------------------------- Windows
def windows_mu():
    return sys.platform.startswith("win")


def program_komutu(*arg):
    """Programı yeniden çalıştıracak komut (exe ya da pythonw + betik)."""
    if getattr(sys, "frozen", False):
        parcalar = [sys.executable]
    else:
        py = sys.executable
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        parcalar = [pyw if os.path.exists(pyw) else py, os.path.abspath(sys.argv[0])]
    return " ".join('"%s"' % p if (" " in p or not p) else p for p in list(parcalar) + list(arg))


def _reg():
    import winreg
    return winreg


def acilista_baslat(acik):
    """Windows açılınca programın bildirim alanında başlamasını açar ya da kapatır (yalnızca exe)."""
    if not windows_mu():
        return False
    winreg = _reg()
    yol = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, yol, 0, winreg.KEY_SET_VALUE) as k:
            if acik:
                if not getattr(sys, "frozen", False):
                    return False  # geliştirme sırasında (py) açılışa eklenmez
                winreg.SetValueEx(k, BASLANGIC_ADI, 0, winreg.REG_SZ, program_komutu("--arkaplan"))
            else:
                try:
                    winreg.DeleteValue(k, BASLANGIC_ADI)
                except FileNotFoundError:
                    pass
        return True
    except OSError as e:
        C.log_yaz("Açılışta başlatma ayarlanamadı: %s" % e, "UYARI")
        return False


def bildirim_kaydi():
    """Windows bildirimleri için uygulama kimliğini ve bildirimdeki düğmelerin programı açması için adres
    protokolünü kullanıcı kayıt defterine yazar (yönetici izni gerekmez)."""
    if not windows_mu():
        return False
    winreg = _reg()
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\AppUserModelId\%s" % AUMID) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, C.PROGRAM_ADI)
            if getattr(sys, "frozen", False):
                winreg.SetValueEx(k, "IconUri", 0, winreg.REG_SZ, sys.executable)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\%s" % PROTOKOL) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:%s" % C.PROGRAM_ADI)
            winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\%s\shell\open\command" % PROTOKOL) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, program_komutu("--protokol", "%1"))
        return True
    except OSError as e:
        C.log_yaz("Bildirim kaydı yapılamadı: %s" % e, "UYARI")
        return False


def bildirim_xml(baslik, satirlar, hatirlatma=True, eylemler=None, acilis="ac"):
    """eylemler: [(düğme metni, komut)]; verilmezse hatırlatma düğmeleri (Gördüm, Hatırlatmaları aç)."""
    metin = "".join("<text>%s</text>" % escape(s) for s in [baslik] + list(satirlar)[:2])
    if len(satirlar) > 2:
        metin = "<text>%s</text><text>%s</text>" % (escape(baslik), escape("\n".join(satirlar)))
    senaryo = ' scenario="reminder"' if hatirlatma else ""
    eylemler = eylemler or [("Gördüm", "gordum"), ("Hatırlatmaları aç", "ac")]
    dugmeler = "".join('<action content="%s" activationType="protocol" arguments="%s:%s"/>'
                       % (escape(ad), PROTOKOL, komut) for ad, komut in eylemler)
    return ('<toast%s launch="%s:%s" activationType="protocol">'
            '<visual><binding template="ToastGeneric">%s</binding></visual>'
            '<actions>%s</actions><audio src="ms-winsoundevent:Notification.Reminder"/></toast>'
            % (senaryo, PROTOKOL, acilis, metin, dugmeler))


def windows_bildirimi(baslik, satirlar, hatirlatma=True, zaman_asimi=30, eylemler=None, acilis="ac"):
    """Windows bildirimi gösterir. Dönüş: (başarılı, açıklama). Bildirimler kapatılmışsa açıklamada yazar."""
    if not windows_mu():
        return False, "Windows dışında bildirim gösterilemez."
    xml = bildirim_xml(baslik, satirlar, hatirlatma, eylemler, acilis)
    betik = (
        "$ErrorActionPreference='Stop';"
        "[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]>$null;"
        "[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom.XmlDocument,ContentType=WindowsRuntime]>$null;"
        "$x=New-Object Windows.Data.Xml.Dom.XmlDocument;$x.LoadXml(%s);"
        "$n=[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('%s');"
        "Write-Output ('AYAR:'+$n.Setting);"
        "$n.Show((New-Object Windows.UI.Notifications.ToastNotification $x));Write-Output 'TAMAM'"
        % ("'" + xml.replace("'", "''") + "'", AUMID))
    kod = base64.b64encode(betik.encode("utf-16-le")).decode("ascii")
    try:
        s = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-EncodedCommand", kod], capture_output=True, timeout=zaman_asimi,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        return False, "Bildirim gösterilemedi: %s" % e
    cikti = (s.stdout or b"").decode("utf-8", "replace") + (s.stderr or b"").decode("utf-8", "replace")
    ayar_satiri = next((x for x in cikti.splitlines() if x.startswith("AYAR:")), "")
    if ayar_satiri and "Enabled" not in ayar_satiri:
        return False, ("Windows bu programın bildirimlerini kapatmış (%s). Ayarlar > Sistem > Bildirimler "
                       "bölümünden 'Rehberlik İş Takip' bildirimlerini açın." % ayar_satiri[5:].strip())
    if "TAMAM" not in cikti:
        C.log_yaz("Bildirim gösterilemedi: %s" % cikti.strip()[:500], "UYARI")
        return False, "Bildirim gösterilemedi."
    return True, ""


def bosta_dakika():
    """Kullanıcının klavye ve fareyi son kullanmasından beri geçen dakika (Windows dışında büyük bir sayı)."""
    if not windows_mu():
        return 999
    import ctypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
        return 0
    gecen = (ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF
    return gecen / 60000.0


def whatsapp_metni(veri, hatirlatmalar):
    okul = veri.ayar("okul_adi")
    return ("Rehberlik İş Takip hatırlatması%s:\n%s" % ((" - " + okul) if okul else "",
                                                       "\n".join("- " + s for s in ozet_metni(hatirlatmalar, 10))))
