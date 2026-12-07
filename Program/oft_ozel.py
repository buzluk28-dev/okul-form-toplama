# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - özel eğitim öğrencileri ve Eğitsel Değerlendirme İsteği Formu hatırlatması.

RAM, okullara özel eğitim öğrencilerinin listesini (randevu tarihi ve saatiyle) Excel olarak gönderir.
Rehber öğretmen bu listeyi programa yükler ya da öğrencileri elle ekler. Her RAM randevusu için
"Eğitsel Değerlendirme İsteği Formu" e-Rehberlik'ten RAM'e gönderilmelidir:
  - Form randevudan en geç RAM_SURESI (varsayılan 2) gün önce RAM'e ulaşmalıdır  -> takvimde son tarih
  - Öğretmenin formu hazırlaması HAZIRLIK (varsayılan 5) gün sürer                -> ilk hatırlatma
Takvime "Özel eğitim" kaynaklı bir kayıt eklenir; "tamamlandı" işareti formun gönderildiği anlamına gelir.

Kişisel veriler: RAM listesindeki bütün sütunlar (tanı ve sağlık raporu bilgileri dahil) programa alınır; bunlar
özel nitelikli kişisel veridir. Bilgiler yalnızca öğretmenin bilgisayarında ve yedeklerinde durur; program yükleme
sırasında ve sayfada KVKK bilgilendirmesi gösterir.
"""
import datetime
import re

import oft_cekirdek as C

KAYNAK = "Özel eğitim"
VARSAYILAN_HAZIRLIK = 5
VARSAYILAN_RAM_SURESI = 2
VARSAYILAN_HASTANE = 45      # hastane raporu bitişinden kaç gün önce uyarılır (rapor çıkışı yaklaşık 1 ay)
HASTANE_CIKIS = 30           # raporun çıkması için gereken süre (son başvuru = bitiş - 30 gün)
VARSAYILAN_DESTEK = 30       # destek eğitimi raporu bitmeden kaç gün önce form RAM'de olmalı
VARSAYILAN_KADEME = "05-31"  # kademe geçişi formu son günü (ay-gün, eğitim yılının ikinci yılı)
# Kademe geçişi hatırlatması son günün ayının 1'inde başlar (varsayılan: 1 Mayıs'tan itibaren)

# Takvim kaydı türleri (anahtarın ilk parçası): ad, hatırlatmanın son günden sonra en çok kaç gün süreceği
TAKIP_TURLERI = {"edif": "RAM randevusu formu", "dest": "Destek eğitimi yeniden inceleme formu",
                 "kad": "Kademe geçişi formu", "hast": "Hastane raporu yenileme"}

SEMA = """
CREATE TABLE IF NOT EXISTS ozel_ogrenciler (
    id INTEGER PRIMARY KEY, ogrenci_no TEXT DEFAULT '', ad TEXT NOT NULL, sinif TEXT DEFAULT '',
    randevu TEXT, randevu_saati TEXT DEFAULT '', son_inceleme TEXT, hastane_bitis TEXT, destek_bitis TEXT,
    notlar TEXT DEFAULT '', kaynak TEXT DEFAULT 'Elle', guncelleme TEXT,
    egitsel_tani TEXT DEFAULT '', onerilen_egitim TEXT DEFAULT '', ilce_karar_tarihi TEXT, ilce_karar_no TEXT DEFAULT '',
    tibbi_tanilama TEXT DEFAULT '');
