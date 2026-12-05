# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - okulun yıllık rehberlik planını okuyup takvime dönüştürür.

Desteklenen biçimler (dosyanın içine bakılarak ayırt edilir, adına bakılmaz):
  1) e-Rehberlik'ten indirilen plan: tek tabloda DONEM, AY, YAPILACAK_CALISMA, FAL_TURU, BASLANGIC_TARIHI,
     BITIS_TARIHI, HEDEF_TIPI, KURUM_ADI, SINIFLAR... sütunları (başlık adları biraz farklı yazılmış olabilir).
  2) Elle doldurulan "Yıllık Çerçeve Plan" şablonu (rehber öğretmeni olmayan okullar, e-Rehberlik'e erişemeyen
     özel okullar): her ay ayrı sayfada YAPILACAK ÇALIŞMA, TARİH, HEDEF TÜRÜ, AÇIKLAMA, SINIF/ŞUBE sütunları.
Taranmış (resim) PDF'ler okunamaz; kullanıcıdan planın Excel hâli istenir.

Okuma mantığı Çubuk RAM'in okul çalışma planı değerlendirme programındakiyle aynı ilkelere dayanır.
"""
import calendar
import datetime
import os
import re

AYLAR = {"ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6, "temmuz": 7,
         "agustos": 8, "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12}
AY_ADLARI = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
             "Kasım", "Aralık"]


class PlanOkunamadi(ValueError):
    """Dosyada plan tablosu bulunamadı."""


def sade(metin):
    """Küçük harf, Türkçe karakterler sadeleşmiş, yalnızca harf/rakam/boşluk."""
    t = str(metin or "")
    for a, b in (("İ", "i"), ("I", "ı"), ("Ş", "ş"), ("Ğ", "ğ"), ("Ü", "ü"), ("Ö", "ö"), ("Ç", "ç")):
        t = t.replace(a, b)
    t = t.lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a"), ("î", "i"),
                 ("û", "u")):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def bosluk(metin):
    return re.sub(r"\s+", " ", str(metin or "").replace("\n", " ")).strip()


# ---------------------------------------------------------------- tarih
def _tarih(g, a, y):
    try:
        return datetime.date(int(y), int(a), int(g))
    except (TypeError, ValueError):
        return None


def _kucuk(metin):
    """Küçük harf ve Türkçe karakterler sadeleşmiş; noktalama korunur."""
    t = str(metin or "")
    for a, b in (("İ", "i"), ("I", "ı")):
        t = t.replace(a, b)
    t = t.lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c")):
        t = t.replace(a, b)
    return t


_AY_DESENI = "|".join(sorted(AYLAR, key=len, reverse=True))


def _ay_adlarini_sayiya_cevir(t):
    """'1 - 11 Ekim 2026' -> '1 - 11.10.2026', '28 Eylül - 2 Ekim 2026' -> '28.09 - 2.10.2026'."""
    t = _kucuk(t)
    t = re.sub(r"(\d{1,2})\s+(%s)\w*\s+(\d{4})" % _AY_DESENI,
               lambda m: "%s.%02d.%s" % (m.group(1), AYLAR[m.group(2)], m.group(3)), t)
    t = re.sub(r"(\d{1,2})\s+(%s)\w*" % _AY_DESENI, lambda m: "%s.%02d" % (m.group(1), AYLAR[m.group(2)]), t)
    return t


def tarihleri_coz(deger):
    """Hücredeki tarih ya da tarih aralığı -> (başlangıç, bitiş) ya da (None, None).
    Örnekler: datetime, '01/09/2026', '02-06.11.2026', '2-13/11/2026', '28.09-02.10.2026',
    '04.09.2026 10.10.2026', '01/11/2026-15/11/2026'."""
    if isinstance(deger, datetime.datetime):
        return deger.date(), deger.date()
    if isinstance(deger, datetime.date):
        return deger, deger
    t = bosluk(deger)
    if not t:
        return None, None
    if re.search(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]", t):
        t = _ay_adlarini_sayiya_cevir(t)
    # 28.09-02.10.2026 (ay aşan aralık)
    m = re.search(r"(\d{1,2})\s*[./]\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\s*[./]\s*(\d{1,2})\s*[./]\s*(\d{4})", t)
    if m:
        y = int(m.group(5))
        b = _tarih(m.group(1), m.group(2), y)
        s = _tarih(m.group(3), m.group(4), y)
        if b and s and b > s:  # Aralık-Ocak geçişi
            b = _tarih(m.group(1), m.group(2), y - 1)
        if b and s:
            return b, s
    # 02-06.11.2026 / 2-13/11/2026 (aynı ay içinde aralık)
    m = re.search(r"(?<![\d./])(\d{1,2})\s*[-–]\s*(\d{1,2})\s*[./]\s*(\d{1,2})\s*[./]\s*(\d{4})", t)
    if m:
        b = _tarih(m.group(1), m.group(3), m.group(4))
        s = _tarih(m.group(2), m.group(3), m.group(4))
        if b and s:
            return min(b, s), max(b, s)
    # Tam tarihler (bir ya da iki tane)
    tamlar = [_tarih(g, a, y) for g, a, y in re.findall(r"(\d{1,2})\s*[./]\s*(\d{1,2})\s*[./]\s*(\d{4})", t)]
    tamlar = [x for x in tamlar if x]
    if tamlar:
        return tamlar[0], tamlar[-1]
    # 2026-09-14 biçimi (metin olarak)
    tamlar = [_tarih(g, a, y) for y, a, g in re.findall(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)]
    tamlar = [x for x in tamlar if x]
    if tamlar:
        return tamlar[0], tamlar[-1]
    return None, None


def ay_bul(metin):
    """'EKİM', '10', '9-EYLÜL', 'Ekim 2026' -> ay numarası ya da 0."""
    t = sade(metin)
    for parca in t.split():
        if parca in AYLAR:
            return AYLAR[parca]
    m = re.match(r"^(\d{1,2})\b", t)
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(1))
    return 0


def ay_sonu(ay, donem):
    """Eğitim yılında ayın son günü (Eylül-Aralık birinci yıl, Ocak-Ağustos ikinci yıl)."""
    yil = donem[0] if ay >= 9 else donem[1]
    return datetime.date(yil, ay, calendar.monthrange(yil, ay)[1])


def varsayilan_donem(bugun=None):
    b = bugun or datetime.date.today()
    ilk = b.year if b.month >= 8 else b.year - 1
    return (ilk, ilk + 1)


def donem_bul(metinler):
    for m in metinler:
        y = re.search(r"(20\d{2})\s*[-–/]\s*(20\d{2})", str(m or ""))
        if y and int(y.group(2)) == int(y.group(1)) + 1:
            return int(y.group(1)), int(y.group(2))
    return None


# ---------------------------------------------------------------- başlıklar
def _sutun_turu(baslik):
    t = sade(baslik).replace(" ", "")
    if not t:
        return None
    if "yapilacak" in t or t in ("calisma", "faaliyet adi", "etkinlik"):
        return "calisma"
    if "baslangic" in t:
        return "baslangic"
    if "bitis" in t:
        return "bitis"
    if "tarih" in t:
        return "tarih"
    if "faltur" in t or "faaliyet" in t:
        return "faaliyet"
    if "aciklama" in t:
        return "aciklama"
    if t.startswith("hedef"):
        return "hedef"
    if "sinif" in t or "sube" in t:
        return "siniflar"
    if "kurum" in t:
        return "kurum"
    if t == "ay":
        return "ay"
    if t == "donem":
        return "donem"
    return None


def _baslik_satiri(satirlar, en_cok=15):
    """İlk satırlarda plan tablosunun başlık satırını bulur -> (satır no, {tür: sütun no})."""
    for i, satir in enumerate(satirlar[:en_cok]):
        sutunlar = {}
        for j, v in enumerate(satir):
            tur = _sutun_turu(v) if isinstance(v, str) else None
            if tur and tur not in sutunlar:
                sutunlar[tur] = j
        if "calisma" in sutunlar and ({"tarih", "baslangic", "bitis"} & set(sutunlar)):
            return i, sutunlar
    return None, None


# ---------------------------------------------------------------- öneri ve şube eşleştirme
BIREYI_TANIMA_KODU = re.compile(r"\bB\s*\.\s*[A-ZÇĞİÖŞÜ]\s*\.\s*[A-ZÇĞİÖŞÜ]\s*\.\s*\d", re.I)


def oneri_turu(calisma, faaliyet="", aciklama="", siniflar=""):
    """Sınıf öğretmenlerinden beklenen bir işse önerilen iş türü, rehber öğretmenin kendi işiyse ''."""
    c = sade(calisma)
    f = sade(faaliyet + " " + aciklama)
    if "geribildirim" in c or "sonuc degerlendirme" in c:
        return ""  # uygulamadan sonraki adımlar rehber öğretmenin kendi işidir
    if "faaliyet raporu" in c or ("sinif rehberlik" in c and ("plan" in c or "program" in c)):
        return "Plan / rapor toplama"
    if "sinif rehberligi" in f or "tek etkinlik" in f or "sinif rehberligi" in c:
        return "Etkinlik uygulama takibi"
    if "risk harita" in c and ("sinif" in c or "s i 4" in c):
        return "Form toplama"
    if "riba" in c:
        return "Form toplama"
    if BIREYI_TANIMA_KODU.search(str(calisma or "")) and bosluk(siniflar):
        return "Form toplama"
    return ""


def _sube_anahtari(ad):
    """'AL -  9 / A' -> '9/A', '5-B' -> '5/B', 'Anasınıfı A' -> 'ANA/A'."""
    t = bosluk(ad).upper()
    if " - " in t:
        t = t.split(" - ")[-1]
    m = re.search(r"(\d{1,2})\s*[/\-.]?\s*([A-ZÇĞİÖŞÜ])\b", t)
    if m:
        return "%s/%s" % (m.group(1), m.group(2))
    if "ANA" in t:
        m = re.search(r"([A-ZÇĞİÖŞÜ])$", t)
        return "ANA/%s" % (m.group(1) if m else "")
    return t.replace(" ", "")


def subeleri_esle(siniflar_metni, subeler):
    """Plandaki SINIFLAR metnini okulun şubeleriyle eşleştirir. Dönüş: şube id listesi ya da None (bilgi yoksa)."""
    t = bosluk(siniflar_metni).upper()
    if not t or not subeler:
        return None
    anahtarlar = {_sube_anahtari(s["ad"]): s["id"] for s in subeler}
    acik = set()
    for parca in re.split(r"[,;]", t):
        m = re.search(r"(\d{1,2})\s*/\s*([A-ZÇĞİÖŞÜ])\b", parca)
        if m:
            acik.add("%s/%s" % (m.group(1), m.group(2)))
    for a, b in re.findall(r"(\d{1,2})\s*/\s*([A-ZÇĞİÖŞÜ])\b", t):
        acik.add("%s/%s" % (a, b))
    if acik:
        idler = [sid for k, sid in anahtarlar.items() if k in acik]
        return idler or None
    # Sınıf düzeyleri: '1,2,3 Sınıflar', '5/6/7/8. Sınıflar', '1-2-3 ve 4. Sınıflar'
    duzeyler = {int(x) for x in re.findall(r"\b(\d{1,2})\b", t) if 1 <= int(x) <= 12}
    idler = []
    if duzeyler:
        for s in subeler:
            m = re.match(r"\s*(\d{1,2})", _sube_anahtari(s["ad"]))
            if m and int(m.group(1)) in duzeyler:
                idler.append(s["id"])
    if "ANA" in t or "OKUL ÖNCES" in t:
        idler += [s["id"] for s in subeler if _sube_anahtari(s["ad"]).startswith("ANA")]
    return idler or None


# ---------------------------------------------------------------- okuma
def _hucre(satir, sutunlar, tur):
    j = sutunlar.get(tur)
    if j is None or j >= len(satir):
        return None
    return satir[j]


def _sayfa_kayitlari(satirlar, sutunlar, bas, sayfa_ayi, donem, uyarilar, sayfa_adi):
    kayitlar = []
    for no, satir in enumerate(satirlar[bas + 1:], start=bas + 2):
        calisma = bosluk(_hucre(satir, sutunlar, "calisma"))
        if not calisma or _sutun_turu(calisma) == "calisma":
            continue
        if sade(calisma) in ("sira", "toplam"):
            continue
        faaliyet = bosluk(_hucre(satir, sutunlar, "faaliyet"))
        aciklama = bosluk(_hucre(satir, sutunlar, "aciklama"))
        siniflar = bosluk(_hucre(satir, sutunlar, "siniflar"))
        hedef = bosluk(_hucre(satir, sutunlar, "hedef"))
        if "tarih" in sutunlar:
            b, s = tarihleri_coz(_hucre(satir, sutunlar, "tarih"))
        else:
            b, _ = tarihleri_coz(_hucre(satir, sutunlar, "baslangic"))
            _, s = tarihleri_coz(_hucre(satir, sutunlar, "bitis"))
            b = b or s
            s = s or b
        ay = sayfa_ayi or ay_bul(_hucre(satir, sutunlar, "ay"))
        tahmini = False
        if s:
            # Yanlış yazılmış yıl (ör. Ekim 2027) eğitim yılına çekilir
            dogru_yil = donem[0] if s.month >= 9 else donem[1]
            if s.year != dogru_yil and s.year in (donem[0] - 1, donem[0], donem[1], donem[1] + 1):
                uyarilar.append(("yil", s.year, dogru_yil, "%s, satır %d: '%s' çalışmasının yılı %d yazılmış, "
                                 "%d olarak alındı." % (sayfa_adi, no, calisma[:50], s.year, dogru_yil)))
                try:
                    s = s.replace(year=dogru_yil)
                    b = b.replace(year=donem[0] if b.month >= 9 else donem[1]) if b else s
                except ValueError:
                    pass
        elif ay:
            s, tahmini = ay_sonu(ay, donem), True
            uyarilar.append(("tahmin", 0, 0, "%s, satır %d: '%s' çalışmasının tarihi okunamadı; ayın son günü (%s) "
                             "önerildi." % (sayfa_adi, no, calisma[:50], s.strftime("%d.%m.%Y"))))
        else:
            if not sayfa_ayi or not (faaliyet or hedef or siniflar):
                continue  # imza, ad soyad gibi plan dışı satırlar
            uyarilar.append("%s, satır %d: '%s' çalışmasının tarihi ve ayı okunamadı, alınmadı."
                            % (sayfa_adi, no, calisma[:50]))
            continue
        kayitlar.append({"calisma": calisma, "faaliyet": faaliyet, "aciklama": aciklama, "siniflar": siniflar,
                         "hedef": hedef, "baslangic": b if b and b <= s else s, "bitis": s, "tahmini": tahmini,
                         "oneri": oneri_turu(calisma, faaliyet, aciklama, siniflar)})
    return kayitlar


def _satirlar(ws):
    return [list(r) for r in ws.iter_rows(values_only=True)]


def excel_oku(yol):
    import openpyxl
    try:
        wb = openpyxl.load_workbook(yol, data_only=True, read_only=False)
    except Exception as e:
        raise PlanOkunamadi("Excel dosyası açılamadı: %s" % e)
    sayfalar = {ad: _satirlar(wb[ad]) for ad in wb.sheetnames}
    ilk_metinler = [v for satirlar in sayfalar.values() for satir in satirlar[:6] for v in satir
                    if isinstance(v, str)]
    donem = donem_bul(ilk_metinler)
    uyarilar = []
    # 1) e-Rehberlik biçimi: ay sayfası olmayan bir sayfada başlıklı tek tablo
    aylik = {ad: AYLAR.get(sade(ad).split(" ")[0], 0) or ay_bul(ad) for ad in wb.sheetnames}
    aylik = {ad: ay for ad, ay in aylik.items() if ay and not re.fullmatch(r"\s*\d+\s*", ad)}
    tablo_sayfalari = []
    for ad, satirlar in sayfalar.items():
        if ad in aylik:
            continue
        bas, sutunlar = _baslik_satiri(satirlar)
        if bas is not None and ("baslangic" in sutunlar or "bitis" in sutunlar or "ay" in sutunlar):
            tablo_sayfalari.append((ad, bas, sutunlar))
    okul = ""
    if tablo_sayfalari:
        bicim = "e-Rehberlik planı"
        if not donem:
            yillar = []
            for ad, bas, sutunlar in tablo_sayfalari:
                for satir in sayfalar[ad][bas + 1:]:
                    _, s = tarihleri_coz(_hucre(satir, sutunlar, "bitis") or _hucre(satir, sutunlar, "baslangic"))
                    if s:
                        yillar.append(s.year if s.month >= 9 else s.year - 1)
            donem = (min(yillar), min(yillar) + 1) if yillar else varsayilan_donem()
        kayitlar = []
        for ad, bas, sutunlar in tablo_sayfalari:
            kayitlar += _sayfa_kayitlari(sayfalar[ad], sutunlar, bas, 0, donem, uyarilar, ad)
            if not okul:
                for satir in sayfalar[ad][bas + 1:bas + 4]:
                    k = bosluk(_hucre(satir, sutunlar, "kurum"))
                    if k:
                        okul = k
                        break
        if not okul:
            for v in ilk_metinler:
                m = re.match(r"\s*(.+?)\s+20\d{2}\s*-\s*20\d{2}", v)
                if m and "egitim" in sade(v):
                    okul = bosluk(m.group(1))
                    break
    else:
        # 2) Çerçeve plan: ay sayfaları
        bicim = "Çerçeve plan"
        donem = donem or varsayilan_donem()
        kayitlar = []
        for ad, ay in aylik.items():
            bas, sutunlar = _baslik_satiri(sayfalar[ad])
            if bas is None:
                if any(any(v not in (None, "") for v in satir) for satir in sayfalar[ad][4:]):
                    uyarilar.append("%s sayfasında plan tablosunun başlığı bulunamadı, bu sayfa alınmadı." % bosluk(ad))
                continue
            kayitlar += _sayfa_kayitlari(sayfalar[ad], sutunlar, bas, ay, donem, uyarilar, bosluk(ad))
    if not kayitlar:
        raise PlanOkunamadi("Dosyada yıllık plan tablosu bulunamadı. e-Rehberlik'ten indirilen Excel planı ya da "
                            "Yıllık Çerçeve Plan şablonuyla hazırlanmış plan yüklenmelidir. Taranmış (resim) "
                            "dosyalar okunamaz. Şablon, Form Kütüphanesi'nde 'Yıllık Çerçeve Plan Şablonu' adıyla "
                            "bulunur.")
    return {"bicim": bicim, "okul": okul, "donem": donem, "kayitlar": kayitlar, "uyarilar": uyarilar}


def pdf_metin_var_mi(yol):
    try:
        import pdfplumber
        with pdfplumber.open(yol) as pdf:
            metin = " ".join((p.extract_text() or "") for p in pdf.pages[:3])
        return len(re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]{3,}", metin)) > 30
    except Exception:
        return False


def plani_oku(yol):
    """Dönüş: {'bicim', 'okul', 'donem': (y1, y2), 'kayitlar': [...], 'uyarilar': [...]}.
    Her kayıt: calisma, faaliyet, aciklama, siniflar, hedef, baslangic (date), bitis (date), tahmini (bool),
    oneri (iş türü önerisi ya da ''), anahtar (yeniden yüklemede aynı çalışmayı tanımak için)."""
    uz = os.path.splitext(yol)[1].lower()
    if uz in (".xlsx", ".xlsm"):
        sonuc = excel_oku(yol)
    elif uz == ".xls":
        raise PlanOkunamadi("Eski Excel biçimi (.xls) okunamıyor. Dosyayı Excel'de açıp 'Farklı kaydet' ile "
                            "'Excel Çalışma Kitabı (.xlsx)' olarak kaydedin ve onu yükleyin.")
    elif uz == ".pdf":
        if pdf_metin_var_mi(yol):
            raise PlanOkunamadi("PDF planlar okunamıyor. e-Rehberlik'ten planın Excel hâlini indirip yükleyin.")
        raise PlanOkunamadi("Bu PDF taranmış (resim) bir dosya; içindeki yazılar okunamaz. Planın Excel hâlini "
                            "(e-Rehberlik'ten indirilen ya da Yıllık Çerçeve Plan şablonuyla hazırlanmış) yükleyin. "
                            "Şablon, Form Kütüphanesi'nde 'Yıllık Çerçeve Plan Şablonu' adıyla bulunur.")
    else:
        raise PlanOkunamadi("Bu dosya türü okunamıyor. Planın Excel (.xlsx) hâlini yükleyin.")
    sonuc["uyarilar"] = uyarilari_topla(sonuc["uyarilar"])
    sayac = {}
    for k in sorted(sonuc["kayitlar"], key=lambda k: (k["bitis"], k["calisma"])):
        temel = "|".join((sade(k["calisma"])[:80], sade(k["faaliyet"] or k["aciklama"])[:40],
                          sade(k["siniflar"])[:60]))
        sayac[temel] = sayac.get(temel, 0) + 1
        k["anahtar"] = temel + ("#%d" % sayac[temel] if sayac[temel] > 1 else "")
    sonuc["kayitlar"].sort(key=lambda k: (k["bitis"], k["calisma"]))
    return sonuc


def uyarilari_topla(uyarilar, en_cok=3):
    """Aynı türden çok sayıda uyarıyı tek satırda özetler."""
    duz, gruplar = [], {}
    for u in uyarilar:
        if isinstance(u, tuple):
            gruplar.setdefault(u[:3], []).append(u[3])
        else:
            duz.append(u)
    for (tur, eski, yeni), liste in gruplar.items():
        if len(liste) <= en_cok:
            duz.extend(liste)
        elif tur == "yil":
            duz.append("%d çalışmanın yılı %d yazılmış (geçen yılın planından kalmış olabilir); hepsi %d olarak alındı."
                       % (len(liste), eski, yeni))
        else:
            duz.append("%d çalışmanın tarihi okunamadı; her biri için planlandığı ayın son günü önerildi. "
                       "Tarihleri önizlemede düzeltebilirsiniz." % len(liste))
    return duz


def kayit_aciklamasi(k):
    """Takvim kaydının açıklama metni."""
    parcalar = []
    if k.get("baslangic") and k["baslangic"] != k["bitis"]:
        parcalar.append("Planlanan tarih: %s - %s" % (k["baslangic"].strftime("%d.%m.%Y"),
                                                      k["bitis"].strftime("%d.%m.%Y")))
    for etiket, alan in (("Faaliyet", "faaliyet"), ("Açıklama", "aciklama"), ("Hedef", "hedef"),
                         ("Sınıflar", "siniflar")):
        if k.get(alan):
            parcalar.append("%s: %s" % (etiket, k[alan]))
    if k.get("tahmini"):
        parcalar.append("Planda tarih okunamadığı için ayın son günü yazıldı.")
    return ". ".join(parcalar)
