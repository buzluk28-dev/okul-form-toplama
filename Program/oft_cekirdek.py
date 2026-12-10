# -*- coding: utf-8 -*-
"""
Rehberlik İş Takip - çekirdek işlemler (arayüzden bağımsız).
Veri deposu, yedekleme, form kütüphanesi, risk haritası, WhatsApp gönderimi ve gönderim raporu.
"""
import os
import re
import sys
import json
import time
import shutil
import sqlite3
import zipfile
import tempfile
import datetime
import threading
import contextlib
import functools
import platform
import uuid
import subprocess
import urllib.request
import urllib.error
import urllib.parse

# ================================================================
# KLASÖRLER
# ================================================================
SURUM = "1.8.0"
PROGRAM_ADI = "Rehberlik İş Takip"
ESKI_PROGRAM_ADI = "Okul Form Toplama"  # 1.4.0 öncesi ad


def uygulama_dizini():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def belgeler_klasoru():
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                return winreg.QueryValueEx(k, "Personal")[0]
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def _ayni_yol(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _yazilabilir_mi(klasor):
    try:
        os.makedirs(klasor, exist_ok=True)
        deneme = os.path.join(klasor, ".oft_yazma_denemesi")
        with open(deneme, "w") as f:
            f.write("x")
        os.remove(deneme)
        return True
    except Exception:
        return False


KLASOR_ADI = "Rehberlik İş Takip"
KURULUM_ISARETI = "kurulum.ini"  # kurulum programı exe'nin yanına koyar
VERI_KLASORLERI = ("Veriler", "Yedekler", "Çıktılar", "Gönderim Raporları")


def kurulu_mu():
    """Program kurulum dosyasıyla bilgisayara kurulmuş mu (tek exe olarak değil)?"""
    return bool(getattr(sys, "frozen", False)) and os.path.exists(os.path.join(uygulama_dizini(), KURULUM_ISARETI))


def kurulu_veri_koku():
    return os.path.join(belgeler_klasoru(), KLASOR_ADI)


def varsayilan_kok():
    """Programın kendi klasörü: Veriler, Çıktılar, Gönderim Raporları ve Yedekler doğrudan exe'nin bulunduğu klasörde
    oluşur; ayrıca yeni bir klasör açılmaz. py dosyası 'Program' klasöründen çalıştırılırsa bir üst klasör
    (exe'nin konduğu klasör) kullanılır. Klasöre yazılamıyorsa (ör. Program Files) Belgeler\\Rehberlik İş Takip."""
    if kurulu_mu():
        return kurulu_veri_koku()  # kurulu sürümde bilgiler Belgeler\\Rehberlik İş Takip klasöründe
    kok = uygulama_dizini()
    if not getattr(sys, "frozen", False) and os.path.basename(kok).lower() == "program":
        kok = os.path.dirname(kok)
    if not _yazilabilir_mi(kok):
        kok = os.path.join(belgeler_klasoru(), KLASOR_ADI)
    return kok


def _konum_kaydi():
    taban = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(taban, "RehberlikIsTakip", "son_konum.txt")


def son_konum_oku():
    # 1.4.0 öncesinde kayıt "OkulFormToplama" klasöründeydi
    eski = os.path.join(os.path.dirname(os.path.dirname(_konum_kaydi())), "OkulFormToplama", "son_konum.txt")
    for yol in (_konum_kaydi(), eski):
        try:
            with open(yol, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            pass
    return ""


def son_konum_yaz(kok):
    try:
        os.makedirs(os.path.dirname(_konum_kaydi()), exist_ok=True)
        with open(_konum_kaydi(), "w", encoding="utf-8") as f:
            f.write(kok)
    except OSError:
        pass


def onceki_konum_bilgisi(yollar):
    """Exe taşındıysa: bu klasörde bilgi yok ama daha önce başka klasörde kullanılmışsa o klasörü döndürür."""
    son = son_konum_oku()
    if (son and not _ayni_yol(son, yollar.kok) and not os.path.exists(yollar.db)
            and any(os.path.exists(os.path.join(son, "Veriler", ad)) for ad in (DB_ADI, ESKI_DB_ADI))):
        return son
    return ""


def klasoru_tasi(eski_kok, yollar):
    """Önceki klasördeki bütün dosyaları yeni klasöre kopyalar (eski klasör silinmez, adı değiştirilir).
    Kurulu sürüme geçerken yalnızca bilgi klasörleri (Veriler, Yedekler, Çıktılar, Gönderim Raporları) kopyalanır;
    eski klasördeki exe ve başka dosyalara dokunulmaz, yalnızca eski Veriler klasörünün adı değiştirilir."""
    os.makedirs(yollar.kok, exist_ok=True)
    if kurulu_mu():
        for ad in VERI_KLASORLERI:
            k = os.path.join(eski_kok, ad)
            if os.path.isdir(k):
                shutil.copytree(k, os.path.join(yollar.kok, ad), dirs_exist_ok=True)
        try:
            os.rename(os.path.join(eski_kok, "Veriler"),
                      os.path.join(eski_kok, "Veriler (kurulu sürüme taşındı)"))
        except OSError:
            pass
        return
    for ad in os.listdir(eski_kok):
        k = os.path.join(eski_kok, ad)
        h = os.path.join(yollar.kok, ad)
        if os.path.isdir(k):
            shutil.copytree(k, h, dirs_exist_ok=True)
        else:
            shutil.copy2(k, h)
    try:
        os.rename(eski_kok, eski_kok + " (eski konum - taşındı)")
    except OSError:
        pass


DB_ADI = "rehberlik_is_takip.db"
ESKI_DB_ADI = "okul_form_toplama.db"  # 1.4.0 öncesi


def eski_veritabanini_tasi(veri_klasoru):
    """1.4.0 öncesindeki veritabanı dosyasının adını yenisiyle değiştirir (yeni dosya yoksa)."""
    eski = os.path.join(veri_klasoru, ESKI_DB_ADI)
    yeni = os.path.join(veri_klasoru, DB_ADI)
    if os.path.exists(eski) and not os.path.exists(yeni):
        os.replace(eski, yeni)
        for ek in ("-journal", "-wal", "-shm"):
            if os.path.exists(eski + ek):
                try:
                    os.replace(eski + ek, yeni + ek)
                except OSError:
                    pass


class Yollar:
    """Programın klasöründeki dosyalar. Yedek, Veriler klasörünün tamamını alır."""

    def __init__(self, kok=None):
        self.kok = kok or varsayilan_kok()
        self.veri = os.path.join(self.kok, "Veriler")
        self.db = os.path.join(self.veri, DB_ADI)
        self.formlar = os.path.join(self.veri, "Formlar")
        self.silinenler = os.path.join(self.veri, "Silinen Formlar")
        self.gelen = os.path.join(self.veri, "Gelen Dosyalar")
        self.log = os.path.join(self.veri, "log.txt")
        self.ciktilar = os.path.join(self.kok, "Çıktılar")
        self.raporlar = os.path.join(self.kok, "Gönderim Raporları")
        self.rapor = os.path.join(self.raporlar, "Gönderim Raporu.xlsx")
        self.yedekler = os.path.join(self.kok, "Yedekler")

    def hazirla(self):
        for k in (self.veri, self.formlar, self.silinenler, self.gelen, self.ciktilar, self.raporlar, self.yedekler):
            os.makedirs(k, exist_ok=True)
        eski_veritabanini_tasi(self.veri)


def eski_konumdan_tasi(yollar):
    """1.0'ın ilk denemelerinde veriler Belgeler\\Okul Form Toplama'da tutuluyordu. Oradaki veriler programın
    klasörüne bir kez taşınır. Dönüş: kullanıcıya gösterilecek mesaj ya da ''."""
    eski = os.path.join(belgeler_klasoru(), "Okul Form Toplama")
    eski_db = os.path.join(eski, "Veriler", "okul_form_toplama.db")
    if _ayni_yol(eski, yollar.kok) or not os.path.exists(eski_db) or os.path.exists(yollar.db):
        return ""
    yollar.hazirla()
    eski_veri = os.path.join(eski, "Veriler")
    for ad in os.listdir(eski_veri):
        kaynak = os.path.join(eski_veri, ad)
        if ad == "Çıktılar":
            hedef_klasor = yollar.ciktilar
        elif ad.startswith("Gönderim Raporu"):
            shutil.copy2(kaynak, os.path.join(yollar.raporlar, ad))
            continue
        else:
            hedef_klasor = os.path.join(yollar.veri, ad)
        if os.path.isdir(kaynak):
            shutil.copytree(kaynak, hedef_klasor, dirs_exist_ok=True)
        else:
            shutil.copy2(kaynak, hedef_klasor)
    eski_veritabanini_tasi(yollar.veri)
    if os.path.isdir(os.path.join(eski, "Yedekler")):
        shutil.copytree(os.path.join(eski, "Yedekler"), yollar.yedekler, dirs_exist_ok=True)
    try:
        os.rename(eski, eski + " (eski konum - taşındı)")
    except OSError:
        pass
    return ("Bilgileriniz Belgeler klasöründen programın klasörüne taşındı:\n%s\n\nBundan sonra çıktılar, "
            "gönderim raporları, veriler ve yedekler bu klasörde durur." % yollar.kok)


def log_yaz(mesaj, seviye="BİLGİ"):
    try:
        os.makedirs(YOLLAR.veri, exist_ok=True)
        with open(YOLLAR.log, "a", encoding="utf-8") as f:
            f.write("[%s] [%s] %s\n" % (datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S"), seviye, mesaj))
    except Exception:
        pass


# ================================================================
# METİN YARDIMCILARI
# ================================================================
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]


def okunur_tarih(z=None, saatli=True):
    """'4 Aralık 2026 saat 15 10' biçimi (ekran okuyucu doğal okur)."""
    if z is None:
        z = datetime.datetime.now()
    elif isinstance(z, str):
        try:
            z = datetime.datetime.fromisoformat(z)
        except ValueError:
            return z
    s = "%d %s %d" % (z.day, AYLAR[z.month - 1], z.year)
    if saatli and isinstance(z, datetime.datetime):
        s += " saat %d %02d" % (z.hour, z.minute)
    return s


def simdi_iso():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def katla(metin):
    """Karşılaştırma için: küçük harf, Türkçe harfler sadeleşir, sadece harf/rakam."""
    s = str(metin or "").replace("İ", "i").replace("I", "ı").lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a"), ("î", "i")):
        s = s.replace(a, b)
    return "".join(ch for ch in s if ch.isalnum())


def dosya_adi_temizle(ad):
    ad = re.sub(r'[\\/:*?"<>|]+', " ", str(ad)).strip()
    return re.sub(r"\s+", " ", ad)[:120] or "dosya"


def numara_temizle(ham):
    """Numarayı 90XXXXXXXXXX biçimine getirir, geçersizse None (RAM WhatsApp programındaki kural)."""
    if ham is None:
        return None
    s = str(ham).strip()
    if not s or s.lower() in ("nan", "none"):
        return None
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    temiz = "".join(ch for ch in s if ch.isdigit())
    if temiz.startswith("00"):
        temiz = temiz[2:]
    if len(temiz) == 10 and not temiz.startswith("0"):
        return "90" + temiz
    if len(temiz) == 11 and temiz.startswith("0"):
        return "90" + temiz[1:]
    if len(temiz) == 12 and temiz.startswith("90"):
        return temiz
    return None


def numara_goster(tel):
    """905057481331 -> 0505 748 13 31"""
    t = numara_temizle(tel)
    if not t:
        return str(tel or "")
    y = "0" + t[2:]
    return "%s %s %s %s" % (y[:4], y[4:7], y[7:9], y[9:])


def dosyayi_ac(yol, islem=None):
    """Dosyayı Windows'ta kendi programıyla açar (islem='print' yazdırır)."""
    if sys.platform.startswith("win"):
        if islem:
            os.startfile(yol, islem)
        else:
            os.startfile(yol)
    else:  # test ortamı
        subprocess.Popen(["xdg-open", yol], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ================================================================
# VERİ DEPOSU
# ================================================================
SEMA = """
CREATE TABLE IF NOT EXISTS ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT);
CREATE TABLE IF NOT EXISTS ogretmenler (
    id INTEGER PRIMARY KEY, ad_soyad TEXT NOT NULL, telefon TEXT DEFAULT '', gorev TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS subeler (
    id INTEGER PRIMARY KEY, ad TEXT NOT NULL, mevcut INTEGER, ogretmen_id INTEGER, sira INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS formlar (
    id INTEGER PRIMARY KEY, ad TEXT NOT NULL, kod TEXT DEFAULT '', dosya TEXT DEFAULT '', tur TEXT DEFAULT '',
    kaynak TEXT DEFAULT 'Kullanıcı', kaynak_url TEXT DEFAULT '', kullanim TEXT DEFAULT '',
    veri_turu TEXT DEFAULT '', eklenme TEXT, guncellenme TEXT, silindi INTEGER DEFAULT 0, silinme TEXT);
CREATE TABLE IF NOT EXISTS toplamalar (
    id INTEGER PRIMARY KEY, form_id INTEGER, ad TEXT, baslangic TEXT, son_tarih TEXT,
    aciklama TEXT DEFAULT '', kapali INTEGER DEFAULT 0, tur TEXT DEFAULT 'Form toplama');
CREATE TABLE IF NOT EXISTS teslimler (
    toplama_id INTEGER, sube_id INTEGER, durum TEXT DEFAULT 'bekliyor', teslim_tarihi TEXT,
    yol TEXT DEFAULT '', dosya TEXT DEFAULT '', notlar TEXT DEFAULT '',
    PRIMARY KEY (toplama_id, sube_id));
CREATE TABLE IF NOT EXISTS risk_verileri (
    toplama_id INTEGER, sube_id INTEGER, degerler TEXT, kayit TEXT, PRIMARY KEY (toplama_id, sube_id));
CREATE TABLE IF NOT EXISTS gonderimler (
    id INTEGER PRIMARY KEY, tarih TEXT, ogretmen TEXT, telefon TEXT, sube TEXT, form TEXT, tur TEXT,
    mesaj TEXT, dosya TEXT, mesaj_durumu TEXT, dosya_durumu TEXT, sonuc TEXT, aciklama TEXT,
    toplama_id INTEGER, ogretmen_id INTEGER);
CREATE TABLE IF NOT EXISTS takvim (
    id INTEGER PRIMARY KEY, ad TEXT NOT NULL, tarih TEXT, aciklama TEXT DEFAULT '', kaynak TEXT DEFAULT 'Kullanıcı',
    anahtar TEXT DEFAULT '', tamam INTEGER DEFAULT 0, tamam_tarihi TEXT, toplama_id INTEGER, gizli INTEGER DEFAULT 0,
    oneri TEXT DEFAULT '', siniflar TEXT DEFAULT '', baslangic TEXT, elle INTEGER DEFAULT 0,
    ram_tarihi TEXT);
"""

# Eski veritabanlarına sonradan eklenen sütunlar: (tablo, sütun, tanım)
EK_SUTUNLAR = [("toplamalar", "tur", "TEXT DEFAULT 'Form toplama'"),
               ("takvim", "oneri", "TEXT DEFAULT ''"), ("takvim", "siniflar", "TEXT DEFAULT ''"),
               ("takvim", "baslangic", "TEXT"), ("takvim", "elle", "INTEGER DEFAULT 0"),
               ("takvim", "ram_tarihi", "TEXT")]


# Bilgisayara özgü ayarlar: taşıma dosyası yüklenince bu bilgisayardaki değerleri korunur.
YEREL_AYARLAR = {"ikinci_yedek_yeri", "son_ikinci_yedek", "son_yedek", "oto_baslat", "tepside_calis", "hat_whatsapp",
                 "hat_whatsapp_tel", "son_guncelleme_denetimi", "tepsi_bilgisi_verildi", "tasima_cikis_hatirlat"}
# Değişiklik sayılmayan ayarlar (taşıma kayıtları ve kendiliğinden yazılanlar)
_SAYILMAYAN_AYARLAR = YEREL_AYARLAR | {"degisiklik", "son_paket", "son_paket_tarih", "son_paket_cihaz", "son_paket_tur",
                                       "acilis_surumu", "gosterilen_surum", "tasima_sifre"}
_YAZMA_TABLOSU = re.compile(r"^\s*(?:INSERT(?:\s+OR\s+\w+)?\s+INTO|REPLACE\s+INTO|UPDATE|DELETE\s+FROM)\s+(\w+)", re.I)


def otomatik(f):
    """Kendiliğinden yapılan güncellemeler (takvim eşitleme vb.) 'kullanıcı değişikliği' sayılmaz."""
    @functools.wraps(f)
    def sarmal(veri, *a, **k):
        with veri.sessiz():
            return f(veri, *a, **k)
    return sarmal


def surum_karsilastir(a, b):
    """a > b ise 1, eşitse 0, küçükse -1 ('1.10.0' > '1.9.2')."""
    def t(x):
        return tuple(int(p) for p in re.findall(r"\d+", str(x))[:3])
    return (t(a) > t(b)) - (t(a) < t(b))


def cihaz_adi():
    return platform.node() or os.environ.get("COMPUTERNAME", "") or "bilgisayar"


class Veri:
    def __init__(self, yollar=None):
        self.yollar = yollar or YOLLAR
        self.kilit = threading.RLock()
        self._sessiz = 0
        self.baglan()

    @contextlib.contextmanager
    def sessiz(self):
        self._sessiz += 1
        try:
            yield
        finally:
            self._sessiz -= 1

    def _degisiklik_isaretle(self, sql, args):
        """Taşıma için: kullanıcının yaptığı ilk değişikliğin zamanını 'degisiklik' ayarına yazar."""
        if self._sessiz or self._kirli:
            return
        m = _YAZMA_TABLOSU.match(sql)
        if not m:
            return
        tablo = m.group(1).lower()
        if tablo in ("hatirlatmalar",):
            return
        if tablo == "ayarlar":
            anahtar = str(args[0]) if args else ""
            if anahtar in _SAYILMAYAN_AYARLAR or anahtar.startswith("son_"):
                return
        self._kirli = True
        self.db.execute("INSERT OR REPLACE INTO ayarlar VALUES ('degisiklik', ?)", (simdi_iso(),))

    def baglan(self):
        self.yollar.hazirla()
        self.db = sqlite3.connect(self.yollar.db, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SEMA)
        for tablo, sutun, tanim in EK_SUTUNLAR:
            mevcut = {x[1] for x in self.db.execute("PRAGMA table_info(%s)" % tablo).fetchall()}
            if sutun not in mevcut:
                self.db.execute("ALTER TABLE %s ADD COLUMN %s %s" % (tablo, sutun, tanim))
        self.db.commit()
        r = self.db.execute("SELECT deger FROM ayarlar WHERE anahtar='degisiklik'").fetchone()
        self._kirli = bool(r and r[0])

    def kapat(self):
        try:
            self.db.close()
        except Exception:
            pass

    def calistir(self, sql, args=()):
        with self.kilit:
            cur = self.db.execute(sql, args)
            self._degisiklik_isaretle(sql, args)
            self.db.commit()
            return cur

    def sorgu(self, sql, args=()):
        with self.kilit:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def tek(self, sql, args=()):
        r = self.sorgu(sql, args)
        return r[0] if r else None

    # --- ayarlar
    def ayar(self, anahtar, varsayilan=""):
        r = self.tek("SELECT deger FROM ayarlar WHERE anahtar=?", (anahtar,))
        return r["deger"] if r and r["deger"] is not None else varsayilan

    def ayar_yaz(self, anahtar, deger):
        self.calistir("INSERT OR REPLACE INTO ayarlar VALUES (?,?)", (anahtar, str(deger)))

    # --- öğretmenler
    def ogretmenler(self):
        return sorted(self.sorgu("SELECT * FROM ogretmenler"), key=lambda o: tr_sira(o["ad_soyad"]))

    def ogretmen(self, oid):
        return self.tek("SELECT * FROM ogretmenler WHERE id=?", (oid,))

    def ogretmen_kaydet(self, ad, telefon, gorev="", oid=None):
        if oid:
            self.calistir("UPDATE ogretmenler SET ad_soyad=?, telefon=?, gorev=? WHERE id=?", (ad, telefon, gorev, oid))
            return oid
        return self.calistir("INSERT INTO ogretmenler (ad_soyad, telefon, gorev) VALUES (?,?,?)",
                             (ad, telefon, gorev)).lastrowid

    def ogretmen_sil(self, oid):
        self.calistir("UPDATE subeler SET ogretmen_id=NULL WHERE ogretmen_id=?", (oid,))
        self.calistir("DELETE FROM ogretmenler WHERE id=?", (oid,))

    # --- şubeler
    def subeler(self):
        return self.sorgu("""SELECT s.*, o.ad_soyad AS ogretmen, o.telefon AS telefon FROM subeler s
                             LEFT JOIN ogretmenler o ON o.id = s.ogretmen_id""")

    def subeler_sirali(self):
        return sorted(self.subeler(), key=lambda s: sube_sira_anahtari(s["ad"]))

    def sube(self, sid):
        return self.tek("""SELECT s.*, o.ad_soyad AS ogretmen, o.telefon AS telefon FROM subeler s
                           LEFT JOIN ogretmenler o ON o.id = s.ogretmen_id WHERE s.id=?""", (sid,))

    def sube_kaydet(self, ad, mevcut, ogretmen_id, sid=None):
        if sid:
            self.calistir("UPDATE subeler SET ad=?, mevcut=?, ogretmen_id=? WHERE id=?", (ad, mevcut, ogretmen_id, sid))
            return sid
        return self.calistir("INSERT INTO subeler (ad, mevcut, ogretmen_id) VALUES (?,?,?)",
                             (ad, mevcut, ogretmen_id)).lastrowid

    def sube_sil(self, sid):
        self.calistir("DELETE FROM subeler WHERE id=?", (sid,))
        self.calistir("DELETE FROM teslimler WHERE sube_id=?", (sid,))
        self.calistir("DELETE FROM risk_verileri WHERE sube_id=?", (sid,))

    # --- formlar
    def formlar(self, silinmis=False):
        return sorted(self.sorgu("SELECT * FROM formlar WHERE silindi=?", (1 if silinmis else 0,)),
                      key=lambda f: tr_sira(f["ad"]))

    def form(self, fid):
        return self.tek("SELECT * FROM formlar WHERE id=?", (fid,))

    def form_dosya_yolu(self, form):
        if not form or not form.get("dosya"):
            return ""
        klasor = self.yollar.silinenler if form.get("silindi") else self.yollar.formlar
        return os.path.join(klasor, form["dosya"])

    # --- toplamalar
    def toplamalar(self, kapali_da=True):
        sql = "SELECT t.*, f.ad AS form_adi, f.veri_turu FROM toplamalar t LEFT JOIN formlar f ON f.id=t.form_id"
        if not kapali_da:
            sql += " WHERE t.kapali=0"
        return self.sorgu(sql + " ORDER BY t.id DESC")

    def toplama(self, tid):
        return self.tek("""SELECT t.*, f.ad AS form_adi, f.veri_turu FROM toplamalar t
                           LEFT JOIN formlar f ON f.id=t.form_id WHERE t.id=?""", (tid,))

    def toplama_olustur(self, form_id, ad, son_tarih, sube_idleri, aciklama="", tur="Form toplama"):
        """Yeni iş (toplama). form_id None olabilir: formu olmayan plan, rapor, etkinlik ya da başka işler."""
        tid = self.calistir("INSERT INTO toplamalar (form_id, ad, baslangic, son_tarih, aciklama, tur) "
                            "VALUES (?,?,?,?,?,?)",
                            (form_id, ad, simdi_iso(), son_tarih, aciklama, tur or "Form toplama")).lastrowid
        for sid in sube_idleri:
            self.calistir("INSERT OR IGNORE INTO teslimler (toplama_id, sube_id) VALUES (?,?)", (tid, sid))
        return tid

    def toplama_sil(self, tid):
        for t in ("teslimler", "risk_verileri"):
            self.calistir("DELETE FROM %s WHERE toplama_id=?" % t, (tid,))
        self.calistir("DELETE FROM toplamalar WHERE id=?", (tid,))
        self.calistir("UPDATE takvim SET toplama_id=NULL WHERE toplama_id=?", (tid,))

    def toplama_ozeti(self, tid):
        """(şube sayısı, tamamlanan sayısı)"""
        r = self.tek("SELECT COUNT(*) AS n, SUM(CASE WHEN durum='teslim' THEN 1 ELSE 0 END) AS t "
                     "FROM teslimler WHERE toplama_id=?", (tid,))
        return (r["n"] or 0, r["t"] or 0) if r else (0, 0)

    # --- takvim (Yaklaşan İşler)
    def takvim(self, gizli_de=False):
        sql = "SELECT * FROM takvim" + ("" if gizli_de else " WHERE gizli=0")
        return self.sorgu(sql + " ORDER BY tarih, ad")

    def takvim_kaydi(self, kid):
        return self.tek("SELECT * FROM takvim WHERE id=?", (kid,))

    def takvim_kaydet(self, ad, tarih, aciklama="", kid=None, kaynak="Kullanıcı", anahtar=""):
        """kid verilirse kaydı düzenler. Öğretmenin düzenlediği RAM ve plan kayıtları 'elle' işaretlenir;
        RAM takvimi güncellenince ya da plan yeniden yüklenince öğretmenin tarihi korunur."""
        if kid:
            self.calistir("UPDATE takvim SET ad=?, tarih=?, aciklama=?, elle=1 WHERE id=?", (ad, tarih, aciklama, kid))
            return kid
        return self.calistir("INSERT INTO takvim (ad, tarih, aciklama, kaynak, anahtar) VALUES (?,?,?,?,?)",
                             (ad, tarih, aciklama, kaynak, anahtar)).lastrowid

    def takvim_tamam(self, kid, tamam=True):
        self.calistir("UPDATE takvim SET tamam=?, tamam_tarihi=? WHERE id=?",
                      (1 if tamam else 0, simdi_iso() if tamam else None, kid))

    def takvim_sil(self, kid):
        """RAM'in gönderdiği kayıtlar silinmez, gizlenir (yoksa bir sonraki güncellemede geri gelirdi)."""
        k = self.takvim_kaydi(kid)
        if k and k["kaynak"] == "RAM":
            self.calistir("UPDATE takvim SET gizli=1 WHERE id=?", (kid,))
        else:
            self.calistir("DELETE FROM takvim WHERE id=?", (kid,))

    def takvim_ise_bagla(self, kid, tid):
        self.calistir("UPDATE takvim SET toplama_id=? WHERE id=?", (tid, kid))

    def teslim_listesi(self, tid):
        satirlar = self.sorgu("""SELECT t.*, s.ad AS sube, s.mevcut, s.ogretmen_id, o.ad_soyad AS ogretmen,
                                 o.telefon AS telefon FROM teslimler t JOIN subeler s ON s.id=t.sube_id
                                 LEFT JOIN ogretmenler o ON o.id=s.ogretmen_id WHERE t.toplama_id=?""", (tid,))
        hat = {r["ogretmen_id"]: r for r in self.sorgu(
            """SELECT ogretmen_id, COUNT(*) AS sayi, MAX(tarih) AS son FROM gonderimler
               WHERE toplama_id=? AND tur='Hatırlatma' AND sonuc IN ('BAŞARILI','DOĞRULANAMADI')
               GROUP BY ogretmen_id""", (tid,))}
        for r in satirlar:
            h = hat.get(r["ogretmen_id"])
            r["hatirlatma_sayisi"] = h["sayi"] if h else 0
            r["son_hatirlatma"] = h["son"] if h else ""
        return sorted(satirlar, key=lambda r: sube_sira_anahtari(r["sube"]))

    def teslim_isaretle(self, tid, sid, teslim=True, yol="kağıt", dosya=""):
        if teslim:
            self.calistir("""UPDATE teslimler SET durum='teslim', teslim_tarihi=?, yol=?,
                             dosya=CASE WHEN ?<>'' THEN ? ELSE dosya END WHERE toplama_id=? AND sube_id=?""",
                          (simdi_iso(), yol, dosya, dosya, tid, sid))
        else:
            self.calistir("UPDATE teslimler SET durum='bekliyor', teslim_tarihi=NULL, yol='' "
                          "WHERE toplama_id=? AND sube_id=?", (tid, sid))

    # --- risk verileri
    def risk_verisi(self, tid, sid):
        r = self.tek("SELECT degerler FROM risk_verileri WHERE toplama_id=? AND sube_id=?", (tid, sid))
        return json.loads(r["degerler"]) if r else None

    def risk_kaydet(self, tid, sid, degerler):
        self.calistir("INSERT OR REPLACE INTO risk_verileri VALUES (?,?,?,?)",
                      (tid, sid, json.dumps(degerler), simdi_iso()))

    # --- gönderimler
    def gonderim_ekle(self, k):
        self.calistir("""INSERT INTO gonderimler (tarih, ogretmen, telefon, sube, form, tur, mesaj, dosya,
                         mesaj_durumu, dosya_durumu, sonuc, aciklama, toplama_id, ogretmen_id)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (k["tarih"], k["ogretmen"], k["telefon"], k["sube"], k["form"], k["tur"], k["mesaj"],
                       k["dosya"], k["mesaj_durumu"], k["dosya_durumu"], k["sonuc"], k["aciklama"],
                       k.get("toplama_id"), k.get("ogretmen_id")))

    def gonderimler(self):
        return self.sorgu("SELECT * FROM gonderimler ORDER BY id DESC")


TR_ALFABE = "0123456789aâbcçdefgğhıiîjklmnoöprsştuüûvyz"


def tr_sira(metin):
    """Türkçe alfabe sırasına göre sıralama anahtarı."""
    s = str(metin or "").replace("I", "ı").replace("İ", "i").lower()
    return [TR_ALFABE.index(ch) if ch in TR_ALFABE else 100 + ord(ch) for ch in s]


def sube_sira_anahtari(ad):
    """'5/A' < '5/B' < '6/A' < '10/A'; anasınıfı başta."""
    a = katla(ad)
    if a.startswith("ana") or a.startswith("oo") or "okuloncesi" in a:
        return (0, 0, a)
    m = re.match(r"\s*(\d+)", str(ad))
    if m:
        return (1, int(m.group(1)), a)
    return (2, 0, a)


# ================================================================
# EXCEL'DEN LİSTE ALMA
# ================================================================
def excel_satirlari(yol):
    """İlk sayfanın satırlarını (başlık, satırlar) döndürür."""
    import openpyxl
    wb = openpyxl.load_workbook(yol, read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        satirlar = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    satirlar = [r for r in satirlar if any(v not in (None, "") for v in r)]
    return satirlar


def _sutun_bul(baslik, adaylar):
    for i, b in enumerate(baslik):
        kb = katla(b)
        if any(a in kb for a in adaylar):
            return i
    return None


def ogretmen_listesi_oku(yol):
    """Excel'den öğretmen listesi: Ad Soyad (ya da Ad + Soyad), Telefon, isteğe bağlı Şube/Görev."""
    satirlar = excel_satirlari(yol)
    if not satirlar:
        return []
    baslik_idx = 0
    for i, r in enumerate(satirlar[:10]):
        if _sutun_bul(r, ("telefon", "gsm", "cep")) is not None:
            baslik_idx = i
            break
    b = satirlar[baslik_idx]
    c_adsoyad = _sutun_bul(b, ("adsoyad", "adisoyadi", "adivesoyadi", "ogretmen"))
    c_ad = _sutun_bul(b, ("adi",)) if c_adsoyad is None else None
    c_soyad = _sutun_bul(b, ("soyad",)) if c_adsoyad is None else None
    c_tel = _sutun_bul(b, ("telefon", "gsm", "cep", "numara"))
    c_sube = _sutun_bul(b, ("sube", "sinif"))
    c_gorev = _sutun_bul(b, ("brans", "gorev", "alan"))
    if c_tel is None or (c_adsoyad is None and c_ad is None):
        raise ValueError("Excel'de 'Ad Soyad' ve 'Telefon' sütunları bulunamadı. İlk satıra bu başlıkları yazın.")
    sonuc = []
    for r in satirlar[baslik_idx + 1:]:
        def h(c):
            return str(r[c]).strip() if c is not None and c < len(r) and r[c] is not None else ""
        ad = h(c_adsoyad) if c_adsoyad is not None else (h(c_ad) + " " + h(c_soyad)).strip()
        if not ad:
            continue
        tel = r[c_tel] if c_tel < len(r) else ""
        if isinstance(tel, float):
            tel = str(int(tel))
        sonuc.append({"ad": ad, "telefon": str(tel or "").strip(), "sube": h(c_sube), "gorev": h(c_gorev)})
    return sonuc


def sube_listesi_oku(yol):
    """Excel'den şube listesi: Şube, Mevcut, isteğe bağlı Sınıf Öğretmeni."""
    satirlar = excel_satirlari(yol)
    if not satirlar:
        return []
    baslik_idx = 0
    for i, r in enumerate(satirlar[:10]):
        if _sutun_bul(r, ("sube", "sinif")) is not None:
            baslik_idx = i
            break
    b = satirlar[baslik_idx]
    c_sube = _sutun_bul(b, ("sube", "sinif"))
    c_mevcut = _sutun_bul(b, ("mevcut", "ogrencisayisi", "sayi"))
    c_ogr = _sutun_bul(b, ("ogretmen", "rehber", "danisman"))
    if c_ogr == c_sube:
        c_ogr = None
    if c_sube is None:
        raise ValueError("Excel'de 'Şube' sütunu bulunamadı. İlk satıra 'Şube' ve 'Mevcut' başlıklarını yazın.")
    sonuc = []
    for r in satirlar[baslik_idx + 1:]:
        ad = str(r[c_sube]).strip() if c_sube < len(r) and r[c_sube] is not None else ""
        if not ad:
            continue
        mevcut = None
        if c_mevcut is not None and c_mevcut < len(r) and r[c_mevcut] not in (None, ""):
            try:
                mevcut = int(float(r[c_mevcut]))
            except (TypeError, ValueError):
                mevcut = None
        ogr = str(r[c_ogr]).strip() if c_ogr is not None and c_ogr < len(r) and r[c_ogr] else ""
        sonuc.append({"ad": ad, "mevcut": mevcut, "ogretmen": ogr})
    return sonuc


def ornek_liste_excel(yol, tur):
    """Kullanıcının doldurması için örnek Excel listesi."""
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook()
    ws = wb.active
    if tur == "ogretmen":
        ws.title = "Öğretmenler"
        ws.append(["Ad Soyad", "Telefon", "Branş / Görev"])
        ws.append(["Ayşe Yılmaz", "0505 123 45 67", "Sınıf Öğretmeni"])
    else:
        ws.title = "Şubeler"
        ws.append(["Şube", "Mevcut", "Sınıf Öğretmeni"])
        ws.append(["5/A", 28, "Ayşe Yılmaz"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, w in zip("ABC", (28, 18, 24)):
        ws.column_dimensions[col].width = w
    wb.save(yol)


# ================================================================
# YEDEKLEME
# ================================================================
YEDEK_ONEK = "Yedek "


class Yedekleyici:
    """Veriler klasörünün tamamını tek dosya (zip) olarak yedekler."""

    def __init__(self, veri: Veri):
        self.veri = veri
        self.yollar = veri.yollar

    def _sifre(self):
        return self.veri.ayar("yedek_sifre", "")

    def ikinci_yer(self):
        return self.veri.ayar("ikinci_yedek_yeri", "")

    def yedek_al(self, sebep="elle"):
        """Yedek alır, doğrular, ikinci yere kopyalar. Dönüş: (yedek_yolu, mesajlar listesi)."""
        mesajlar = []
        os.makedirs(self.yollar.yedekler, exist_ok=True)
        z = datetime.datetime.now()
        ad = "%s%s (%s).zip" % (YEDEK_ONEK, okunur_tarih(z), sebep)
        hedef = os.path.join(self.yollar.yedekler, dosya_adi_temizle(ad))
        if os.path.exists(hedef):
            hedef = hedef[:-4] + " %02d.zip" % z.second
        gecici = tempfile.mkdtemp(prefix="oft_yedek_")
        try:
            # Veritabanının tutarlı anlık kopyası
            db_kopya = os.path.join(gecici, os.path.basename(self.yollar.db))
            with self.veri.kilit:
                hedef_db = sqlite3.connect(db_kopya)
                self.veri.db.backup(hedef_db)
                hedef_db.close()
            self._zip_yaz(hedef, db_kopya)
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
        dogru, hata = self.dogrula(hedef)
        if not dogru:
            mesajlar.append("Yedek alındı ama kontrolde sorun çıktı: %s" % hata)
            log_yaz("Yedek doğrulanamadı: %s %s" % (hedef, hata), "HATA")
        self.veri.ayar_yaz("son_yedek", simdi_iso())
        ikinci = self.ikinci_yer()
        if ikinci:
            try:
                os.makedirs(ikinci, exist_ok=True)
                shutil.copy2(hedef, os.path.join(ikinci, os.path.basename(hedef)))
                self.veri.ayar_yaz("son_ikinci_yedek", simdi_iso())
                self.temizle(ikinci)
            except Exception as e:
                mesajlar.append("İkinci yedek yerine yazılamadı (%s): %s" % (ikinci, e))
                log_yaz("İkinci yedek yazılamadı: %s" % e, "UYARI")
        self.temizle(self.yollar.yedekler)
        log_yaz("Yedek alındı: %s" % hedef)
        return hedef, mesajlar

    def _zip_yaz(self, hedef, db_kopya, sifre=None, ekler=None):
        sifre = self._sifre() if sifre is None else sifre
        dosyalar = []
        for kok, _, adlar in os.walk(self.yollar.veri):
            for a in adlar:
                tam = os.path.join(kok, a)
                if os.path.abspath(tam) == os.path.abspath(self.yollar.db) or a.endswith("-journal"):
                    continue
                dosyalar.append((tam, os.path.relpath(tam, self.yollar.veri)))
        dosyalar.append((db_kopya, os.path.basename(self.yollar.db)))
        bilgi = json.dumps({"program": PROGRAM_ADI, "surum": SURUM, "tarih": simdi_iso(),
                            "okul": self.veri.ayar("okul_adi")}, ensure_ascii=False)
        if sifre:
            import pyzipper
            with pyzipper.AESZipFile(hedef, "w", compression=pyzipper.ZIP_DEFLATED,
                                     encryption=pyzipper.WZ_AES) as zf:
                zf.setpassword(sifre.encode("utf-8"))
                for tam, ic in dosyalar:
                    zf.write(tam, ic)
                zf.writestr("yedek_bilgisi.json", bilgi)
                for ad, icerik in (ekler or {}).items():
                    zf.writestr(ad, icerik)
        else:
            with zipfile.ZipFile(hedef, "w", zipfile.ZIP_DEFLATED) as zf:
                for tam, ic in dosyalar:
                    zf.write(tam, ic)
                zf.writestr("yedek_bilgisi.json", bilgi)
                for ad, icerik in (ekler or {}).items():
                    zf.writestr(ad, icerik)

    def _ac(self, yol, sifre=None):
        try:
            import pyzipper
            zf = pyzipper.AESZipFile(yol)
            s = sifre if sifre is not None else self._sifre()
            if s:
                zf.setpassword(s.encode("utf-8"))
            return zf
        except ImportError:
            return zipfile.ZipFile(yol)

    def sifreli_mi(self, yol):
        with zipfile.ZipFile(yol) as zf:
            return any(i.flag_bits & 0x1 for i in zf.infolist())

    def dogrula(self, yol, sifre=None):
        try:
            with self._ac(yol, sifre) as zf:
                adlar = zf.namelist()
                if not ({DB_ADI, ESKI_DB_ADI} & set(adlar)):
                    return False, "veritabanı dosyası yedekte yok"
                bozuk = zf.testzip()
                if bozuk:
                    return False, "bozuk dosya: %s" % bozuk
                gecici = tempfile.mkdtemp(prefix="oft_dogrula_")
                try:
                    db_ic = DB_ADI if DB_ADI in adlar else ESKI_DB_ADI
                    zf.extract(db_ic, gecici)
                    c = sqlite3.connect(os.path.join(gecici, db_ic))
                    sonuc = c.execute("PRAGMA integrity_check").fetchone()[0]
                    c.close()
                finally:
                    shutil.rmtree(gecici, ignore_errors=True)
                if sonuc != "ok":
                    return False, "veritabanı bozuk"
            return True, ""
        except RuntimeError as e:
            return False, "şifre yanlış ya da eksik (%s)" % e
        except Exception as e:
            return False, str(e)

    def yedekler(self, klasor=None):
        klasor = klasor or self.yollar.yedekler
        if not os.path.isdir(klasor):
            return []
        liste = []
        for a in os.listdir(klasor):
            if a.startswith(YEDEK_ONEK) and a.lower().endswith(".zip"):
                tam = os.path.join(klasor, a)
                liste.append({"ad": a[:-4], "yol": tam, "zaman": os.path.getmtime(tam),
                              "boyut": os.path.getsize(tam)})
        return sorted(liste, key=lambda x: -x["zaman"])

    def temizle(self, klasor, gun=30):
        """Son 30 günün yedekleri ve daha eski her ayın en yeni yedeği saklanır."""
        sinir = time.time() - gun * 86400
        aylik = {}
        for y in self.yedekler(klasor):
            if y["zaman"] >= sinir:
                continue
            ay = time.strftime("%Y-%m", time.localtime(y["zaman"]))
            if ay not in aylik:
                aylik[ay] = y  # liste yeniden eskiye; ilk gelen o ayın en yenisi
            else:
                try:
                    os.remove(y["yol"])
                except OSError:
                    pass

    def gun_yedegi_gerekli_mi(self):
        son = self.veri.ayar("son_yedek")
        if not son:
            return True
        try:
            return (datetime.datetime.now() - datetime.datetime.fromisoformat(son)).total_seconds() > 86400
        except ValueError:
            return True

    def ikinci_yer_uyarisi(self, gun=3):
        """İkinci yedek yeri seçilmemişse ya da birkaç gündür yazılamadıysa uyarı metni."""
        ikinci = self.ikinci_yer()
        if not ikinci:
            return ("İkinci yedek yeri seçilmedi. Bilgisayar bozulursa verileriniz kaybolabilir. "
                    "Yedekleme sayfasından flash bellek, başka bir disk ya da OneDrive/Google Drive "
                    "klasörü seçin.")
        son = self.veri.ayar("son_ikinci_yedek")
        if son:
            try:
                fark = datetime.datetime.now() - datetime.datetime.fromisoformat(son)
                if fark.days >= gun:
                    return ("İkinci yedek yerine (%s) %d gündür yedek yazılamadı. Flash bellek takılı mı, "
                            "klasör erişilebilir mi kontrol edin." % (ikinci, fark.days))
            except ValueError:
                pass
        elif not os.path.isdir(ikinci):
            return "İkinci yedek yeri (%s) şu an erişilemiyor." % ikinci
        return ""

    def geri_yukle(self, yol, sifre=None):
        """Yedeği geri yükler. Önce mevcut durumun yedeğini alır. Dönüş: (başarılı, mesaj)."""
        dogru, hata = self.dogrula(yol, sifre)
        if not dogru:
            return False, "Bu yedek geri yüklenemez: %s" % hata
        self.yedek_al("geri yükleme öncesi")
        gecici = tempfile.mkdtemp(prefix="oft_geri_")
        try:
            with self._ac(yol, sifre) as zf:
                zf.extractall(gecici)
            for ek in ("yedek_bilgisi.json", "tasima_bilgisi.json"):
                try:
                    os.remove(os.path.join(gecici, ek))
                except OSError:
                    pass
            eski_veritabanini_tasi(gecici)  # 1.4.0 öncesi yedekler
            self.veri.kapat()
            eski = self.yollar.veri + "_eski_" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
            os.replace(self.yollar.veri, eski)
            try:
                shutil.copytree(gecici, self.yollar.veri)
            except Exception:
                if os.path.exists(self.yollar.veri):
                    shutil.rmtree(self.yollar.veri, ignore_errors=True)
                os.replace(eski, self.yollar.veri)
                raise
            shutil.rmtree(eski, ignore_errors=True)
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
            self.veri.baglan()
        log_yaz("Yedek geri yüklendi: %s" % yol)
        return True, "Yedek geri yüklendi."

    # ------------------------------------------------------------ başka bilgisayarda çalışma (taşıma dosyası)
    def tasima_durumu(self):
        """Bu bilgisayardaki taşıma bilgisi: {son_paket, tarih, cihaz, tur, degisiklik}"""
        v = self.veri
        return {"son_paket": v.ayar("son_paket"), "tarih": v.ayar("son_paket_tarih"), "cihaz": v.ayar("son_paket_cihaz"),
                "tur": v.ayar("son_paket_tur"), "degisiklik": v.ayar("degisiklik")}

    def tasima_olustur(self, hedef, sifre):
        """Bütün bilgileri şifreli taşıma dosyasına yazar. Bu bilgisayarda 'değişiklik yok' sayılır; dosyayı alan
        bilgisayarda değişiklik yapılıp geri getirilince bu bilgisayardaki bilgilerle uyumlu olduğu anlaşılır."""
        if not sifre:
            raise ValueError("Taşıma dosyası şifresiz oluşturulamaz.")
        v = self.veri
        eski = {k: v.ayar(k) for k in ("son_paket", "son_paket_tarih", "son_paket_cihaz", "son_paket_tur", "degisiklik")}
        paket = uuid.uuid4().hex[:16]
        bilgi = {"paket": paket, "temel": eski["son_paket"], "tarih": simdi_iso(), "cihaz": cihaz_adi(),
                 "surum": SURUM, "okul": v.ayar("okul_adi")}
        with v.sessiz():
            for k, d in (("son_paket", paket), ("son_paket_tarih", bilgi["tarih"]), ("son_paket_cihaz", cihaz_adi()),
                         ("son_paket_tur", "olusturuldu"), ("degisiklik", "")):
                v.ayar_yaz(k, d)
        gecici = tempfile.mkdtemp(prefix="oft_tasima_")
        try:
            db_kopya = os.path.join(gecici, os.path.basename(self.yollar.db))
            with v.kilit:
                hedef_db = sqlite3.connect(db_kopya)
                v.db.backup(hedef_db)
                hedef_db.close()
            self._zip_yaz(hedef + ".tmp", db_kopya, sifre=sifre,
                          ekler={"tasima_bilgisi.json": json.dumps(bilgi, ensure_ascii=False)})
            dogru, hata = self.dogrula(hedef + ".tmp", sifre)
            if not dogru:
                raise ValueError("Taşıma dosyası doğrulanamadı: %s" % hata)
            os.replace(hedef + ".tmp", hedef)
        except Exception:
            with v.sessiz():
                for k, d in eski.items():
                    v.ayar_yaz(k, d)
            v._kirli = bool(eski["degisiklik"])
            try:
                os.remove(hedef + ".tmp")
            except OSError:
                pass
            raise
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
        v._kirli = False
        log_yaz("Taşıma dosyası oluşturuldu: %s" % hedef)
        return bilgi

    def tasima_bilgisi(self, yol, sifre):
        """Dosya bir taşıma dosyasıysa içindeki bilgi, değilse None. Şifre yanlışsa RuntimeError."""
        with self._ac(yol, sifre) as zf:
            if "tasima_bilgisi.json" not in zf.namelist():
                return None
            return json.loads(zf.read("tasima_bilgisi.json").decode("utf-8"))

    def _bos_mu(self):
        v = self.veri
        if v.ayar("okul_adi"):
            return False
        for tablo in ("toplamalar", "ogretmenler", "subeler", "takvim"):
            try:
                if v.tek("SELECT 1 AS x FROM %s LIMIT 1" % tablo):
                    return False
            except sqlite3.Error:
                pass
        return True

    def tasima_uyarilari(self, bilgi):
        """Taşıma dosyası yüklenmeden önce öğretmene söylenecekler. Dönüş: (engel metni ya da '', [uyarılar])."""
        if surum_karsilastir(bilgi.get("surum", "0"), SURUM) > 0:
            return ("Bu dosya programın daha yeni bir sürümüyle (%s) oluşturulmuş; bu bilgisayardaki program %s. "
                    "Önce Yardım menüsünden programı güncelleyin, sonra dosyayı yükleyin." % (bilgi.get("surum"), SURUM)), []
        d = self.tasima_durumu()
        if bilgi.get("paket") and bilgi["paket"] == d["son_paket"] and not d["degisiklik"]:
            return ("Bu dosyadaki bilgiler bu bilgisayarda zaten var (aynı taşıma dosyası). Yüklemeye gerek yok."), []
        if self._bos_mu():
            return "", []
        uyarilar = []
        if d["degisiklik"]:
            uyarilar.append("Bu bilgisayarda %s tarihinden beri değişiklik yapılmış ve sonrasında taşıma dosyası "
                            "oluşturulmamış. Dosyayı yüklerseniz bu bilgisayardaki o değişiklikler kaybolur."
                            % okunur_tarih(d["degisiklik"]))
        if bilgi.get("temel") != d["son_paket"]:
            if d["son_paket"]:
                uyarilar.append("Bu dosya, bu bilgisayardaki son bilgilerin devamı değil; daha eski bir dosya olabilir. "
                                "Dosya: %s, %s bilgisayarında oluşturuldu. Bu bilgisayardaki son taşıma: %s."
                                % (okunur_tarih(bilgi.get("tarih")), bilgi.get("cihaz") or "?",
                                   okunur_tarih(d["tarih"]) if d["tarih"] else "-"))
            else:
                uyarilar.append("Bu bilgisayardaki bilgiler daha önce hiç taşıma dosyasıyla eşleştirilmedi. Dosyayı "
                                "yüklerseniz bu bilgisayardaki bütün bilgiler dosyadakilerle değişir.")
        return "", uyarilar

    def tasima_yukle(self, yol, sifre, bilgi):
        """Taşıma dosyasını yükler; bu bilgisayara özgü ayarlar korunur. Dönüş: (başarılı, mesaj)."""
        v = self.veri
        # Yalnızca bu bilgisayarda kayıtlı olanlar korunur; kayıtlı olmayanlar silinir (program varsayılanı geçerli olur)
        yerel = {r["anahtar"]: r["deger"] for r in v.sorgu("SELECT anahtar, deger FROM ayarlar")
                 if r["anahtar"] in YEREL_AYARLAR}
        ok, m = self.geri_yukle(yol, sifre)
        if not ok:
            return ok, m
        with v.sessiz():
            for k in YEREL_AYARLAR:
                if k in yerel:
                    v.calistir("INSERT OR REPLACE INTO ayarlar VALUES (?,?)", (k, yerel[k]))
                else:
                    v.calistir("DELETE FROM ayarlar WHERE anahtar=?", (k,))
            v.ayar_yaz("son_paket", bilgi.get("paket", ""))
            v.ayar_yaz("son_paket_tarih", simdi_iso())
            v.ayar_yaz("son_paket_cihaz", bilgi.get("cihaz", ""))
            v.ayar_yaz("son_paket_tur", "yuklendi")
            v.ayar_yaz("degisiklik", "")
            v.ayar_yaz("tasima_sifre", sifre)
        v._kirli = False
        log_yaz("Taşıma dosyası yüklendi: %s (%s)" % (yol, bilgi.get("cihaz")))
        return True, "Taşıma dosyası yüklendi."

    def disa_aktar(self, hedef_yol):
        """Başka bilgisayara taşımak için bütün verileri tek dosyaya yazar."""
        kaynak, mesajlar = self.yedek_al("taşıma")
        shutil.copy2(kaynak, hedef_yol)
        return mesajlar


def bulut_klasorleri():
    """Bilgisayarda bulunan OneDrive / Google Drive klasörleri (ikinci yedek yeri önerisi)."""
    adaylar = []
    ev = os.path.expanduser("~")
    for anahtar in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        v = os.environ.get(anahtar)
        if v and os.path.isdir(v):
            adaylar.append(v)
    for a in ("OneDrive", "Google Drive", "My Drive", "Drive'ım"):
        p = os.path.join(ev, a)
        if os.path.isdir(p):
            adaylar.append(p)
    if sys.platform.startswith("win"):
        for harf in "GHIJ":
            for a in ("My Drive", "Drive'ım"):
                p = "%s:\\%s" % (harf, a)
                if os.path.isdir(p):
                    adaylar.append(p)
    tekil = []
    for a in adaylar:
        if os.path.abspath(a) not in [os.path.abspath(t) for t in tekil]:
            tekil.append(a)
    return tekil


# ================================================================
# FORM KÜTÜPHANESİ
# ================================================================
DESTEKLENEN_UZANTILAR = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".odt", ".ods", ".rtf", ".txt")


def klasor_icinde_mi(yol, ust):
    """yol, ust klasörün kendisi ya da içinde mi?"""
    try:
        a, b = os.path.normcase(os.path.abspath(yol)), os.path.normcase(os.path.abspath(ust))
        return a == b or a.startswith(b.rstrip("\\/") + os.sep)
    except Exception:
        return False


def ayni_dosya_mi(a, b):
    """İki dosyanın içeriği aynı mı (boyut + içerik)."""
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        with open(a, "rb") as f1, open(b, "rb") as f2:
            return f1.read() == f2.read()
    except OSError:
        return False


def gomulu_katalog():
    from oft_katalog import GOMULU_KATALOG
    return [dict(x) for x in GOMULU_KATALOG]


def okul_katalogu(katalog):
    """Okullarda kullanılan formlar: kodu a ya da c ile bitenler (b: yalnız RAM).
    Form haritasında bir sayfaya giden (web) kayıtların yerine, bilinen doğrudan dosya bağlantıları konur
    (ör. RİBA sınıf/okul sonuç çizelgeleri tek bir sayfada dört kademe için ayrı Excel dosyasıdır)."""
    gomulu = gomulu_katalog()
    sonuc, eklenen = [], set()
    for k in katalog:
        if k.get("kullanim") == "b":
            continue
        if k.get("tur") == "web":
            for g in gomulu:
                if k.get("kod") and g["kod"] == k["kod"] and g["tur"] != "web" and g["url"] not in eklenen:
                    sonuc.append(dict(g))
                    eklenen.add(g["url"])
            continue
        if k["url"] not in eklenen:
            sonuc.append(k)
            eklenen.add(k["url"])
    # Haritada hiç bulunmayan ama sayfadan çıkarılmış gömülü kayıtlar (ör. S.Ç.14.a)
    kodlar = {k.get("kod") for k in katalog}
    for g in gomulu:
        if g["kod"] in kodlar and g["tur"] != "web" and g["url"] not in eklenen and g.get("kullanim") != "b":
            sonuc.append(dict(g))
            eklenen.add(g["url"])
    return sonuc


def form_haritasi_oku(pdf_yolu):
    """Form haritası PDF'indeki bağlantıları form kodu ve adıyla çıkarır."""
    from pypdf import PdfReader
    import pdfplumber
    kod_re = re.compile(r"([BS]\.[A-ZÇĞİÖŞÜ]{1,2}\.(?:[A-ZÇĞİÖŞÜ]\.)?\d+\.[abc])")

    def satir_metni(chars):
        chars = sorted(chars, key=lambda c: (round(c["top"] / 3), c["x0"]))
        satirlar, son_top = [], None
        for c in chars:
            if son_top is None or abs(c["top"] - son_top) > 3:
                satirlar.append([])
                son_top = c["top"]
            satirlar[-1].append(c)
        parcalar = []
        for s in satirlar:
            s.sort(key=lambda c: c["x0"])
            t, onceki = "", None
            for c in s:
                if onceki is not None and c["x0"] - onceki["x1"] > c["size"] * 0.22:
                    t += " "
                t += c["text"]
                onceki = c
            parcalar.append(t)
        return re.sub(r"\s+", " ", " ".join(parcalar).replace("\ufffd", "i")).strip()

    okuyucu = PdfReader(pdf_yolu)
    sonuc, gorulen = [], set()
    with pdfplumber.open(pdf_yolu) as p:
        for sayfa_no, sayfa in enumerate(okuyucu.pages):
            h = float(sayfa.mediabox.height)
            chars = [c for c in p.pages[sayfa_no].chars if c["text"].strip()]
            for a in sayfa.get("/Annots") or []:
                o = a.get_object()
                act = o.get("/A")
                if not (act and act.get_object().get("/URI")):
                    continue
                url = str(act.get_object()["/URI"])
                if url in gorulen:
                    continue
                gorulen.add(url)
                rx0, ry0, rx1, ry1 = [float(v) for v in o["/Rect"]]
                x0, x1 = min(rx0, rx1), max(rx0, rx1)
                t, b = h - max(ry0, ry1), h - min(ry0, ry1)

                def icinde(c, sol):
                    cx, cy = (c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2
                    return sol <= cx <= x1 and t - 1 <= cy <= b + 1
                ad = satir_metni([c for c in chars if icinde(c, x0)])
                m = kod_re.search(ad.replace(" ", ""))
                if m:
                    kod = m.group(1)
                    ad = re.sub(r"^[BS](\s?\.\s?\S+?)*?\s?\.\s?[abc]\s?\.?\s", "", ad).strip()
                else:
                    sol = satir_metni([c for c in chars if icinde(c, x0 - 75) and c["x1"] <= x0 + 1])
                    m = kod_re.search(sol.replace(" ", ""))
                    kod = m.group(1) if m else ""
                ad = re.sub(r"\s*YENİ\s*$", "", ad).strip(" *")
                tur = url.rsplit(".", 1)[-1].lower() if re.search(r"/[^/]+\.\w{3,4}$", url) else "web"
                sonuc.append({"kod": kod, "ad": ad or url.rsplit("/", 1)[-1], "url": url, "tur": tur,
                              "kullanim": kod[-1] if kod else ""})
    return sonuc


def katalog_farklari(katalog, formlar):
    """Katalogdaki her form için durum: 'yeni' (kütüphanede yok), 'degismis' (bağlantı değişmiş), 'ayni'."""
    # Aynı kodu taşıyan birden çok form olabilir (ör. dört kademenin RİBA çizelgeleri): o zaman ada da bakılır
    kod_sayisi = {}
    for k in katalog:
        kod_sayisi[k["kod"]] = kod_sayisi.get(k["kod"], 0) + 1
    orgm = [f for f in formlar if f.get("kaynak") == "ÖRGM"]
    kod_ile = {f["kod"]: f for f in orgm if f.get("kod")}
    ad_ile = {katla(f["ad"]): f for f in orgm}
    kod_ad_ile = {(f.get("kod") or "", katla(f["ad"])): f for f in orgm}
    sonuc = []
    for k in katalog:
        if k["kod"] and kod_sayisi.get(k["kod"], 0) == 1:
            f = kod_ile.get(k["kod"])
        elif k["kod"]:
            f = kod_ad_ile.get((k["kod"], katla(k["ad"])))
        else:
            f = ad_ile.get(katla(k["ad"]))
        if not f:
            durum = "yeni"
        elif f.get("kaynak_url") != k["url"] or not f.get("dosya"):
            durum = "degismis"
        else:
            durum = "ayni"
        sonuc.append(dict(k, durum=durum, form_id=f["id"] if f else None))
    return sonuc


def _ssl_baglami():
    """Windows'un kendi sertifika doğrulamasını kullanır (eksik ara sertifikaları Windows tamamlar).
    MEB sitelerinin bir kısmı sertifika zincirini eksik gönderdiği için Python'un kendi doğrulaması başarısız olur."""
    import ssl
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return ssl.create_default_context()


def _powershell_indir(url, hedef, zaman_asimi):
    """Yedek yol: Windows'un kendi indirme altyapısı (tarayıcıyla aynı sertifika doğrulaması)."""
    komut = ("$ProgressPreference='SilentlyContinue';"
             "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;"
             "Invoke-WebRequest -UseBasicParsing -TimeoutSec %d -UserAgent 'Mozilla/5.0 (Windows NT 10.0)' "
             "-Uri '%s' -OutFile '%s'" % (zaman_asimi, url.replace("'", "''"), hedef.replace("'", "''")))
    s = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True,
                       timeout=zaman_asimi + 30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if s.returncode != 0 or not os.path.exists(hedef):
        hata = (s.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        raise ValueError("Windows ile de indirilemedi: %s" % (hata[0] if hata else "bilinmeyen hata"))
    with open(hedef, "rb") as f:
        return f.read()


def indir(url, hedef, zaman_asimi=60, en_az=200):
    istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) RehberlikIsTakip"})
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi, context=_ssl_baglami()) as yanit:
            veri = yanit.read()
    except Exception as e:
        if not sys.platform.startswith("win"):
            raise
        log_yaz("Python ile indirilemedi (%s), Windows ile deneniyor: %s" % (url, e), "UYARI")
        veri = _powershell_indir(url, hedef, zaman_asimi)
    if len(veri) < en_az:
        raise ValueError("indirilen dosya boş görünüyor")
    if hedef.lower().endswith(".pdf") and not veri.startswith(b"%PDF"):
        raise ValueError("sunucu PDF yerine başka bir sayfa gönderdi")
    with open(hedef, "wb") as f:
        f.write(veri)


def indirme_hatasi_aciklamasi(hata):
    """Teknik indirme hatasını anlaşılır Türkçeye çevirir."""
    m = str(hata)
    if "CERTIFICATE" in m.upper() or "SSL" in m.upper():
        return "sitenin güvenlik sertifikası doğrulanamadı"
    if "timed out" in m or "zaman aşımı" in m.lower():
        return "site zamanında cevap vermedi"
    if "getaddrinfo" in m or "Name or service" in m or "11001" in m:
        return "internet bağlantısı yok ya da site bulunamadı"
    if "404" in m:
        return "form sitede bulunamadı (bağlantı değişmiş olabilir)"
    return m


def _benzersiz_ad(klasor, ad):
    taban, uz = os.path.splitext(ad)
    aday, n = ad, 2
    while os.path.exists(os.path.join(klasor, aday)):
        aday = "%s (%d)%s" % (taban, n, uz)
        n += 1
    return aday


def katalogdan_indir(veri, kayit):
    """Katalogdaki bir formu indirir ve kütüphaneye ekler ya da günceller. Dönüş: form id."""
    uz = "." + kayit["tur"] if kayit["tur"] != "web" else ".html"
    temel = dosya_adi_temizle(("%s %s" % (kayit["kod"], kayit["ad"])).strip())
    eski = veri.form(kayit["form_id"]) if kayit.get("form_id") else None
    gecici = os.path.join(veri.yollar.formlar, "_indiriliyor" + uz)
    indir(kayit["url"], gecici)
    try:
        imza_kaydet(veri.yollar, kayit["url"], {"uzunluk": os.path.getsize(gecici)})
    except Exception:
        pass
    if eski and eski.get("dosya"):
        # Eski sürüm silinenlere (arşiv) taşınır, istenirse geri alınabilir
        eski_yol = veri.form_dosya_yolu(eski)
        if os.path.exists(eski_yol):
            arsiv = _benzersiz_ad(veri.yollar.silinenler,
                                  "%s (eski sürüm %s)%s" % (os.path.splitext(eski["dosya"])[0],
                                                            datetime.date.today().isoformat(),
                                                            os.path.splitext(eski["dosya"])[1]))
            shutil.move(eski_yol, os.path.join(veri.yollar.silinenler, arsiv))
    ad = _benzersiz_ad(veri.yollar.formlar, temel + uz)
    os.replace(gecici, os.path.join(veri.yollar.formlar, ad))
    veri_turu = "risk_sinif" if katla(kayit["ad"]) == "sinifriskharitasi" else ""
    if eski:
        veri.calistir("UPDATE formlar SET ad=?, kod=?, dosya=?, tur=?, kaynak_url=?, kullanim=?, guncellenme=?, "
                      "silindi=0 WHERE id=?", (kayit["ad"], kayit["kod"], ad, kayit["tur"], kayit["url"],
                                                kayit.get("kullanim", ""), simdi_iso(), eski["id"]))
        return eski["id"]
    return veri.calistir("""INSERT INTO formlar (ad, kod, dosya, tur, kaynak, kaynak_url, kullanim, veri_turu,
                            eklenme) VALUES (?,?,?,?,'ÖRGM',?,?,?,?)""",
                         (kayit["ad"], kayit["kod"], ad, kayit["tur"], kayit["url"], kayit.get("kullanim", ""),
                          veri_turu, simdi_iso())).lastrowid


def riba_sinif_formu_mu(ad):
    a = katla(ad)
    return "riba" in a and "sinifsonuc" in a


def riba_okul_sablonu(veri, kademe):
    return riba_sablonu(veri, kademe, "Okul")


def riba_sablonu(veri, kademe, tur="Okul"):
    """Kademeye uygun resmi RİBA Okul (ya da Sınıf) Sonuç Çizelgesi'nin yolu.
    Kütüphanede yoksa ÖRGM'den indirip ekler."""
    aranan = katla("RİBA %s %s Sonuç Çizelgesi" % (kademe, tur))
    for f in veri.formlar():
        if katla(f["ad"]) == aranan and f.get("dosya"):
            yol = veri.form_dosya_yolu(f)
            if yol and os.path.exists(yol):
                return yol
    katalog = [k for k in gomulu_katalog() if katla(k["ad"]) == aranan]
    if not katalog:
        raise ValueError("RİBA %s %s Sonuç Çizelgesi form haritasında bulunamadı." % (kademe, tur))
    k = katalog_farklari(katalog, veri.formlar() + veri.formlar(silinmis=True))[0]
    fid = katalogdan_indir(veri, k)
    return veri.form_dosya_yolu(veri.form(fid))


# ======================================================================
# ÖRGM formlarının güncelliği
# ======================================================================
ORGM_ANA_SAYFA = "https://orgm.meb.gov.tr/"


def _imza_dosyasi(yollar):
    return os.path.join(yollar.veri, "form_imzalari.json")


def imzalar_oku(yollar):
    try:
        with open(_imza_dosyasi(yollar), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def imzalar_yaz(yollar, imzalar):
    yol = _imza_dosyasi(yollar)
    with open(yol + ".tmp", "w", encoding="utf-8") as f:
        json.dump(imzalar, f, ensure_ascii=False, indent=1)
    os.replace(yol + ".tmp", yol)


def imza_kaydet(yollar, url, imza):
    imzalar = imzalar_oku(yollar)
    imzalar[url] = dict(imza, kayit=simdi_iso())
    imzalar_yaz(yollar, imzalar)


def basliklar(url, zaman_asimi=20):
    """Dosyayı indirmeden sunucunun verdiği bilgileri alır.
    Dönüş: {'durum': 200/404..., 'uzunluk', 'etag', 'tarih'}"""
    istek = urllib.request.Request(url, method="HEAD",
                                   headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) RehberlikIsTakip"})
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi, context=_ssl_baglami()) as y:
            h = y.headers
            return {"durum": y.status, "uzunluk": int(h.get("Content-Length") or 0) or None,
                    "etag": h.get("ETag"), "tarih": h.get("Last-Modified")}
    except urllib.error.HTTPError as e:
        return {"durum": e.code, "uzunluk": None, "etag": None, "tarih": None}
    except Exception:
        if not sys.platform.startswith("win"):
            raise
        komut = ("$ProgressPreference='SilentlyContinue';"
                 "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;"
                 "try{$r=Invoke-WebRequest -Method Head -UseBasicParsing -TimeoutSec %d -Uri '%s';"
                 "Write-Output ($r.StatusCode);Write-Output ($r.Headers['Content-Length']);"
                 "Write-Output ($r.Headers['ETag']);Write-Output ($r.Headers['Last-Modified'])}"
                 "catch{if($_.Exception.Response){Write-Output ([int]$_.Exception.Response.StatusCode)}else{exit 1}}"
                 % (zaman_asimi, url.replace("'", "''")))
        s = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True,
                           timeout=zaman_asimi + 30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if s.returncode != 0:
            raise ValueError("sunucuya ulaşılamadı")
        satir = (s.stdout or b"").decode("utf-8", "replace").splitlines() + ["", "", "", ""]
        return {"durum": int(satir[0] or 0), "uzunluk": int(satir[1]) if satir[1].strip().isdigit() else None,
                "etag": satir[2].strip() or None, "tarih": satir[3].strip() or None}


ORGM_MENU = "https://orgm.meb.gov.tr/meb_iys_dosyalar/xml/diksubmenu.xml"
GOMULU_HARITA_URL = ("https://orgm.meb.gov.tr/meb_iys_dosyalar/2025_06/"
                     "02114108_16122806_formharitasi16.05.2025saat_09.45.pdf")


def _metin_al(url, zaman_asimi=30):
    fd, gecici = tempfile.mkstemp(suffix=".indir")
    os.close(fd)
    try:
        indir(url, gecici, zaman_asimi, en_az=1)
        with open(gecici, "rb") as f:
            return f.read().decode("utf-8", "replace")
    finally:
        try:
            os.remove(gecici)
        except OSError:
            pass


def form_haritasi_adresi_bul(metin):
    """ÖRGM menü dosyasında (ya da sayfada) 'Formlar ve Ölçme Araçları' bağlantısının adresi."""
    for m in re.finditer(r"<baslik>(.*?)</baslik>\s*<url>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</url>", metin, re.S):
        a = katla(m.group(1))
        if "form" in a and "olcmearac" in a:
            return urllib.parse.urljoin(ORGM_ANA_SAYFA, m.group(2).strip())
    for m in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', metin, re.S | re.I):
        a = katla(re.sub(r"<[^>]+>", " ", m.group(2)))
        if "formharita" in m.group(1).lower() or ("form" in a and "olcmearac" in a):
            return urllib.parse.urljoin(ORGM_ANA_SAYFA, m.group(1))
    m = re.search(r"[^\s\"'<>\[\]]*formharita[^\s\"'<>\[\]]*\.pdf", metin, re.I)
    if m:
        return urllib.parse.urljoin(ORGM_ANA_SAYFA, m.group(0))
    return None


def guncel_form_haritasi_adresi():
    """ÖRGM sitesindeki 'Formlar ve Ölçme Araçları' menüsünün gösterdiği güncel form haritası PDF'i."""
    for kaynak in (ORGM_MENU, ORGM_ANA_SAYFA):
        try:
            adres = form_haritasi_adresi_bul(_metin_al(kaynak))
            if adres:
                return adres
        except Exception as e:
            log_yaz("Form haritası adresi alınamadı (%s): %s" % (kaynak, e), "UYARI")
    raise ValueError("ÖRGM sitesinde form haritası bağlantısı bulunamadı")


def _katalog_dosyasi(yollar):
    return os.path.join(yollar.veri, "form_katalogu.json")


def kayitli_katalog(yollar):
    """Son okunan form haritası (yoksa programla gelen)."""
    try:
        with open(_katalog_dosyasi(yollar), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        # Programla gelen katalog bu haritadan çıkarıldı; ilk denetimde harita aynıysa yeniden indirilmez
        return {"url": GOMULU_HARITA_URL, "katalog": gomulu_katalog()}


def _anahtar(k):
    return (k.get("kod") or "", katla(k.get("ad")))


def form_denetimi(veri, ilerleme=None):
    """ÖRGM'deki formların güncelliğini denetler.
    Dönüş: {'harita_yeni': bool, 'harita_url', 'yeni': [katalog kaydı], 'degisen': [{'form', 'kayit', 'neden'}],
            'kaldirilan': [form], 'hatalar': [metin], 'denetlenen': sayı}"""
    sonuc = {"harita_yeni": False, "harita_url": "", "yeni": [], "degisen": [], "kaldirilan": [], "hatalar": [],
             "denetlenen": 0}
    onceki = kayitli_katalog(veri.yollar)
    katalog = okul_katalogu(onceki["katalog"])
    # 1) Form haritası değişti mi?
    try:
        url = guncel_form_haritasi_adresi()
        sonuc["harita_url"] = url
        if url != onceki.get("url"):
            pdf = os.path.join(veri.yollar.veri, "form_haritasi.pdf")
            indir(url, pdf, 120)
            yeni_katalog = form_haritasi_oku(pdf)
            if yeni_katalog:
                eski_anahtarlar = {_anahtar(k) for k in okul_katalogu(onceki["katalog"])}
                katalog = okul_katalogu(yeni_katalog)
                if onceki.get("url"):  # ilk denetimde her şey 'yeni' görünmesin
                    sonuc["harita_yeni"] = True
                    sonuc["yeni"] = [k for k in katalog if _anahtar(k) not in eski_anahtarlar]
                with open(_katalog_dosyasi(veri.yollar), "w", encoding="utf-8") as f:
                    json.dump({"url": url, "tarih": simdi_iso(), "katalog": yeni_katalog}, f, ensure_ascii=False)
    except Exception as e:
        sonuc["hatalar"].append("Form haritası denetlenemedi: %s" % indirme_hatasi_aciklamasi(e))
    # 2) Kütüphanedeki ÖRGM formlarının bağlantısı haritada değişmiş mi?
    formlar = veri.formlar()
    bilinen = set()
    for k in katalog_farklari(katalog, formlar):
        if k["durum"] == "degismis" and k.get("form_id"):
            f = veri.form(k["form_id"])
            sonuc["degisen"].append({"form": f, "kayit": k, "neden": "form haritasında yeni bir sürümü var"})
            bilinen.add(f["id"])
    # 3) Aynı adresteki dosya değişmiş ya da kaldırılmış mı?
    imzalar = imzalar_oku(veri.yollar)
    orgm = [f for f in formlar if f.get("kaynak") == "ÖRGM" and f.get("kaynak_url") and f["id"] not in bilinen
            and f.get("tur") != "html"]
    for i, f in enumerate(orgm, 1):
        if ilerleme:
            ilerleme(i, len(orgm), f["ad"])
        try:
            b = basliklar(f["kaynak_url"])
        except Exception as e:
            sonuc["hatalar"].append("%s denetlenemedi: %s" % (f["ad"], indirme_hatasi_aciklamasi(e)))
            continue
        sonuc["denetlenen"] += 1
        if b["durum"] == 404:
            sonuc["kaldirilan"].append(f)
            continue
        if b["durum"] != 200:
            continue
        eski = imzalar.get(f["kaynak_url"])
        if not eski or (not eski.get("etag") and eski.get("uzunluk") == b["uzunluk"]):
            imzalar[f["kaynak_url"]] = dict(b, kayit=simdi_iso())  # ilk kez: başlangıç kaydı
            continue
        degisti = (b["etag"] and eski.get("etag") and b["etag"] != eski["etag"] and
                   b["uzunluk"] != eski.get("uzunluk")) or \
                  (b["uzunluk"] and eski.get("uzunluk") and b["uzunluk"] != eski["uzunluk"])
        if degisti:
            kayit = {"kod": f.get("kod") or "", "ad": f["ad"], "url": f["kaynak_url"],
                     "tur": f.get("tur") or "pdf", "kullanim": f.get("kullanim") or "", "form_id": f["id"],
                     "durum": "degismis"}
            sonuc["degisen"].append({"form": f, "kayit": kayit, "neden": "ÖRGM'deki dosyası değişmiş"})
    imzalar_yaz(veri.yollar, imzalar)
    return sonuc


def ornek_klasoru():
    """Programla birlikte gelen dolu örnek dosyalar (exe'de paketin içinde, py'de Program\\Örnekler)."""
    taban = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(taban, "Ornekler")


@otomatik
def ornekleri_yukle(veri):
    """Örnek dosyaları kütüphaneye bir kez ekler. Kullanıcı sonradan silerse tekrar eklenmez.
    Dönüş: eklenen örnek sayısı."""
    klasor = ornek_klasoru()
    if not os.path.isdir(klasor):
        return 0
    yuklenen = set(filter(None, veri.ayar("ornekler_yuklendi", "").split("|")))
    eklenen = 0
    for ad in sorted(os.listdir(klasor)):
        yol = os.path.join(klasor, ad)
        if ad in yuklenen or not os.path.isfile(yol) or ad.startswith(("~", ".")):
            continue
        form_ad = os.path.splitext(ad)[0]
        if not veri.tek("SELECT id FROM formlar WHERE ad=? AND kaynak='Örnek'", (form_ad,)):
            m = re.search(r"\b([BS]\.[A-ZÇĞİÖŞÜ]{1,2}\.(?:[A-ZÇĞİÖŞÜ]\.)?\d+\.[abc])\b", ad)
            fid = form_yukle(veri, yol, form_ad)
            veri.calistir("UPDATE formlar SET kaynak='Örnek', kod=? WHERE id=?",
                          (m.group(1) if m else ornek_kodu(form_ad), fid))
            eklenen += 1
        yuklenen.add(ad)
    veri.ayar_yaz("ornekler_yuklendi", "|".join(sorted(yuklenen)))
    return eklenen


def ornek_kodu(ad):
    a = katla(ad)
    if "riba" in a and "sinifsonuc" in a:
        return "S.Ç.13.a"
    if "riba" in a and "okulsonuc" in a:
        return "S.Ç.14.a"
    return ""


def form_yukle(veri, kaynak_yol, ad=None, kod=""):
    """Kullanıcının seçtiği dosyayı kütüphaneye kopyalar."""
    uz = os.path.splitext(kaynak_yol)[1].lower()
    ad = (ad or os.path.splitext(os.path.basename(kaynak_yol))[0]).strip()
    dosya = _benzersiz_ad(veri.yollar.formlar, dosya_adi_temizle(ad) + uz)
    shutil.copy2(kaynak_yol, os.path.join(veri.yollar.formlar, dosya))
    return veri.calistir("""INSERT INTO formlar (ad, kod, dosya, tur, kaynak, eklenme)
                            VALUES (?,?,?,?,'Kullanıcı',?)""", (ad, kod, dosya, uz.strip("."), simdi_iso())).lastrowid


def form_dosyasini_degistir(veri, fid, kaynak_yol):
    """Formun dosyasını yeni bir dosyayla değiştirir (eskisi arşive gider)."""
    f = veri.form(fid)
    eski_yol = veri.form_dosya_yolu(f)
    if eski_yol and os.path.exists(eski_yol):
        arsiv = _benzersiz_ad(veri.yollar.silinenler, "%s (eski sürüm %s)%s" % (
            os.path.splitext(f["dosya"])[0], datetime.date.today().isoformat(), os.path.splitext(f["dosya"])[1]))
        shutil.move(eski_yol, os.path.join(veri.yollar.silinenler, arsiv))
    uz = os.path.splitext(kaynak_yol)[1].lower()
    dosya = _benzersiz_ad(veri.yollar.formlar, dosya_adi_temizle(f["ad"]) + uz)
    shutil.copy2(kaynak_yol, os.path.join(veri.yollar.formlar, dosya))
    veri.calistir("UPDATE formlar SET dosya=?, tur=?, guncellenme=? WHERE id=?", (dosya, uz.strip("."), simdi_iso(), fid))


def form_sil(veri, fid):
    """Form hemen yok edilmez; Silinen Formlar klasörüne taşınır, geri alınabilir."""
    f = veri.form(fid)
    yol = veri.form_dosya_yolu(f)
    yeni = f.get("dosya") or ""
    if yol and os.path.exists(yol):
        yeni = _benzersiz_ad(veri.yollar.silinenler, f["dosya"])
        shutil.move(yol, os.path.join(veri.yollar.silinenler, yeni))
    veri.calistir("UPDATE formlar SET silindi=1, silinme=?, dosya=? WHERE id=?", (simdi_iso(), yeni, fid))


def form_geri_al(veri, fid):
    f = veri.form(fid)
    yol = veri.form_dosya_yolu(f)
    yeni = f.get("dosya") or ""
    if yol and os.path.exists(yol):
        yeni = _benzersiz_ad(veri.yollar.formlar, f["dosya"])
        shutil.move(yol, os.path.join(veri.yollar.formlar, yeni))
    veri.calistir("UPDATE formlar SET silindi=0, silinme=NULL, dosya=? WHERE id=?", (yeni, fid))


def form_kalici_sil(veri, fid):
    f = veri.form(fid)
    yol = veri.form_dosya_yolu(f)
    if yol and os.path.exists(yol):
        os.remove(yol)
    veri.calistir("DELETE FROM formlar WHERE id=?", (fid,))


# ================================================================
# YAZDIRMA (PDF'e şube başlığı basma, kopya birleştirme)
# ================================================================
def _font_kaydet():
    """Türkçe karakterler için Windows yazı tipi (Arial), yoksa DejaVu."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "OFT" in pdfmetrics.getRegisteredFontNames():
        return "OFT", "OFT-B"
    adaylar = [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ]
    for normal, kalin in adaylar:
        if os.path.exists(normal):
            pdfmetrics.registerFont(TTFont("OFT", normal))
            pdfmetrics.registerFont(TTFont("OFT-B", kalin if os.path.exists(kalin) else normal))
            return "OFT", "OFT-B"
    return "Helvetica", "Helvetica-Bold"


def _baslik_katmani(metin, genislik, yukseklik):
    import io
    from reportlab.pdfgen import canvas
    font, kalin = _font_kaydet()
    tampon = io.BytesIO()
    c = canvas.Canvas(tampon, pagesize=(genislik, yukseklik))
    c.setFont(kalin, 10)
    c.setFillColorRGB(1, 1, 1)
    w = c.stringWidth(metin, kalin, 10)
    c.rect(genislik - w - 34, yukseklik - 24, w + 16, 15, stroke=0, fill=1)
    c.setFillColorRGB(0, 0, 0)
    c.drawRightString(genislik - 26, yukseklik - 20, metin)
    c.save()
    tampon.seek(0)
    from pypdf import PdfReader
    return PdfReader(tampon).pages[0]


def pdf_coklu_hazirla(kaynak_pdf, basliklar, kopya=1, hedef=None):
    """Kaynak PDF'i her başlık için (ör. '5/A - Ayşe Yılmaz') bir kez, başlığı sağ üste basarak çoğaltır.
    basliklar boşsa yalnızca kopya sayısı kadar çoğaltır."""
    from pypdf import PdfReader, PdfWriter
    yazici = PdfWriter()
    for baslik in (basliklar or [None]):
        for _ in range(max(1, kopya)):
            # Her kopya için dosya yeniden okunur; başlık yalnız o kopyanın sayfalarına basılır
            for yeni in PdfReader(kaynak_pdf).pages:
                if baslik:
                    g, y = float(yeni.mediabox.width), float(yeni.mediabox.height)
                    yeni.merge_page(_baslik_katmani(baslik, g, y))
                yazici.add_page(yeni)
    if hedef is None:
        hedef = os.path.join(YOLLAR.ciktilar, "Yazdırılacak - %s.pdf" % okunur_tarih())
    with open(hedef, "wb") as f:
        yazici.write(f)
    return hedef


def yazdir(yol, kopya=1, basliklar=None):
    """Dosyayı varsayılan yazıcıya gönderir. Dönüş: (yazdırıldı mı, açıklama, açılan dosya)."""
    uz = os.path.splitext(yol)[1].lower()
    hedef = yol
    if uz == ".pdf" and (kopya > 1 or basliklar):
        hedef = pdf_coklu_hazirla(yol, basliklar, kopya)
        kopya = 1
    try:
        for _ in range(max(1, kopya)):
            dosyayi_ac(hedef, "print")
            time.sleep(1.5)
        return True, "Yazıcıya gönderildi.", hedef
    except Exception as e:
        log_yaz("Doğrudan yazdırılamadı (%s): %s" % (hedef, e), "UYARI")
        try:
            dosyayi_ac(hedef)
        except Exception:
            pass
        return False, ("Bu bilgisayarda dosya doğrudan yazıcıya gönderilemedi. Dosya açıldı; "
                       "açılan pencerede yazdırma komutunu (Ctrl+P) kullanın."), hedef


# ================================================================
# RİSK HARİTASI
# ================================================================
# ÖRGM şablonundaki 36 risk alanı (sırası korunur; RiskHaritasiKontrol programıyla aynı)
RISK_ALANLARI = [
    "Anne en fazla ilkokul mezunu", "Baba en fazla ilkokul mezunu", "Tek çocuk olan",
    "5 ve üstü kardeşi olan", "Anne ve babası ayrı yaşayan", "Anne ve babası boşanmış olan",
    "Yalnızca annesi ile yaşayan", "Yalnızca babası ile yaşayan", "Annesi hayatta olmayan",
    "Babası hayatta olmayan", "Anne ve babası hayatta olmayan", "Şehit Çocuğu",
    "Yalnızca büyükanne/büyükbabasıyla yaşayan", "Yalnızca diğer akrabalarıyla yaşayan",
    "Koruyucu aile gözetiminde olan", "Sevgi Evlerinde kalan", "Sosyal Hizmetler Çocuk Esirgeme Kurumunda kalan",
    "Ailesinde süreğen hastalığı olan", "Ailesinde ruhsal hastalığı olan",
    "Ailesinde Bağımlı Bireyler Bulunan (alkol/madde)", "Ailesinde cezai hükmü bulunan",
    "Ailesi mevsimlik işçi olan", "Aile içi şiddete maruz kalan", "Özel Yetenekli tanısı olan",
    "Yetersizlik alanında özel eğitim raporu olan", "Süreğen hastalığı olan", "Ruhsal hastalığı olan",
    "Danışmanlık Tedbir Kararı Olan", "Eğitim Tedbir Kararı Olan", "Maddi Sıkıntı Yaşayan",
    "Sürekli Devamsız olan", "Bir işte çalışan", "Akademik Başarısı Düşük",
    "Riskli akran grubuna dahil olan", "Okulda bulunan yabancı uyruklu öğrenci sayısı", "Diğer",
]


def egitim_yili(z=None):
    z = z or datetime.date.today()
    bas = z.year if z.month >= 9 else z.year - 1
    return "%d-%d" % (bas, bas + 1)


def risk_degeri_kontrol(metin, mevcut):
    """Girilen değeri kontrol eder. Dönüş: (sayı ya da None, hata metni)."""
    s = str(metin or "").strip()
    if s == "":
        return 0, ""
    if not re.fullmatch(r"\d+", s):
        return None, "Sadece sayı yazılabilir (%s yazıldı)." % s
    n = int(s)
    if mevcut and n > mevcut:
        return None, "%d girildi, şube mevcudu %d. Sayı mevcuttan büyük olamaz." % (n, mevcut)
    return n, ""


def sinif_risk_formu_pdf(veri, toplama, subeler, hedef):
    """Her şube için yazdırılabilir, numaralı sınıf risk haritası formu (kâğıtla doldurulur)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    font, kalin = _font_kaydet()
    c = canvas.Canvas(hedef, pagesize=A4)
    g, y = A4
    okul = veri.ayar("okul_adi", "")
    for s in subeler:
        c.setFont(kalin, 13)
        c.drawCentredString(g / 2, y - 40, "%s EĞİTİM ÖĞRETİM YILI SINIF RİSK HARİTASI" % egitim_yili())
        c.setFont(font, 10)
        c.drawString(40, y - 65, "Okul: %s" % okul)
        c.drawString(40, y - 80, "Sınıf/Şube: %s" % s["ad"])
        c.drawString(250, y - 80, "Sınıf öğretmeni: %s" % (s.get("ogretmen") or "........................"))
        c.drawString(40, y - 95, "Şube mevcudu: %s" % (s.get("mevcut") if s.get("mevcut") else "........"))
        if toplama.get("son_tarih"):
            c.drawString(250, y - 95, "Son teslim tarihi: %s" % okunur_tarih(toplama["son_tarih"], saatli=False))
        c.setFont(font, 8.5)
        c.drawString(40, y - 112, "Her risk alanının karşısındaki kutuya o durumdaki öğrenci SAYISINI yazınız. "
                                  "Öğrenci yoksa 0 yazınız. İşaret (X, ✓) koymayınız.")
        ust = y - 130
        satir_h = 17.5
        c.setFont(font, 9.5)
        for i, alan in enumerate(RISK_ALANLARI):
            yy = ust - i * satir_h
            if i % 2 == 0:
                c.setFillColorRGB(0.95, 0.95, 0.95)
                c.rect(38, yy - 5, g - 76, satir_h, stroke=0, fill=1)
                c.setFillColorRGB(0, 0, 0)
            c.drawRightString(62, yy, "%d." % (i + 1))
            c.drawString(68, yy, alan)
            c.rect(g - 110, yy - 4, 60, 14, stroke=1, fill=0)
        son = ust - len(RISK_ALANLARI) * satir_h - 10
        c.setFont(font, 9)
        c.drawString(40, son - 10, "Sınıf öğretmeninin adı soyadı ve imzası: ..........................................")
        c.drawString(40, son - 26, "Tarih: ....../....../.........")
        c.setFont(font, 7)
        c.drawString(40, 25, "S.İ.4.a - Bu form %s programıyla hazırlanmıştır." % PROGRAM_ADI)
        c.showPage()
    c.save()
    return hedef


def okul_risk_haritasi_xlsx(veri, toplama, hedef):
    """ÖRGM okul risk haritası (S.İ.2.a) düzeninde sonuç dosyası; RiskHaritasiKontrol programı doğrudan okur."""
    import openpyxl
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "OKUL RİSK HARİTASI"
    ince = Side(style="thin", color="000000")
    kenar = Border(left=ince, right=ince, top=ince, bottom=ince)
    kalin = Font(bold=True)
    ws["C1"] = "%s EĞİTİM ÖĞRETİM YILI OKUL RİSK HARİTASI" % egitim_yili()
    ws["C1"].font = Font(bold=True, size=13)
    meta = [("OKUL ADI", veri.ayar("okul_adi", "")), ("İLÇESİ", veri.ayar("ilce", "")),
            ("TOPLAM ÖĞRENCİ SAYISI", _int_ya_da_bos(veri.ayar("toplam_ogrenci"))),
            ("TOPLAM ÖĞRETMEN SAYISI", _int_ya_da_bos(veri.ayar("toplam_ogretmen")))]
    for i, (etiket, deger) in enumerate(meta, start=2):
        # Etiket C:I, değer J:R hücrelerinde birleştirilir (ÖRGM şablonundaki gibi). Böylece etiket tam görünür ve
        # etiketten sağa geçince doğrudan değere gelinir; arada boş hücre kalmaz.
        e = ws.cell(i, 3, etiket)
        e.font = kalin
        e.alignment = Alignment(vertical="center")
        ws.merge_cells(start_row=i, start_column=3, end_row=i, end_column=9)
        d = ws.cell(i, 10, deger)
        d.font = Font(bold=True, size=12)
        d.alignment = Alignment(horizontal="left", vertical="center")
        ws.merge_cells(start_row=i, start_column=10, end_row=i, end_column=18)
        for j in range(3, 19):
            ws.cell(i, j).border = kenar
    bas = 8
    basliklar = ["Sıra No", "Sınıf/Şube"] + RISK_ALANLARI
    for j, b in enumerate(basliklar, start=3):
        h = ws.cell(bas, j, b)
        h.font = kalin
        h.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center",
                                text_rotation=90 if j > 4 else 0)
        h.border = kenar
        h.fill = PatternFill("solid", fgColor="FCE4D6")
    ws.row_dimensions[bas].height = 190
    satirlar = veri.teslim_listesi(toplama["id"])
    toplam = [0] * len(RISK_ALANLARI)
    r = bas + 1
    eksik = []
    for n, t in enumerate(satirlar, 1):
        degerler = veri.risk_verisi(toplama["id"], t["sube_id"])
        ws.cell(r, 3, n).border = kenar
        ws.cell(r, 4, t["sube"]).border = kenar
        if degerler is None:
            eksik.append(t["sube"])
        for i in range(len(RISK_ALANLARI)):
            d = (degerler or [None] * len(RISK_ALANLARI))[i]
            h = ws.cell(r, 5 + i, d if d else None)
            h.border = kenar
            h.alignment = Alignment(horizontal="center")
            toplam[i] += d or 0
        r += 1
    ws.cell(r, 3, "TOPLAM").font = kalin
    ws.cell(r, 3).border = kenar
    ws.cell(r, 4).border = kenar
    for i, t in enumerate(toplam):
        h = ws.cell(r, 5 + i, t)
        h.font = kalin
        h.border = kenar
        h.alignment = Alignment(horizontal="center")
    ws.cell(r + 2, 1, "ÖZEL EĞİTİM VE REHBERLİK HİZMETLERİ GENEL MÜDÜRLÜĞÜ").font = Font(size=8)
    ws.cell(r + 3, 1, "S.İ.2.a").font = Font(size=8)
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 2
    ws.column_dimensions["C"].width = 8
    ws.column_dimensions["D"].width = 12
    for i in range(len(RISK_ALANLARI)):
        ws.column_dimensions[get_column_letter(5 + i)].width = 6
    ws.freeze_panes = ws.cell(bas + 1, 5)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(hedef)
    return hedef, eksik


def _int_ya_da_bos(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


OFT_SAYFA = "_OFT"


def sube_excel_sablonu(veri, toplama, sube, hedef):
    """Bilgisayarda doldurmak isteyen öğretmen için kilitli, kurallı sınıf risk haritası Excel'i.
    Gizli _OFT sayfası dosyanın hangi toplamaya ve şubeye ait olduğunu taşır (dosya adı değişse de tanınır)."""
    import openpyxl
    from openpyxl.styles import Font, Alignment, Protection, PatternFill, Border, Side
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sınıf Risk Haritası"
    ince = Side(style="thin")
    kenar = Border(left=ince, right=ince, top=ince, bottom=ince)
    ws["A1"] = "%s EĞİTİM ÖĞRETİM YILI SINIF RİSK HARİTASI" % egitim_yili()
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "Okul: %s" % veri.ayar("okul_adi", "")
    ws["A3"] = "Sınıf/Şube: %s     Sınıf öğretmeni: %s     Mevcut: %s" % (
        sube["ad"], sube.get("ogretmen") or "", sube.get("mevcut") or "")
    ws["A4"] = "Sarı kutulara yalnızca öğrenci SAYISI yazınız. Öğrenci yoksa boş bırakabilir ya da 0 yazabilirsiniz."
    ws["A4"].font = Font(italic=True, color="C00000")
    ws["A6"], ws["B6"], ws["C6"] = "No", "Risk alanı", "Öğrenci sayısı"
    for h in ws[6]:
        h.font = Font(bold=True)
        h.border = kenar
    dv = DataValidation(type="whole", operator="between", formula1="0",
                        formula2=str(sube.get("mevcut") or 2000), allow_blank=True,
                        showErrorMessage=True, errorTitle="Hatalı değer",
                        error="Yalnızca 0 ile %s arasında tam sayı yazabilirsiniz." % (sube.get("mevcut") or "mevcut"))
    ws.add_data_validation(dv)
    sari = PatternFill("solid", fgColor="FFF2CC")
    for i, alan in enumerate(RISK_ALANLARI):
        r = 7 + i
        ws.cell(r, 1, i + 1).border = kenar
        ws.cell(r, 2, alan).border = kenar
        h = ws.cell(r, 3)
        h.border = kenar
        h.fill = sari
        h.alignment = Alignment(horizontal="center")
        h.protection = Protection(locked=False)
        dv.add(h)
    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 52
    ws.column_dimensions["C"].width = 16
    ws.protection.sheet = True
    ws.protection.password = "oft"
    gizli = wb.create_sheet(OFT_SAYFA)
    gizli["A1"], gizli["B1"] = "toplama", toplama["id"]
    gizli["A2"], gizli["B2"] = "sube", sube["id"]
    gizli["A3"], gizli["B3"] = "sube_adi", sube["ad"]
    gizli["A4"], gizli["B4"] = "form", "risk_sinif"
    gizli.sheet_state = "veryHidden"
    wb.save(hedef)
    return hedef


def sube_excel_oku(yol):
    """Programın ürettiği şube Excel'ini okur. Dönüş: dict(toplama, sube, degerler, hatalar) ya da None."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(yol, data_only=True)
    except Exception:
        return None
    try:
        if OFT_SAYFA not in wb.sheetnames:
            return None
        g = wb[OFT_SAYFA]
        bilgi = {g.cell(i, 1).value: g.cell(i, 2).value for i in range(1, 6)}
        ws = wb.worksheets[0]
        degerler, hatalar = [], []
        for i, alan in enumerate(RISK_ALANLARI):
            v = ws.cell(7 + i, 3).value
            if v in (None, ""):
                degerler.append(0)
            elif isinstance(v, (int, float)) and float(v).is_integer() and v >= 0:
                degerler.append(int(v))
            else:
                degerler.append(0)
                hatalar.append("%d. %s: '%s' sayı değil" % (i + 1, alan, v))
        return {"toplama": int(bilgi.get("toplama") or 0), "sube": int(bilgi.get("sube") or 0),
                "sube_adi": bilgi.get("sube_adi"), "degerler": degerler, "hatalar": hatalar}
    finally:
        wb.close()


def yeni_dosyalar(klasor, sonra_ts, uzantilar=DESTEKLENEN_UZANTILAR):
    """Klasörde belirtilen zamandan sonra gelen dosyalar (en yeni başta)."""
    if not klasor or not os.path.isdir(klasor):
        return []
    liste = []
    for a in os.listdir(klasor):
        tam = os.path.join(klasor, a)
        if os.path.isfile(tam) and a.lower().endswith(uzantilar) and not a.startswith("~$"):
            m = os.path.getmtime(tam)
            if m >= sonra_ts:
                liste.append({"ad": a, "yol": tam, "zaman": m})
    return sorted(liste, key=lambda x: -x["zaman"])


def indirilenler_klasoru():
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                return winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


# ================================================================
# WHATSAPP GÖNDERİMİ (RAM Toplu Gönderim programının yöntemi)
# ================================================================
PANO_ISARETI = "__OFT_PANO_BOS__"
SABLON_ANAHTARLARI = {
    "{ad}": "Öğretmenin adı soyadı",
    "{sube}": "Şube",
    "{form}": "Formun adı",
    "{son_tarih}": "Son teslim tarihi",
    "{okul}": "Okulun adı",
    "{rehber}": "Rehber öğretmenin adı",
    "{aciklama}": "İşin açıklaması (yazdıysanız)",
}
VARSAYILAN_HATIRLATMA = ("Sayın {ad},\n{sube} şubesine ait \"{form}\" henüz rehberlik servisine ulaşmamıştır. "
                         "{son_tarih} tarihine kadar teslim etmenizi rica ederim.\n{aciklama}{rehber}\nRehber Öğretmen")
VARSAYILAN_FORM_MESAJI = ("Sayın {ad},\n{sube} şubesi için \"{form}\" ekte gönderilmiştir. Doldurup {son_tarih} "
                          "tarihine kadar rehberlik servisine teslim etmenizi rica ederim.\n{aciklama}{rehber}\n"
                          "Rehber Öğretmen")

# ================================================================
# İŞ TÜRLERİ (1.4.0): form toplamanın yanında plan/rapor toplama, etkinlik takibi ve diğer işler
# ================================================================
IS_TURLERI = {
    "Form toplama": {
        "aciklama": "Öğretmenlere bir form verilir, doldurulmuş hâli geri toplanır (RİBA, risk haritası vb.).",
        "tamam": "Teslim edildi", "bekliyor": "Bekliyor", "fiil": "teslim etti",
        "mesaj": VARSAYILAN_FORM_MESAJI, "hatirlatma": VARSAYILAN_HATIRLATMA},
    "Plan / rapor toplama": {
        "aciklama": "Sınıf öğretmenlerinin hazırladığı plan ya da raporlar toplanır "
                    "(sınıf rehberlik planı, dönem sonu ya da yıl sonu faaliyet raporu vb.).",
        "tamam": "Teslim edildi", "bekliyor": "Bekliyor", "fiil": "teslim etti",
        "mesaj": ("Sayın {ad},\n{sube} şubesinin \"{form}\" belgesini {son_tarih} tarihine kadar rehberlik "
                  "servisine teslim etmenizi rica ederim.\n{aciklama}{rehber}\nRehber Öğretmen"),
        "hatirlatma": ("Sayın {ad},\n{sube} şubesinin \"{form}\" belgesi henüz rehberlik servisine "
                       "ulaşmamıştır. {son_tarih} tarihine kadar teslim etmenizi rica ederim.\n{aciklama}{rehber}\n"
                       "Rehber Öğretmen")},
    "Etkinlik uygulama takibi": {
        "aciklama": "Bir rehberlik etkinliğinin şubelerde uygulanıp uygulanmadığı izlenir.",
        "tamam": "Uygulandı", "bekliyor": "Uygulanmadı", "fiil": "uyguladı",
        "mesaj": ("Sayın {ad},\n\"{form}\" etkinliğini {sube} şubesinde {son_tarih} tarihine kadar uygulayıp "
                  "rehberlik servisine bilgi vermenizi rica ederim.\n{aciklama}{rehber}\nRehber Öğretmen"),
        "hatirlatma": ("Sayın {ad},\n\"{form}\" etkinliğinin {sube} şubesinde uygulandığına dair bilgi henüz "
                       "rehberlik servisine ulaşmamıştır. {son_tarih} tarihine kadar uygulayıp bilgi vermenizi rica "
                       "ederim.\n{aciklama}{rehber}\nRehber Öğretmen")},
    "Diğer iş": {
        "aciklama": "Sınıf öğretmenlerinden beklenen başka bir iş (bilgi, liste, belge vb.).",
        "tamam": "Tamamlandı", "bekliyor": "Bekliyor", "fiil": "tamamladı",
        "mesaj": ("Sayın {ad},\n{sube} şubesi için \"{form}\" işini {son_tarih} tarihine kadar tamamlayıp "
                  "rehberlik servisine bilgi vermenizi rica ederim.\n{aciklama}{rehber}\nRehber Öğretmen"),
        "hatirlatma": ("Sayın {ad},\n{sube} şubesi için \"{form}\" işi henüz tamamlanmamış görünüyor. "
                       "{son_tarih} tarihine kadar tamamlayıp bilgi vermenizi rica ederim.\n{aciklama}{rehber}\n"
                       "Rehber Öğretmen")},
}


def is_turu(t):
    """Toplama kaydının iş türü bilgileri."""
    return IS_TURLERI.get((t or {}).get("tur") or "Form toplama", IS_TURLERI["Form toplama"])


# Yeni iş penceresindeki hazır işler: (ad, tür, kütüphanede aranacak form adı parçası ya da veri_turu, açıklama)
HAZIR_ISLER = [
    ("Sınıf Rehberlik Planı", "Plan / rapor toplama", "Sınıf Rehberlik Programı",
     "Sınıf öğretmenlerinin yıllık sınıf rehberlik planları."),
    ("1. Dönem Sonu Sınıf Rehberlik Faaliyet Raporu", "Plan / rapor toplama", "",
     "Birinci dönemde sınıfta yapılan rehberlik çalışmalarının raporu."),
    ("Yıl Sonu Sınıf Rehberlik Faaliyet Raporu", "Plan / rapor toplama", "",
     "Yıl boyunca sınıfta yapılan rehberlik çalışmalarının raporu."),
    ("Sınıf Risk Haritası", "Form toplama", "risk_program", "Şubelerin risk haritası bilgileri (veri girişli)."),
    ("Sınıf Rehberlik Etkinliği", "Etkinlik uygulama takibi", "",
     "Etkinliğin adını işin adına yazın; şubelerde uygulanıp uygulanmadığını izleyin."),
]


def is_mesaj_alanlari(t):
    """Gönderim pencereleri için alanlar: form, son_tarih, aciklama."""
    aciklama = ((t or {}).get("aciklama") or "").strip()
    form_mu = ((t or {}).get("tur") or "Form toplama") == "Form toplama" and t.get("form_id")
    return {"form": (t.get("form_adi") if form_mu else "") or t["ad"],
            "son_tarih": okunur_tarih(t["son_tarih"], saatli=False) if t.get("son_tarih") else "",
            "aciklama": (aciklama + "\n") if aciklama else ""}


def mesaj_olustur(sablon, alanlar):
    m = sablon
    for k, v in alanlar.items():
        m = m.replace("{%s}" % k, str(v or ""))
    return m.strip()


def masaustu_klasoru():
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                return winreg.QueryValueEx(k, "Desktop")[0]
        except Exception:
            pass
    d = os.path.join(os.path.expanduser("~"), "Desktop")
    return d if os.path.isdir(d) else os.path.expanduser("~")


def eposta_gecerli_mi(adres):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", str(adres or "").strip()))


def outlook_taslak(alici, konu, govde, ekler):
    """Outlook'ta ekli e-posta hazırlar ve gösterir (göndermez; kullanıcı kontrol edip Gönder'e basar).
    Dönüş: (başarılı mı, açıklama)."""
    if not sys.platform.startswith("win"):
        return False, "Outlook yalnız Windows'ta kullanılabilir"
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        outlook = win32com.client.Dispatch("Outlook.Application")
        posta = outlook.CreateItem(0)
        posta.To = "; ".join(alici) if isinstance(alici, (list, tuple)) else alici
        posta.Subject = konu
        posta.Body = govde
        for d in ekler:
            posta.Attachments.Add(os.path.abspath(d))
        posta.Display()
        return True, ""
    except Exception as e:
        log_yaz("Outlook e-postası hazırlanamadı: %s" % e, "UYARI")
        return False, "Outlook bulunamadı ya da açılamadı"


# --- E-posta alıcıları (kişi ya da kurum adres defteri)
ALICI_TURLERI = ("Kurum", "Kişi")


# --- Program yöneticisi ve hata bildirimi
# İletişim bilgileri değişirse GitHub'daki guncel_veri.json ("yonetici") ile exe değiştirmeden güncellenir.
YONETICI = {
    "ad": "", "gorev": "", "eposta": "", "kurum_eposta": "", "telefon": ""}
YONETICI_ALANLARI = [("ad", "Adı soyadı"), ("gorev", "Görevi ve kurumu"),
                     ("eposta", "E-posta (hata raporları buraya gider)"), ("kurum_eposta", "Kurum e-postası"),
                     ("telefon", "Telefon ve WhatsApp")]


def yonetici_dosyasi():
    """Program yöneticisinin iletişim bilgileri: Program klasöründeki (exe'de gömülü) yonetici.json."""
    kok = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(kok, "yonetici.json")


def yonetici_yukle():
    try:
        with open(yonetici_dosyasi(), encoding="utf-8") as f:
            d = json.load(f)
        for k in YONETICI:
            if str(d.get(k) or "").strip():
                YONETICI[k] = str(d[k]).strip()
    except (OSError, ValueError):
        pass


def yonetici_kaydet(degerler):
    d = {k: str(degerler.get(k) or "").strip() for k in YONETICI}
    with open(yonetici_dosyasi(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    YONETICI.update(d)


yonetici_yukle()


def yonetici_bilgisi():
    y = YONETICI
    if not (y["eposta"] or y["telefon"]):
        return "Program yöneticisinin iletişim bilgileri henüz girilmedi."
    satirlar = ["Program yöneticisi: %s" % (y["ad"] or "-")]
    if y["gorev"]:
        satirlar.append(y["gorev"])
    for k, ad in (("eposta", "E-posta"), ("kurum_eposta", "Kurum e-postası"), ("telefon", "Telefon ve WhatsApp")):
        if y[k]:
            satirlar.append("%s: %s" % (ad, y[k]))
    return "\n".join(satirlar)


def hata_raporu_olustur(veri, aciklama, log_ekle=True, satir=400):
    """Programın sürümü, bilgisayar bilgisi, kullanıcının açıklaması ve hata kaydının son satırlarından
    oluşan bir metin dosyası hazırlar (Çıktılar klasörüne). Dönüş: dosya yolu."""
    import platform
    okul = veri.ayar("okul_adi") if veri else ""
    rehber = veri.ayar("rehber_adi") if veri else ""
    parcalar = [
        "%s - HATA BİLDİRİMİ" % PROGRAM_ADI,
        "Tarih: %s" % datetime.datetime.now().strftime("%d.%m.%Y %H:%M"),
        "Program sürümü: %s (%s)" % (SURUM, "exe" if getattr(sys, "frozen", False) else "py"),
        "Bilgisayar: %s %s" % (platform.system(), platform.version()),
        "Okul: %s" % (okul or "-"),
        "Gönderen: %s" % (rehber or "-"),
        "",
        "KULLANICININ AÇIKLAMASI:",
        aciklama.strip() or "(yazılmadı)",
    ]
    if log_ekle:
        parcalar += ["", "HATA KAYDI (son %d satır):" % satir]
        try:
            with open(YOLLAR.log, encoding="utf-8", errors="replace") as f:
                parcalar.append("".join(f.readlines()[-satir:]))
        except OSError:
            parcalar.append("(Hata kaydı bulunamadı)")
    hedef_klasor = YOLLAR.ciktilar
    os.makedirs(hedef_klasor, exist_ok=True)
    yol = os.path.join(hedef_klasor, dosya_adi_temizle("Hata Raporu %s.txt" % datetime.datetime.now().strftime("%Y-%m-%d %H.%M")))
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(parcalar))
    return yol


# --- E-postayı açma yolları: Outlook (dosya ekli) ya da tarayıcıdaki e-posta / varsayılan e-posta programı
EPOSTA_YOLLARI = [
    ("outlook", "Outlook (bilgisayarda kurulu; dosya kendiliğinden eklenir)"),
    ("gmail", "Gmail (tarayıcıda)"),
    ("yahoo", "Yahoo Mail (tarayıcıda)"),
    ("outlookcom", "Hotmail / Outlook.com (tarayıcıda)"),
    ("diger", "Diğer e-posta programı ya da site"),
]
EPOSTA_YOLU_ADI = {"gmail": "Gmail", "yahoo": "Yahoo Mail", "outlookcom": "Outlook.com", "diger": "e-posta programı",
                   "outlook": "Outlook"}


def _kayit_var_mi(yol):
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, yol):
            return True
    except OSError:
        return False


def outlook_kurulu_mu():
    return _kayit_var_mi("Outlook.Application")


def varsayilan_eposta_programi_var_mi():
    """Bilgisayarda 'mailto:' bağlantılarını açan bir e-posta programı tanımlı mı?"""
    return _kayit_var_mi(r"mailto\shell\open\command")


def eposta_baglantisi(yol, alicilar, konu, govde):
    """Seçilen yol için alıcı, konu ve metni hazır yeni e-posta bağlantısı."""
    from urllib.parse import quote
    q = lambda m: quote(m or "", safe="")
    if yol == "gmail":
        return "https://mail.google.com/mail/?view=cm&fs=1&to=%s&su=%s&body=%s" % (
            q(",".join(alicilar)), q(konu), q(govde))
    if yol == "yahoo":
        return "https://compose.mail.yahoo.com/?to=%s&subject=%s&body=%s" % (q(",".join(alicilar)), q(konu), q(govde))
    if yol == "outlookcom":
        return "https://outlook.live.com/mail/0/deeplink/compose?to=%s&subject=%s&body=%s" % (
            q(",".join(alicilar)), q(konu), q(govde))
    return "mailto:%s?subject=%s&body=%s" % (",".join(alicilar), q(konu), q(govde))


def eposta_ac(yol, alicilar, konu, govde):
    """Tarayıcıdaki e-postayı ya da varsayılan e-posta programını açar. Dönüş: açıldı mı."""
    try:
        if yol == "diger":
            if sys.platform.startswith("win") and not varsayilan_eposta_programi_var_mi():
                return False
            adres = eposta_baglantisi("diger", alicilar, konu, govde)
            if sys.platform.startswith("win"):
                os.startfile(adres)
                return True
        import webbrowser
        return bool(webbrowser.open(eposta_baglantisi(yol, alicilar, konu, govde)))
    except Exception as e:
        log_yaz("E-posta açılamadı (%s): %s" % (yol, e), "UYARI")
        return False


# Programa gömülü RAM adresi: öğretmen hiçbir şey yazmadan kendi e-postasından RAM'e gönderebilir.
# Adres değişirse GitHub'daki guncel_veri.json ile (exe değiştirmeden) güncellenir.
RAM_ADI = "Çubuk Rehberlik ve Araştırma Merkezi"
RAM_EPOSTA = "888939@meb.k12.tr"


def ram_eposta(veri):
    """Okul Bilgileri'nde yazılı adres; yazılmamışsa programa gömülü RAM adresi."""
    return (veri.ayar("ram_eposta") or "").strip() or RAM_EPOSTA


def eposta_alicilari(veri):
    """Kayıtlı e-posta alıcıları. RAM her zaman listenin başındadır.
    Her biri: {"ad", "adres", "tur", "ram": bool}."""
    liste = []
    ram = ram_eposta(veri)
    liste.append({"ad": RAM_ADI if ram.lower() == RAM_EPOSTA.lower() else "RAM", "adres": ram,
                  "tur": "Kurum", "ram": True})
    try:
        kayitli = json.loads(veri.ayar("eposta_alicilari") or "[]")
    except ValueError:
        kayitli = []
    for a in kayitli:
        adres = str(a.get("adres", "")).strip()
        if adres and not any(x["adres"].lower() == adres.lower() for x in liste):
            liste.append({"ad": str(a.get("ad", "")).strip() or adres, "adres": adres,
                          "tur": a.get("tur") if a.get("tur") in ALICI_TURLERI else "Kurum", "ram": False})
    return liste


def _alicilari_yaz(veri, liste):
    veri.ayar_yaz("eposta_alicilari", json.dumps(
        [{"ad": a["ad"], "adres": a["adres"], "tur": a["tur"]} for a in liste if not a.get("ram")],
        ensure_ascii=False))


def eposta_alicisi_ekle(veri, ad, adres, tur="Kurum"):
    """Yeni alıcı ekler (aynı adres varsa adını ve türünü günceller). Dönüş: eklenen kayıt."""
    adres = str(adres or "").strip()
    if not eposta_gecerli_mi(adres):
        raise ValueError("E-posta adresi hatalı görünüyor: %s" % adres)
    ad = str(ad or "").strip() or adres
    tur = tur if tur in ALICI_TURLERI else "Kurum"
    liste = [a for a in eposta_alicilari(veri) if not a.get("ram")]
    for a in liste:
        if a["adres"].lower() == adres.lower():
            a.update(ad=ad, tur=tur)
            break
    else:
        liste.append({"ad": ad, "adres": adres, "tur": tur})
    _alicilari_yaz(veri, liste)
    return {"ad": ad, "adres": adres, "tur": tur, "ram": False}


def eposta_alicisi_sil(veri, adres):
    liste = [a for a in eposta_alicilari(veri)
             if not a.get("ram") and a["adres"].lower() != str(adres).strip().lower()]
    _alicilari_yaz(veri, liste)


def masaustu_kisayolu_olustur():
    """Programın masaüstü kısayolunu oluşturur (yalnız exe olarak çalışırken)."""
    if not (sys.platform.startswith("win") and getattr(sys, "frozen", False)):
        return False
    hedef = sys.executable
    komut = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
             "[Environment]::GetFolderPath('Desktop')+'\\Rehberlik İş Takip.lnk');"
             "$s.TargetPath='%s';$s.WorkingDirectory='%s';$s.Save()"
             % (hedef.replace("'", "''"), os.path.dirname(hedef).replace("'", "''")))
    s = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, timeout=20,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return s.returncode == 0


def whatsapp_kurulu_mu():
    """WhatsApp masaüstü uygulaması 'whatsapp://' bağlantılarını açabiliyor mu?"""
    if not sys.platform.startswith("win"):
        return True
    try:
        import winreg
        for kok in (winreg.HKEY_CLASSES_ROOT, winreg.HKEY_CURRENT_USER):
            yol = "whatsapp" if kok == winreg.HKEY_CLASSES_ROOT else r"Software\Classes\whatsapp"
            try:
                with winreg.OpenKey(kok, yol):
                    return True
            except OSError:
                continue
    except Exception:
        return True
    return False


def _pyautogui():
    import pyautogui
    pyautogui.FAILSAFE = True
    return pyautogui


def whatsapp_penceresi_bul(zaman_asimi=15):
    try:
        import win32gui
        import win32con
        import win32process
    except Exception:
        return None
    benim_pid = os.getpid()
    bitis = time.time() + zaman_asimi
    while time.time() < bitis:
        bulunan = []

        def _cb(hwnd, _):
            try:
                if (win32gui.IsWindowVisible(hwnd) and "whatsapp" in win32gui.GetWindowText(hwnd).lower()
                        and win32process.GetWindowThreadProcessId(hwnd)[1] != benim_pid):
                    bulunan.append(hwnd)
            except Exception:
                pass
            return True
        try:
            win32gui.EnumWindows(_cb, None)
        except Exception:
            pass
        try:
            on = win32gui.GetForegroundWindow()
        except Exception:
            on = None
        if on in bulunan:
            return on
        for hwnd in bulunan:
            try:
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                time.sleep(0.3)
                return hwnd
            except Exception:
                continue
        time.sleep(0.5)
    return None


def _yazi_kutusu_adaylari(hwnd):
    pg = _pyautogui()
    try:
        import win32gui
        sol, ust, sag, alt = win32gui.GetWindowRect(hwnd)
    except Exception:
        w, h = pg.size()
        sol, ust, sag, alt = 0, 0, w, h - 40
    genislik = sag - sol
    if genislik < 200 or alt - ust < 200:
        return []
    return [(sol + int(genislik * fx), alt - dy) for dy in (45, 30, 60, 80, 100) for fx in (0.70, 0.85, 0.55)]


def _sade(metin):
    return "".join(ch for ch in str(metin or "") if not ch.isspace() and ch not in "*_~`")


def _yazi_kutusu_durumu(mesaj, nokta=None):
    """Odaktaki alanın içeriğini panoya kopyalayıp inceler: 'bos' | 'mesaj_var' | 'bilinmiyor'."""
    import pyperclip
    pg = _pyautogui()
    try:
        pyperclip.copy(PANO_ISARETI)
    except Exception:
        return "bilinmiyor"
    if nokta:
        pg.click(*nokta)
        time.sleep(0.3)
    pg.hotkey("ctrl", "a")
    time.sleep(0.15)
    pg.hotkey("ctrl", "c")
    time.sleep(0.3)
    pg.hotkey("ctrl", "end")
    try:
        icerik = pyperclip.paste() or ""
    except Exception:
        return "bilinmiyor"
    if icerik == PANO_ISARETI or not icerik.strip():
        return "bos"
    si, sm = _sade(icerik), _sade(mesaj)
    if sm[:25] and sm[:25] in si and len(si) <= len(sm) * 1.5 + 100:
        return "mesaj_var"
    return "bilinmiyor"


def whatsapp_mesaj_gonder(tel, mesaj):
    """Sohbeti açar, mesajın yazı kutusunda olduğunu görür, gönderir ve doğrular.
    Dönüş: (durum, nokta); durum: DOGRULANDI | BELIRSIZ | TASLAKTA KALDI. Mesaj görülemezse ValueError."""
    import webbrowser
    from urllib.parse import quote
    pg = _pyautogui()
    webbrowser.open("whatsapp://send?phone=%s&text=%s" % (tel, quote(mesaj)))
    time.sleep(2.5)
    hwnd = whatsapp_penceresi_bul(15)
    if hwnd is None:
        log_yaz("WhatsApp penceresi bulunamadı", "UYARI")
    nokta, durum = None, "bos"
    bitis = time.time() + 15
    time.sleep(1.0)
    while time.time() < bitis:
        durum = _yazi_kutusu_durumu(mesaj)
        if durum == "mesaj_var":
            break
        time.sleep(1.0)
    if durum != "mesaj_var" and hwnd is not None:
        for aday in _yazi_kutusu_adaylari(hwnd):
            if _yazi_kutusu_durumu(mesaj, aday) == "mesaj_var":
                nokta, durum = aday, "mesaj_var"
                break
    if durum != "mesaj_var":
        raise ValueError("Mesaj yazı kutusunda görülemedi, gönderilmedi (numara WhatsApp'ta kayıtlı "
                         "olmayabilir ya da WhatsApp penceresi önde değil).")
    for deneme in range(3):
        if nokta:
            pg.click(*nokta)
            time.sleep(0.3)
        pg.press("enter")
        time.sleep(1.5 + deneme)
        son = _yazi_kutusu_durumu(mesaj, nokta)
        if son == "bos":
            return "DOGRULANDI", nokta
        if son == "bilinmiyor":
            return "BELIRSIZ", nokta
    return "TASLAKTA KALDI", nokta


def dosyayi_panoya_kopyala(dosyalar):
    try:
        ek = ""
        for d in dosyalar:
            tam = os.path.abspath(d)
            if not os.path.exists(tam):
                return False
            ek += "[void]$f.Add('%s');" % tam.replace("'", "''")
        if not ek:
            return False
        komut = ("Add-Type -AssemblyName System.Windows.Forms;"
                 "$f = New-Object System.Collections.Specialized.StringCollection;" + ek +
                 "[System.Windows.Forms.Clipboard]::SetFileDropList($f);")
        s = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", komut], capture_output=True,
                           timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return s.returncode == 0
    except Exception as e:
        log_yaz("Pano hatası: %s" % e, "HATA")
        return False


def whatsapp_dosya_gonder(dosyalar, nokta):
    """Dosyaları açık sohbete panodan yapıştırarak gönderir (WhatsApp'ta gidişi doğrulanamaz)."""
    pg = _pyautogui()
    if not dosyayi_panoya_kopyala(dosyalar):
        return False
    try:
        if nokta:
            pg.click(*nokta)
            time.sleep(0.3)
        pg.hotkey("ctrl", "v")
        time.sleep(3.5 + 1.0 * (len(dosyalar) - 1))
        pg.press("enter")
        time.sleep(2.5 + 1.0 * (len(dosyalar) - 1))
        return True
    except Exception as e:
        if type(e).__name__ == "FailSafeException":
            raise
        log_yaz("Dosya gönderme hatası: %s" % e, "HATA")
        return False


RAPOR_SUTUNLARI = ["Tarih", "Alıcı", "Telefon", "Şube / görev", "Form", "Mesaj türü", "Mesaj metni", "Dosya",
                   "Mesaj durumu", "Dosya durumu", "Sonuç", "Açıklama"]
SONUC_ACIKLAMALARI = {
    "BAŞARILI": "Gönderildi ve doğrulandı",
    "DOĞRULANAMADI": "Gönderildi ama doğrulanamadı (WhatsApp'ta kontrol edin)",
    "KISMİ": "Mesaj gitti, dosya gönderilemedi",
    "HATALI": "Gönderilemedi",
    "ATLANDI": "Atlandı (telefon numarası yok ya da geçersiz)",
}


def gonderim_kaydi(alici, tur, form_adi, mesaj, dosyalar, toplama_id=None):
    return {"tarih": simdi_iso(), "ogretmen": alici.get("ad", ""), "telefon": alici.get("telefon", ""),
            "sube": alici.get("sube", ""), "form": form_adi, "tur": tur, "mesaj": mesaj,
            "dosya": ", ".join(os.path.basename(d) for d in dosyalar) if dosyalar else "YOK",
            "mesaj_durumu": "", "dosya_durumu": "YOK" if not dosyalar else "GÖNDERİLMEDİ", "sonuc": "",
            "aciklama": "", "toplama_id": toplama_id, "ogretmen_id": alici.get("ogretmen_id")}


def tek_gonderim(kayit, tel, mesaj, dosyalar):
    """Bir kişiye mesaj (ve dosya) gönderir, sonucu kayda yazar."""
    try:
        if not tel:
            kayit.update(mesaj_durumu="GÖNDERİLMEDİ", sonuc="ATLANDI",
                         aciklama="Geçersiz ya da eksik telefon: %s" % (kayit["telefon"] or "YOK"))
            return kayit
        durum, nokta = whatsapp_mesaj_gonder(tel, mesaj)
        if durum == "TASLAKTA KALDI":
            kayit.update(mesaj_durumu="GÖNDERİLEMEDİ (taslakta kaldı)", sonuc="HATALI",
                         aciklama="Enter 3 kez denendi, mesaj yazı kutusunda kaldı")
            return kayit
        if durum == "DOGRULANDI":
            kayit.update(mesaj_durumu="GÖNDERİLDİ (doğrulandı)", sonuc="BAŞARILI")
        else:
            kayit.update(mesaj_durumu="GÖNDERİLDİ? (doğrulanamadı)", sonuc="DOĞRULANAMADI",
                         aciklama="Yazı kutusu okunamadı; WhatsApp'ta kontrol edin")
        if dosyalar:
            if whatsapp_dosya_gonder(dosyalar, nokta):
                kayit["dosya_durumu"] = "GÖNDERME DENENDİ (WhatsApp'ta doğrulanamaz)"
            else:
                kayit.update(dosya_durumu="GÖNDERİLEMEDİ", sonuc="KISMİ",
                             aciklama=((kayit["aciklama"] + "; ") if kayit["aciklama"] else "")
                             + "Mesaj gitti, dosya gönderilemedi")
    except ValueError as e:
        kayit.update(mesaj_durumu="GÖNDERİLEMEDİ", sonuc="HATALI", aciklama=str(e))
    except Exception as e:
        if type(e).__name__ == "FailSafeException":
            kayit.update(mesaj_durumu="GÖNDERİLEMEDİ", sonuc="HATALI",
                         aciklama="Fare ekranın köşesine götürüldü (güvenlik durdurması)")
            raise
        kayit.update(mesaj_durumu="GÖNDERİLEMEDİ", sonuc="HATALI", aciklama="Hata: %s" % e)
        log_yaz("WhatsApp hatası [%s]: %s" % (kayit["ogretmen"], e), "HATA")
    return kayit


def rapor_yaz(veri, kayitlar):
    """Kayıtları veritabanına ve biriken Excel raporuna ekler. Dönüş: (rapor yolu, hata)."""
    for k in kayitlar:
        veri.gonderim_ekle(k)
    return excel_rapor_yaz(veri)


def excel_rapor_yaz(veri, hedef=None):
    """Bütün gönderim geçmişini Excel raporuna yazar (eskiden yeniye). Dosya açıksa tarihli ayrı dosyaya yazar."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    hedef = hedef or veri.yollar.rapor
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Gönderim Raporu"
    ws.append(RAPOR_SUTUNLARI)
    for h in ws[1]:
        h.font = Font(bold=True)
    renk = {"BAŞARILI": "E2EFDA", "DOĞRULANAMADI": "FFF2CC", "KISMİ": "FFF2CC", "HATALI": "F8CBAD",
            "ATLANDI": "F8CBAD"}
    for k in reversed(veri.gonderimler()):
        ws.append([okunur_tarih(k["tarih"]), k["ogretmen"], numara_goster(k["telefon"]), k["sube"], k["form"],
                   k["tur"], k["mesaj"], k["dosya"], k["mesaj_durumu"], k["dosya_durumu"],
                   SONUC_ACIKLAMALARI.get(k["sonuc"], k["sonuc"]), k["aciklama"]])
        if k["sonuc"] in renk:
            ws.cell(ws.max_row, 11).fill = PatternFill("solid", fgColor=renk[k["sonuc"]])
    for col, w in zip("ABCDEFGHIJKL", (24, 24, 16, 16, 30, 13, 60, 24, 26, 30, 34, 40)):
        ws.column_dimensions[col].width = w
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"
    try:
        wb.save(hedef)
        return hedef, ""
    except PermissionError:
        yedek = os.path.join(veri.yollar.raporlar, "Gönderim Raporu - %s.xlsx" % okunur_tarih())
        try:
            wb.save(yedek)
            return yedek, ""
        except Exception as e:
            return None, "Rapor dosyası açık ve ayrı dosyaya da yazılamadı: %s" % e
    except Exception as e:
        return None, str(e)


def gonderim_ozeti(kayitlar, iptal=False):
    say = {}
    for k in kayitlar:
        say[k["sonuc"]] = say.get(k["sonuc"], 0) + 1
    satirlar = ["Gönderim %s. Toplam %d kişi." % ("iptal edildi" if iptal else "tamamlandı", len(kayitlar))]
    for anahtar in ("BAŞARILI", "DOĞRULANAMADI", "KISMİ", "HATALI", "ATLANDI"):
        if say.get(anahtar):
            satirlar.append("%s: %d" % (SONUC_ACIKLAMALARI[anahtar], say[anahtar]))
    sorunlu = [k for k in kayitlar if k["sonuc"] in ("HATALI", "ATLANDI", "KISMİ", "DOĞRULANAMADI")]
    if sorunlu:
        satirlar.append("")
        satirlar.append("Kontrol edilmesi gerekenler:")
        for k in sorunlu:
            satirlar.append("- %s (%s): %s %s" % (k["ogretmen"], k["sube"] or "-",
                                                  SONUC_ACIKLAMALARI.get(k["sonuc"], k["sonuc"]),
                                                  ("- " + k["aciklama"]) if k["aciklama"] else ""))
    if any(k["dosya"] != "YOK" for k in kayitlar):
        satirlar.append("")
        satirlar.append("Not: WhatsApp'ta dosyanın gittiği program tarafından doğrulanamaz; sohbetlerde kontrol edin.")
    return "\n".join(satirlar)


# Yollar en sonda oluşturulur (masaüstü/indirilenler klasörü fonksiyonları yukarıda tanımlı olmalı)
YOLLAR = Yollar()


# ================================================================
# RAM TAKVİMİ (Yaklaşan İşler)
# ================================================================
@otomatik
def ram_takvimini_uygula(veri):
    """Veriler/guncel_veri.json içindeki "takvim" listesini (RAM'in gönderdiği işler) takvime işler.
    Her kaydın kalıcı bir "anahtar"ı vardır; aynı anahtar gelirse ad, tarih ve açıklama güncellenir,
    öğretmenin işaretlediği 'tamamlandı' ve 'gizli' bilgisi korunur. Dönüş: yeni eklenen kayıt sayısı."""
    yol = os.path.join(veri.yollar.veri, "guncel_veri.json")
    try:
        with open(yol, encoding="utf-8") as f:
            liste = json.load(f).get("takvim") or []
    except (OSError, ValueError):
        return 0
    yeni = 0
    for k in liste:
        if not isinstance(k, dict) or not k.get("ad") or not k.get("anahtar"):
            continue
        tarih = str(k.get("tarih") or "")[:10]
        try:
            datetime.date.fromisoformat(tarih)
        except ValueError:
            continue
        var = veri.tek("SELECT id FROM takvim WHERE kaynak='RAM' AND anahtar=?", (k["anahtar"],))
        if not var:
            kid = veri.takvim_kaydet(k["ad"], tarih, k.get("aciklama", ""), kaynak="RAM", anahtar=k["anahtar"])
            veri.calistir("UPDATE takvim SET ram_tarihi=? WHERE id=?", (tarih, kid))
            yeni += 1
            continue
        if var:
            # Öğretmen bu kaydı düzenlediyse onun adı, tarihi ve açıklaması korunur
            veri.calistir("UPDATE takvim SET ad=?, tarih=?, aciklama=?, ram_tarihi=? WHERE id=? AND elle=0",
                          (k["ad"], tarih, k.get("aciklama", ""), tarih, var["id"]))
            veri.calistir("UPDATE takvim SET ram_tarihi=? WHERE id=?", (tarih, var["id"]))
    return yeni


def yaklasan_isler(veri, gun=30):
    """Yaklaşan İşler sayfasının satırları: takvim kayıtları ve açık işlerin son tarihleri, tarihe göre.
    Her satır: {tur: 'takvim'|'is', id, ad, tarih, kalan_gun, durum, kaynak, aciklama, toplama_id}"""
    bugun = datetime.date.today()
    satirlar = []
    for k in veri.takvim():
        try:
            t = datetime.date.fromisoformat(k["tarih"])
        except (TypeError, ValueError):
            continue
        durum = "Tamamlandı" if k["tamam"] else ""
        if not k["tamam"] and k.get("elle") and k["kaynak"] == "RAM" and k.get("ram_tarihi") \
                and k["ram_tarihi"] != k["tarih"]:
            durum = "Tarihi siz değiştirdiniz (RAM: %s)" % okunur_tarih(k["ram_tarihi"], saatli=False)
        if k["toplama_id"] and not k["tamam"]:
            n, bitti = veri.toplama_ozeti(k["toplama_id"])
            durum = "Takipte: %d şubeden %d tanesi tamam" % (n, bitti) if n else "Takipte"
        satirlar.append({"tur": "takvim", "id": k["id"], "ad": k["ad"], "tarih": k["tarih"],
                         "kalan_gun": (t - bugun).days, "durum": durum, "kaynak": k["kaynak"],
                         "aciklama": k["aciklama"] or "", "toplama_id": k["toplama_id"], "tamam": bool(k["tamam"]),
                         "oneri": k.get("oneri") or "", "siniflar": k.get("siniflar") or "",
                         "anahtar": k.get("anahtar") or "", "baslangic": k.get("baslangic")})
    bagli = {k["toplama_id"] for k in veri.takvim(gizli_de=True) if k["toplama_id"]}
    for t in veri.toplamalar(kapali_da=False):
        if t["id"] in bagli or not t.get("son_tarih"):
            continue
        n, bitti = veri.toplama_ozeti(t["id"])
        if n and bitti >= n:
            continue
        try:
            tarih = datetime.date.fromisoformat(t["son_tarih"])
        except ValueError:
            continue
        satirlar.append({"tur": "is", "id": t["id"], "ad": t["ad"], "tarih": t["son_tarih"],
                         "kalan_gun": (tarih - bugun).days,
                         "durum": "%d şubeden %d tanesi tamam" % (n, bitti), "kaynak": "İş takibi",
                         "aciklama": t.get("aciklama") or "", "toplama_id": t["id"], "tamam": False,
                         "oneri": "", "siniflar": ""})
    return sorted(satirlar, key=lambda r: (r["tamam"], r["tarih"], tr_sira(r["ad"])))


def kalan_metni(gun):
    if gun < 0:
        return "%d gün geçti" % -gun
    if gun == 0:
        return "Bugün"
    if gun == 1:
        return "Yarın"
    return "%d gün kaldı" % gun


# ================================================================
# YILLIK PLANDAN TAKVİM (Yaklaşan İşler > Yıllık planı yükle)
# ================================================================
def plan_karsilastir(veri, kayitlar):
    """Plandan okunan kayıtları takvimdeki 'Plan' kayıtlarıyla karşılaştırır.
    Her kayda 'durum' ekler: 'Yeni', 'Tarihi değişti' ya da 'Takvimde var'.
    Dönüş: planda artık bulunmayan (tamamlanmamış) takvim kayıtları."""
    mevcut = {k["anahtar"]: k for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak='Plan'")}
    for k in kayitlar:
        m = mevcut.get(k["anahtar"])
        if not m:
            k["durum"] = "Yeni"
        elif m["elle"] and m["tarih"] != k["bitis"].isoformat():
            k["durum"] = "Siz değiştirmiştiniz"
            k["eski_tarih"] = m["tarih"]
        elif m["tarih"] != k["bitis"].isoformat():
            k["durum"] = "Tarihi değişti"
            k["eski_tarih"] = m["tarih"]
        else:
            k["durum"] = "Takvimde var"
    yeni_anahtarlar = {k["anahtar"] for k in kayitlar}
    return [m for a, m in mevcut.items() if a not in yeni_anahtarlar and not m["tamam"] and not m["gizli"]]


def plan_aktar(veri, kayitlar, cikanlar=()):
    """Seçilen plan kayıtlarını takvime ekler ya da tarihlerini günceller; 'cikanlar' takvimden kaldırılır.
    Dönüş: (eklenen, güncellenen, kaldırılan)."""
    import oft_plan as P
    eklenen = guncellenen = 0
    for k in kayitlar:
        aciklama = P.kayit_aciklamasi(k)
        bas = k["baslangic"].isoformat() if k.get("baslangic") else None
        m = veri.tek("SELECT id FROM takvim WHERE kaynak='Plan' AND anahtar=?", (k["anahtar"],))
        if m:
            veri.calistir("UPDATE takvim SET ad=?, tarih=?, aciklama=?, oneri=?, siniflar=?, baslangic=?, gizli=0, "
                          "elle=0 WHERE id=?", (k["calisma"], k["bitis"].isoformat(), aciklama, k.get("oneri", ""),
                                         k.get("siniflar", ""), bas, m["id"]))
            guncellenen += 1
        else:
            veri.calistir("INSERT INTO takvim (ad, tarih, aciklama, kaynak, anahtar, oneri, siniflar, baslangic) "
                          "VALUES (?,?,?,?,?,?,?,?)", (k["calisma"], k["bitis"].isoformat(), aciklama, "Plan",
                                                       k["anahtar"], k.get("oneri", ""), k.get("siniflar", ""), bas))
            eklenen += 1
    for m in cikanlar:
        veri.calistir("DELETE FROM takvim WHERE id=? AND kaynak='Plan'", (m["id"],))
    if kayitlar:
        veri.ayar_yaz("son_plan_yukleme", simdi_iso())
    return eklenen, guncellenen, len(cikanlar)