"""
EK_SUTUNLAR = [("egitsel_tani", "TEXT DEFAULT ''"), ("onerilen_egitim", "TEXT DEFAULT ''"), ("ilce_karar_tarihi", "TEXT"),
               ("ilce_karar_no", "TEXT DEFAULT ''"), ("tibbi_tanilama", "TEXT DEFAULT ''"),
               ("okul_listesinde", "INTEGER"), ("ram_bildirim", "TEXT")]
# kaynak: 'RAM listesi' (RAM'in listesinde var), 'Okul listesi' (yalnızca okulun e-Okul listesinde: başka RAM'de
# değerlendirilmiş, nakil gelen öğrenci olabilir; RAM'e bildirilir), 'Elle'.
# okul_listesinde: son yüklenen okul listesinde var mı (1/0; okul listesi hiç yüklenmediyse NULL).
# ram_bildirim: RAM listesinde olmayan öğrencinin RAM'e bildirildiği tarih.

KVKK_BILGI = ("Bu bilgiler özel eğitim öğrencilerine ait tanı ve sağlık bilgilerini içerir; KVKK'ya göre özel "
              "nitelikli kişisel veridir. Program bu bilgileri yalnızca bu bilgisayarda ve aldığınız yedeklerde saklar, "
              "internete göndermez. Bilgileri yalnızca görevinizle ilgili amaçla kullanın; bilgisayarı başkalarıyla "
              "paylaşıyorsanız Windows oturumunuzu parolayla koruyun ve Yedekleme sayfasından yedek şifrelemeyi açın. "
              "Okuldan ayrılan öğrencileri listeden silin.")

# RAM listesindeki başlık -> alan
BASLIKLAR = {"ogrencino": "ogrenci_no", "okulno": "ogrenci_no", "no": "ogrenci_no",
             "adisoyadi": "ad", "adsoyad": "ad", "adisoyad": "ad", "ogrenciadisoyadi": "ad",
             "sinifi": "sinif", "sinif": "sinif", "sinifsube": "sinif",
             "randevutarihi": "randevu", "randevusaati": "randevu_saati",
             "sonincelemetarihi": "son_inceleme", "hastaneraporbitis": "hastane_bitis",
             "destekegtraporbitis": "destek_bitis", "destekegitimraporbitis": "destek_bitis", "okulu": "okul",
             "egitseltani": "egitsel_tani", "onerilenozelegitim": "onerilen_egitim", "onerilenegitim": "onerilen_egitim",
             "ilcekarartarihi": "ilce_karar_tarihi", "ilcekararno": "ilce_karar_no", "tibbitanilama": "tibbi_tanilama"}


def hazirla(veri):
    with veri.kilit:
        veri.db.executescript(SEMA)
        mevcut = {x[1] for x in veri.db.execute("PRAGMA table_info(ozel_ogrenciler)").fetchall()}
        for sutun, tanim in EK_SUTUNLAR:
            if sutun not in mevcut:
                veri.db.execute("ALTER TABLE ozel_ogrenciler ADD COLUMN %s %s" % (sutun, tanim))
        veri.db.commit()


def ayarlar(veri):
    def sayi(anahtar, varsayilan):
        try:
            return max(0, int(veri.ayar(anahtar, str(varsayilan))))
        except (TypeError, ValueError):
            return varsayilan
    kademe = veri.ayar("edif_kademe", VARSAYILAN_KADEME)
    if not re.fullmatch(r"\d{2}-\d{2}", kademe or ""):
        kademe = VARSAYILAN_KADEME
    return {"hazirlik": sayi("edif_hazirlik", VARSAYILAN_HAZIRLIK),
            "ram_suresi": sayi("edif_ram_suresi", VARSAYILAN_RAM_SURESI),
            "hastane": sayi("edif_hastane", VARSAYILAN_HASTANE),
            "destek": sayi("edif_destek", VARSAYILAN_DESTEK),
            "kademe": kademe}


def egitim_yili(bugun=None):
    b = bugun or datetime.date.today()
    ilk = b.year if b.month >= 8 else b.year - 1
    return ilk, ilk + 1


def kademe_sonu_mu(sinif):
    """Kademenin son sınıfı mı? Anasınıfı, 4. ve 8. sınıf (12. sınıfta kademe geçişi yok)."""
    t = _sade(sinif)
    if "ana" in t or "okuloncesi" in t:
        return True
    m = re.match(r"^\s*(\d{1,2})", str(sinif or ""))
    return bool(m) and int(m.group(1)) in (4, 8)


def gecikme_siniri(anahtar, ay):
    """Son günden sonra hatırlatmanın kaç gün daha sürdüğü."""
    tur = (anahtar or "").split("|")[0]
    if tur == "edif":
        return ay["ram_suresi"]          # randevu gününe kadar
    if tur in ("hast", "dest"):
        return HASTANE_CIKIS if tur == "hast" else ay["destek"]  # rapor bitişine kadar
    return 30


def _sade(metin):
    t = str(metin or "")
    for a, b in (("İ", "i"), ("I", "ı")):
        t = t.replace(a, b)
    t = t.lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", t)


def tarih_coz(deger):
    """'12.11.2026', '04/07/2026', '2026-11-12', datetime -> ISO tarih ya da None."""
    if deger in (None, ""):
        return None
    if isinstance(deger, datetime.datetime):
        return deger.date().isoformat()
    if isinstance(deger, datetime.date):
        return deger.isoformat()
    t = str(deger).strip()
    m = re.match(r"^(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4})", t)
    if m:
        try:
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            return None
    return None


def saat_coz(deger):
    if isinstance(deger, datetime.time):
        return deger.strftime("%H:%M")
    if isinstance(deger, datetime.datetime):
        return deger.strftime("%H:%M")
    m = re.search(r"(\d{1,2})[:.](\d{2})", str(deger or ""))
    return "%02d:%s" % (int(m.group(1)), m.group(2)) if m else ""


def sinif_sade(metin):
    """'2. Sınıf / A Şubesi' -> '2/A'; diğerleri olduğu gibi."""
    t = str(metin or "").strip()
    m = re.match(r"^\s*(\d{1,2})\s*\.?\s*S[ıi]n[ıi]f\s*/\s*([A-ZÇĞİÖŞÜ])\b", t, re.I)
    if m:
        return "%s/%s" % (m.group(1), m.group(2).upper())
    return t


def metin(deger):
    if isinstance(deger, float) and deger.is_integer():
        deger = int(deger)
    return re.sub(r"\s+", " ", str(deger if deger is not None else "")).strip()


class ListeOkunamadi(ValueError):
    pass


# Okulun e-Okul'dan aldığı özel gereksinimli öğrenci listesi
OKUL_BASLIKLARI = {"ogrencino": "ogrenci_no", "okulno": "ogrenci_no", "no": "ogrenci_no", "numara": "ogrenci_no",
                   "ogrencinumarasi": "ogrenci_no", "okulnumarasi": "ogrenci_no",
                   "adisoyadi": "ad", "adsoyad": "ad", "adisoyad": "ad", "ogrenciadisoyadi": "ad", "ogrenci": "ad",
                   "adi": "adi", "ad": "adi", "soyadi": "soyadi", "soyad": "soyadi",
                   "sinifi": "sinif", "sinif": "sinif", "sinifsube": "sinif", "sinifisubesi": "sinif",
                   "subesi": "sube", "sube": "sube"}


def _tablo_satirlari(yol):
    """Excel (.xlsx, .xls) ya da e-Okul'un Excel diye verdiği HTML tablosundan satırlar (her sayfa ayrı liste)."""
    with open(yol, "rb") as f:
        bas = f.read(2048)
    if bas[:2] == b"PK":
        import openpyxl
        wb = openpyxl.load_workbook(yol, data_only=True, read_only=True)
        return [[list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets]
    if bas[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":  # eski Excel (.xls)
        import xlrd
        wb = xlrd.open_workbook(yol)
        return [[ws.row_values(i) for i in range(ws.nrows)] for ws in wb.sheets()]
    # HTML tablo (e-Okul'un bazı "Excel'e aktar" çıktıları)
    import html
    metin_ = None
    for kod in ("utf-8", "cp1254", "utf-16"):
        try:
            with open(yol, encoding=kod) as f:
                metin_ = f.read()
            break
        except (UnicodeError, OSError):
            continue
    if not metin_ or "<t" not in metin_.lower():
        raise ListeOkunamadi("Dosya Excel olarak açılamadı.")
    satirlar = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", metin_, re.S | re.I):
        hucreler = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)
        satirlar.append([html.unescape(re.sub(r"<[^>]+>", " ", h)).strip() for h in hucreler])
    return [satirlar]


def okul_listesini_oku(yol):
    """Okulun e-Okul'dan aldığı özel gereksinimli öğrenci listesi. Dönüş: [{ogrenci_no, ad, sinif}].
    T.C. kimlik numarası gibi sütunlar okunmaz."""
    try:
        sayfalar = _tablo_satirlari(yol)
    except ListeOkunamadi:
        raise
    except Exception as e:
        raise ListeOkunamadi("Dosya açılamadı: %s" % e)
    for satirlar in sayfalar:
        for i, satir in enumerate(satirlar[:20]):
            sutunlar = {}
            for j, v in enumerate(satir):
                alan = OKUL_BASLIKLARI.get(_sade(v)) if isinstance(v, str) else None
                if alan and alan not in sutunlar:
                    sutunlar[alan] = j
            if not ("ad" in sutunlar or ("adi" in sutunlar and "soyadi" in sutunlar)):
                continue
            ogrenciler = []
            for r in satirlar[i + 1:]:
                def al(alan):
                    j = sutunlar.get(alan)
                    return r[j] if j is not None and j < len(r) else None
                ad = metin(al("ad")) if "ad" in sutunlar else ("%s %s" % (metin(al("adi")), metin(al("soyadi")))).strip()
                if not ad or not re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]{2}", ad) or _sade(ad) in ("adisoyadi", "toplam"):
                    continue
                sinif = sinif_sade(metin(al("sinif")))
                if al("sube") and "/" not in sinif:
                    sinif = ("%s/%s" % (sinif, metin(al("sube")))).strip("/")
                ogrenciler.append({"ogrenci_no": metin(al("ogrenci_no")), "ad": ad, "sinif": sinif})
            if ogrenciler:
                return ogrenciler
    raise ListeOkunamadi("Dosyada öğrenci listesi bulunamadı. e-Okul'dan aldığınız listede 'Adı Soyadı' (ya da 'Adı' "
                         "ve 'Soyadı') sütunu olmalıdır.")


def okul_listesiyle_karsilastir(veri, gelenler):
    """Okulun listesini programdaki (RAM'in gönderdiği) listeyle karşılaştırır.
    - Okul listesinde olup programda olmayanlar eklenir (kaynak 'Okul listesi'): RAM'de değerlendirmesi yok,
      nakil gelmiş olabilir; RAM'e bildirilmeleri gerekir.
    - RAM listesinde olup okul listesinde olmayanlar işaretlenir (okuldan ayrılmış ya da e-Okul'a işlenmemiş olabilir).
    Dönüş: {"eslesen": [...], "ram_disi": [...yeni eklenen/RAM listesinde olmayan...], "okul_disi": [...]}"""
    hazirla(veri)
    mevcut = ogrenciler(veri)
    eslesen, ram_disi, gorulen = [], [], set()
    for o in gelenler:
        m = _eslestir(mevcut, o)
        if m:
            gorulen.add(m["id"])
            eslesen.append(m)
            guncel = {}
            if o["ogrenci_no"] and not m["ogrenci_no"]:
                guncel["ogrenci_no"] = o["ogrenci_no"]
            if o["sinif"] and not m["sinif"]:
                guncel["sinif"] = o["sinif"]
            sets = ", ".join("%s=?" % a for a in guncel)
            veri.calistir("UPDATE ozel_ogrenciler SET okul_listesinde=1%s WHERE id=?" % ((", " + sets) if sets else ""),
                          list(guncel.values()) + [m["id"]])
            if m["kaynak"] != "RAM listesi":
                if m["kaynak"] == "Elle":  # RAM'in listesinde yok: bildirim listesine girsin
                    veri.calistir("UPDATE ozel_ogrenciler SET kaynak='Okul listesi' WHERE id=?", (m["id"],))
                ram_disi.append(ogrenci(veri, m["id"]))
        else:
            oid = veri.calistir("INSERT INTO ozel_ogrenciler (ogrenci_no, ad, sinif, kaynak, okul_listesinde, "
                                "guncelleme) VALUES (?,?,?,'Okul listesi',1,?)",
                                (o["ogrenci_no"], o["ad"], o["sinif"], C.simdi_iso())).lastrowid
            gorulen.add(oid)
            ram_disi.append(ogrenci(veri, oid))
            mevcut = ogrenciler(veri)
    okul_disi = []
    for m in ogrenciler(veri):
        if m["id"] not in gorulen:
            veri.calistir("UPDATE ozel_ogrenciler SET okul_listesinde=0 WHERE id=?", (m["id"],))
            okul_disi.append(m)
    veri.ayar_yaz("okul_listesi_tarihi", C.simdi_iso())
    takvimi_esitle(veri)
    return {"eslesen": eslesen, "ram_disi": ram_disi, "okul_disi": okul_disi}


def ram_kaydi_yok(veri, yalniz_bildirilmeyen=False):
    """RAM'in listesinde olmayan (nakil gelmiş olabilecek) öğrenciler."""
    sql = "SELECT * FROM ozel_ogrenciler WHERE kaynak='Okul listesi'"
    if yalniz_bildirilmeyen:
        sql += " AND (ram_bildirim IS NULL OR ram_bildirim='')"
    return veri.sorgu(sql + " ORDER BY ad")


def ram_durumu(o):
    """Listede 'RAM kaydı' sütunu."""
    if o["kaynak"] == "RAM listesi":
        metin_ = "RAM listesinde var"
        if o.get("okul_listesinde") == 0:
            metin_ += "; okul listesinde yok"
        return metin_
    if o["kaynak"] == "Okul listesi":
        if o.get("ram_bildirim"):
            return "RAM listesinde yok; RAM'e bildirildi (%s)" % C.okunur_tarih(o["ram_bildirim"], saatli=False)
        return "RAM listesinde yok; RAM'e bildirilmeli"
    return "Elle eklendi"


def bildirildi_isaretle(veri, oidler, bildirildi=True):
    for oid in oidler:
        veri.calistir("UPDATE ozel_ogrenciler SET ram_bildirim=? WHERE id=?",
                      (datetime.date.today().isoformat() if bildirildi else None, oid))


def bildirim_excel(veri, ogrenciler_, yol):
    """RAM'e gönderilecek liste: RAM'in listesinde olmayan özel gereksinimli öğrenciler."""
    import openpyxl
    from openpyxl.styles import Font, Alignment, Border, Side
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Öğrenciler"
    okul = veri.ayar("okul_adi") or ""
    ws["A1"] = "%s - RAM listesinde bulunmayan özel gereksinimli öğrenciler" % okul
    ws["A1"].font = Font(bold=True, size=12)
    ws["A2"] = ("Okulumuzun e-Okul listesinde olup RAM'in gönderdiği listede yer almayan (nakil gelmiş ya da başka "
                "RAM'de değerlendirilmiş olabilecek) öğrenciler. Hazırlayan: %s, %s"
                % (veri.ayar("rehber_adi") or "rehber öğretmen", datetime.date.today().strftime("%d.%m.%Y")))
    ws["A2"].alignment = Alignment(wrap_text=True)
    ws.merge_cells("A1:E1")
    ws.merge_cells("A2:E2")
    ws.row_dimensions[2].height = 45
    basliklar = ["Sıra", "Okul No", "Adı Soyadı", "Sınıfı", "Not"]
    ince = Side(style="thin")
    for j, b in enumerate(basliklar, 1):
        c = ws.cell(4, j, b)
        c.font = Font(bold=True)
        c.border = Border(top=ince, bottom=ince, left=ince, right=ince)
    for i, o in enumerate(ogrenciler_, 1):
        for j, v in enumerate([i, o["ogrenci_no"], o["ad"], o["sinif"], o["notlar"] or ""], 1):
            c = ws.cell(4 + i, j, v)
            c.border = Border(top=ince, bottom=ince, left=ince, right=ince)
    for harf, gen in zip("ABCDE", (6, 12, 32, 10, 40)):
        ws.column_dimensions[harf].width = gen
    wb.save(yol)
    return yol


def ram_listesini_oku(yol):
    """RAM'in gönderdiği öğrenci listesini okur. Dönüş: (öğrenciler, okul adı)."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(yol, data_only=True, read_only=True)
    except Exception as e:
        raise ListeOkunamadi("Excel dosyası açılamadı: %s" % e)
    for ws in wb.worksheets:
        satirlar = [list(r) for r in ws.iter_rows(values_only=True)]
        for i, satir in enumerate(satirlar[:10]):
            sutunlar = {}
            for j, v in enumerate(satir):
                alan = BASLIKLAR.get(_sade(v)) if isinstance(v, str) else None
                if alan and alan not in sutunlar:
                    sutunlar[alan] = j
            if "ad" in sutunlar and ("randevu" in sutunlar or "ogrenci_no" in sutunlar):
                ogrenciler, okul = [], ""
                for r in satirlar[i + 1:]:
                    def al(alan):
                        j = sutunlar.get(alan)
                        return r[j] if j is not None and j < len(r) else None
                    ad = re.sub(r"\s+", " ", str(al("ad") or "")).strip()
                    if not ad:
                        continue
                    okul = okul or str(al("okul") or "").strip()
                    no = al("ogrenci_no")
                    if isinstance(no, float) and no.is_integer():
                        no = int(no)
                    ogrenciler.append({
                        "ogrenci_no": str(no or "").strip(), "ad": ad, "sinif": sinif_sade(al("sinif")),
                        "randevu": tarih_coz(al("randevu")), "randevu_saati": saat_coz(al("randevu_saati")),
                        "son_inceleme": tarih_coz(al("son_inceleme")), "hastane_bitis": tarih_coz(al("hastane_bitis")),
                        "destek_bitis": tarih_coz(al("destek_bitis")),
                        "egitsel_tani": metin(al("egitsel_tani")), "onerilen_egitim": metin(al("onerilen_egitim")),
                        "ilce_karar_tarihi": tarih_coz(al("ilce_karar_tarihi")),
                        "ilce_karar_no": metin(al("ilce_karar_no")), "tibbi_tanilama": metin(al("tibbi_tanilama"))})
                if not ogrenciler:
                    raise ListeOkunamadi("Listede öğrenci bulunamadı.")
                return ogrenciler, okul
    raise ListeOkunamadi("Dosyada öğrenci listesi bulunamadı. RAM'in gönderdiği 'Öğrenci Listesi' Excel dosyasını "
                         "(Adı Soyadı ve Randevu Tarihi sütunları olan) seçin.")


# ---------------------------------------------------------------- kayıtlar
def ogrenciler(veri):
    hazirla(veri)
    return veri.sorgu("SELECT * FROM ozel_ogrenciler ORDER BY ad")


def ogrenci(veri, oid):
    return veri.tek("SELECT * FROM ozel_ogrenciler WHERE id=?", (oid,))


ALANLAR = ("ogrenci_no", "ad", "sinif", "randevu", "randevu_saati", "son_inceleme", "hastane_bitis", "destek_bitis",
           "notlar", "egitsel_tani", "onerilen_egitim", "ilce_karar_tarihi", "ilce_karar_no", "tibbi_tanilama")
METIN_ALANLARI = {"ogrenci_no", "sinif", "randevu_saati", "notlar", "egitsel_tani", "onerilen_egitim", "ilce_karar_no",
                  "tibbi_tanilama"}


def kaydet(veri, bilgi, oid=None, kaynak="Elle"):
    hazirla(veri)
    degerler = [(bilgi.get(a) or "") if a in METIN_ALANLARI else (bilgi.get(a) or None) for a in ALANLAR]
    degerler[1] = bilgi["ad"]
    if oid:
        veri.calistir("UPDATE ozel_ogrenciler SET %s, guncelleme=? WHERE id=?" % ", ".join("%s=?" % a for a in ALANLAR),
                      degerler + [C.simdi_iso(), oid])
    else:
        oid = veri.calistir("INSERT INTO ozel_ogrenciler (%s, kaynak, guncelleme) VALUES (%s)"
                            % (", ".join(ALANLAR), ",".join("?" * (len(ALANLAR) + 2))),
                            degerler + [kaynak, C.simdi_iso()]).lastrowid
    takvimi_esitle(veri)
    return oid


def sil(veri, oid):
    for k in veri.sorgu("SELECT id, anahtar FROM takvim WHERE kaynak=? AND anahtar LIKE ?", (KAYNAK, "%%|%d|%%" % oid)):
        if k["anahtar"].split("|")[1] == str(oid):
            veri.calistir("DELETE FROM takvim WHERE id=?", (k["id"],))
    veri.calistir("DELETE FROM ozel_ogrenciler WHERE id=?", (oid,))


def _eslestir(mevcut, o):
    """Listeden gelen öğrenciyi var olanla eşleştirir: önce okul numarası, yoksa ad soyad."""
    if o.get("ogrenci_no"):
        for m in mevcut:
            if m["ogrenci_no"] and m["ogrenci_no"] == o["ogrenci_no"]:
                return m
    for m in mevcut:
        if _sade(m["ad"]) == _sade(o["ad"]):
            return m
    return None


def listeyi_aktar(veri, gelenler):
    """RAM listesini kayıtlara işler. Dönüş: (eklenen, güncellenen, randevusu değişen).
    Elle eklenen notlar korunur; listede olmayan öğrenciler silinmez (öğretmen isterse siler)."""
    hazirla(veri)
    mevcut = ogrenciler(veri)
    eklenen = guncellenen = degisen = 0
    for o in gelenler:
        m = _eslestir(mevcut, o)
        if m:
            bilgi = dict(m)
            for a in ALANLAR:
                if a != "notlar" and o.get(a):
                    bilgi[a] = o[a]
            if (o.get("randevu") or None) != (m["randevu"] or None) and o.get("randevu"):
                degisen += 1
            veri.calistir("UPDATE ozel_ogrenciler SET %s, kaynak='RAM listesi', guncelleme=? WHERE id=?"
                          % ", ".join("%s=?" % a for a in ALANLAR),
                          [(bilgi.get(a) or "") if a in METIN_ALANLARI else bilgi.get(a) for a in ALANLAR]
                          + [C.simdi_iso(), m["id"]])
            guncellenen += 1
        else:
            veri.calistir("INSERT INTO ozel_ogrenciler (%s, kaynak, guncelleme) VALUES (%s)"
                          % (", ".join(ALANLAR), ",".join("?" * (len(ALANLAR) + 2))),
                          [(o.get(a) or "") if a in METIN_ALANLARI else o.get(a) for a in ALANLAR]
                          + ["RAM listesi", C.simdi_iso()])
            eklenen += 1
            mevcut = ogrenciler(veri)
    takvimi_esitle(veri)
    return eklenen, guncellenen, degisen


# ---------------------------------------------------------------- takvim
def form_son_tarihi(randevu_iso, ay):
    r = datetime.date.fromisoformat(randevu_iso)
    return r - datetime.timedelta(days=ay["ram_suresi"])


def _takvim_anahtari(oid, randevu):
    return "edif|%d|%s" % (oid, randevu)


@C.otomatik
def takvimi_esitle(veri):
    """Her öğrenci için takvimde takip kayıtları tutar:
    - edif: RAM randevusu için Eğitsel Değerlendirme İsteği Formu (randevudan önce)
    - dest: destek eğitimi raporu bitmeden yeniden inceleme formu
    - kad : kademe geçişi (anasınıfı, 4. ve 8. sınıf) için form
    - hast: hastane (sağlık kurulu) raporunun yenilenmesi
    Koşulu kalkan (gönderilmemiş) kayıtlar silinir. Öğretmenin elle düzenlediği tarih korunur.
    Takvimdeki 'baslangic' ilk hatırlatma günüdür."""
    hazirla(veri)
    ay = ayarlar(veri)
    istenen = {}
    bugun_t = datetime.date.today()
    bugun = bugun_t.isoformat()
    gun = datetime.timedelta
    ey = egitim_yili(bugun_t)
    try:
        kademe_son = datetime.date(ey[1], int(ay["kademe"][:2]), int(ay["kademe"][3:]))
    except ValueError:
        kademe_son = datetime.date(ey[1], 5, 31)
    for o in veri.sorgu("SELECT * FROM ozel_ogrenciler"):
        kim = "%s%s" % (o["ad"], (" (%s)" % o["sinif"]) if o["sinif"] else "")
        if o["destek_bitis"] and o["destek_bitis"] >= bugun:
            bitis = datetime.date.fromisoformat(o["destek_bitis"])
            son = bitis - gun(days=ay["destek"])
            istenen["dest|%d|%s" % (o["id"], o["destek_bitis"])] = (
                "Destek eğitimi için yeniden inceleme formu: %s" % kim, son.isoformat(),
                "Destek eğitimi raporu %s tarihinde bitiyor. Eğitsel Değerlendirme İsteği Formunu (yeniden inceleme) "
                "e-Rehberlik'ten hazırlayıp en geç %s tarihinde RAM'e ulaşacak şekilde gönderin. Gönderince "
                "'Tamamlandı' işaretleyin." % (C.okunur_tarih(o["destek_bitis"], saatli=False),
                                                C.okunur_tarih(son.isoformat(), saatli=False)),
                (son - gun(days=ay["hazirlik"])).isoformat())
        if o["hastane_bitis"] and o["hastane_bitis"] >= bugun:
            bitis = datetime.date.fromisoformat(o["hastane_bitis"])
            son = bitis - gun(days=HASTANE_CIKIS)
            istenen["hast|%d|%s" % (o["id"], o["hastane_bitis"])] = (
                "Hastane raporu yenilenmeli: %s" % kim, son.isoformat(),
                "Sağlık kurulu raporu %s tarihinde bitiyor. Raporun çıkması yaklaşık bir ay sürdüğü için veliyi en geç "
                "%s tarihine kadar hastaneye başvurması için bilgilendirin. Bilgilendirince 'Tamamlandı' işaretleyin."
                % (C.okunur_tarih(o["hastane_bitis"], saatli=False), C.okunur_tarih(son.isoformat(), saatli=False)),
                (bitis - gun(days=max(ay["hastane"], HASTANE_CIKIS))).isoformat())
        if kademe_sonu_mu(o["sinif"]) and kademe_son.isoformat() >= bugun:
            istenen["kad|%d|%d" % (o["id"], ey[0])] = (
                "Kademe geçişi için Eğitsel Değerlendirme İsteği Formu: %s" % kim, kademe_son.isoformat(),
                "Öğrenci gelecek yıl yeni kademeye geçecek; resmi tedbir kararı kademe başında yeniden alındığı için "
                "Eğitsel Değerlendirme İsteği Formunu (yeniden inceleme) en geç %s tarihine kadar e-Rehberlik'ten "
                "RAM'e gönderin. Gönderince 'Tamamlandı' işaretleyin." % C.okunur_tarih(kademe_son.isoformat(),
                                                                                         saatli=False),
                kademe_son.replace(day=1).isoformat())
        if not o["randevu"] or o["randevu"] < bugun:
            continue  # geçmiş randevu için hatırlatma yapılmaz
        anahtar = _takvim_anahtari(o["id"], o["randevu"])
        son = form_son_tarihi(o["randevu"], ay)
        baslangic = son - datetime.timedelta(days=ay["hazirlik"])
        randevu_metni = C.okunur_tarih(o["randevu"], saatli=False) + ((" saat " + o["randevu_saati"])
                                                                      if o["randevu_saati"] else "")
        ad = "Eğitsel Değerlendirme İsteği Formu: %s%s" % (o["ad"], (" (%s)" % o["sinif"]) if o["sinif"] else "")
        aciklama = ("RAM randevusu: %s. Formu e-Rehberlik'ten hazırlayıp en geç %s tarihinde RAM'e ulaşacak şekilde "
                    "gönderin. Gönderince 'Tamamlandı' işaretleyin." % (randevu_metni,
                                                                         C.okunur_tarih(son.isoformat(), saatli=False)))
        istenen[anahtar] = (ad, son.isoformat(), aciklama, baslangic.isoformat())
    mevcut = {k["anahtar"]: k for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak=?", (KAYNAK,))}
    for anahtar, (ad, son, aciklama, bas) in istenen.items():
        k = mevcut.get(anahtar)
        if k:
            veri.calistir("UPDATE takvim SET ad=?, tarih=?, aciklama=?, baslangic=? WHERE id=? AND elle=0",
                          (ad, son, aciklama, bas, k["id"]))
            veri.calistir("UPDATE takvim SET ad=? WHERE id=?", (ad, k["id"]))
        else:
            veri.calistir("INSERT INTO takvim (ad, tarih, aciklama, kaynak, anahtar, baslangic) VALUES (?,?,?,?,?,?)",
                          (ad, son, aciklama, KAYNAK, anahtar, bas))
    for anahtar, k in mevcut.items():
        if anahtar not in istenen and not k["tamam"]:
            veri.calistir("DELETE FROM takvim WHERE id=?", (k["id"],))


def bekleyen_takipler(veri, o):
    """Öğrencinin randevu dışındaki tamamlanmamış takipleri: [(tür adı, takvim kaydı)]"""
    sonuc = []
    for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak=? AND anahtar LIKE ? AND tamam=0 ORDER BY tarih",
                        (KAYNAK, "%%|%d|%%" % o["id"])):
        tur = k["anahtar"].split("|")[0]
        if tur != "edif" and k["anahtar"].split("|")[1] == str(o["id"]):
            sonuc.append((TAKIP_TURLERI.get(tur, tur), k))
    return sonuc


def takip_ozeti(veri, o):
    parcalar = []
    for ad, k in bekleyen_takipler(veri, o):
        kalan = (datetime.date.fromisoformat(k["tarih"]) - datetime.date.today()).days
        parcalar.append("%s: %s" % (ad, "son gün geçti" if kalan < 0 else ("bugün son gün" if kalan == 0 else
                                                                           "%d gün kaldı" % kalan)))
    return "; ".join(parcalar)


def tum_takipler(veri, o):
    """Öğrencinin bütün takvim kayıtları (randevu dahil, tamamlananlar da): [(tür adı, kayıt)]"""
    return [(TAKIP_TURLERI.get(k["anahtar"].split("|")[0], ""), k)
            for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak=? AND anahtar LIKE ? ORDER BY tarih",
                                (KAYNAK, "%%|%d|%%" % o["id"]))
            if k["anahtar"].split("|")[1] == str(o["id"])]


def form_durumu(veri, o):
    """Öğrencinin güncel randevusu için form durumu: (metin, takvim kaydı ya da None)."""
    if not o["randevu"]:
        return "Randevu yok", None
    k = veri.tek("SELECT * FROM takvim WHERE kaynak=? AND anahtar=?", (KAYNAK, _takvim_anahtari(o["id"], o["randevu"])))
    if not k:
        if o["randevu"] < datetime.date.today().isoformat():
            return "Randevu tarihi geçti", None
        return "", None
    if k["tamam"]:
        return "Form gönderildi (%s)" % C.okunur_tarih(k["tamam_tarihi"], saatli=False), k
    bugun = datetime.date.today()
    randevu = datetime.date.fromisoformat(o["randevu"])
    son = datetime.date.fromisoformat(k["tarih"])
    if randevu < bugun:
        return "Randevu geçti, form gönderildi işaretlenmedi", k
    kalan = (son - bugun).days
    if kalan < 0:
        return "Form gecikti (son gün %s)" % C.okunur_tarih(k["tarih"], saatli=False), k
    if kalan == 0:
        return "Form bugün RAM'e ulaşmalı", k
    return "Form bekleniyor (%d gün kaldı)" % kalan, k


def form_isaretle(veri, o, gonderildi=True):
    takvimi_esitle(veri)
    _, k = form_durumu(veri, o)
    if k:
        veri.takvim_tamam(k["id"], gonderildi)
        return True
    return False
