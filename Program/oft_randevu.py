# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - rehberlik servisi randevuları (öğrenci, veli, öğretmen görüşmeleri).

Öğrenci listesi Excel'den (e-Okul ya da okulun listesi) ya da elle eklenir; veli adı ve telefonları da tutulur.
Öğretmenler Okul Bilgileri'ndeki öğretmen listesinden seçilir.
Her randevu 'Randevu' kaynaklı bir takvim kaydıyla Yaklaşan İşler'e ve hatırlatmalara girer (anahtar ran|<id>):
bir gün önce ve randevu günü hatırlatılır. Randevu günü geçip durumu işaretlenmezse ya da görüşme yapılıp
e-Rehberlik'e işlenmezse (ayar açıksa) her gün hatırlatılır.
"""
import datetime
import os

import oft_cekirdek as C
import oft_ozel as OZ

KAYNAK = "Randevu"
TURLER = [("ogrenci", "Öğrenci"), ("veli", "Veli"), ("ogretmen", "Öğretmen"), ("diger", "Diğer")]
TUR_ADI = dict(TURLER)
DURUMLAR = ["Planlandı", "Yapıldı", "Gelmedi", "İptal"]
KONULAR = ["Bireysel görüşme", "Veli görüşmesi", "Öğretmen görüşmesi", "Akademik (ders başarısı, sınav)",
           "Sosyal-duygusal", "Kariyer / meslek seçimi", "Davranış / uyum", "Devamsızlık", "Özel eğitim / RAM",
           "Diğer"]
VARSAYILAN_YER = "Rehberlik servisi"
VARSAYILAN_SURE = 40

KVKK_BILGI = ("Görüşme notları öğrencilere ait özel bilgiler içerebilir. Program bu bilgileri yalnızca bu bilgisayarda "
              "ve yedeklerinizde saklar, internete göndermez. WhatsApp mesajlarına görüşme notu ve konu ayrıntısı "
              "yazılmaz; yalnızca tarih, saat ve yer gönderilir.")

SEMA = """
CREATE TABLE IF NOT EXISTS okul_ogrencileri (
    id INTEGER PRIMARY KEY, ogrenci_no TEXT DEFAULT '', ad TEXT NOT NULL, sinif TEXT DEFAULT '',
    veli_adi TEXT DEFAULT '', veli_tel TEXT DEFAULT '', ogrenci_tel TEXT DEFAULT '', guncelleme TEXT);
CREATE TABLE IF NOT EXISTS randevular (
    id INTEGER PRIMARY KEY, tur TEXT NOT NULL, ogrenci_id INTEGER, ogretmen_id INTEGER, kisi_adi TEXT DEFAULT '',
    telefon TEXT DEFAULT '', tarih TEXT NOT NULL, saat TEXT DEFAULT '', sure INTEGER DEFAULT 40, yer TEXT DEFAULT '',
    konu TEXT DEFAULT '', durum TEXT DEFAULT 'Planlandı', notlar TEXT DEFAULT '', erehberlik INTEGER DEFAULT 0,
    bildirim TEXT, hatirlatma TEXT, olusma TEXT);
"""

BASLIKLAR = {"ogrencino": "ogrenci_no", "okulno": "ogrenci_no", "no": "ogrenci_no", "numara": "ogrenci_no",
             "ogrencinumarasi": "ogrenci_no", "okulnumarasi": "ogrenci_no",
             "adisoyadi": "ad", "adsoyad": "ad", "adisoyad": "ad", "ogrenciadisoyadi": "ad", "ogrenci": "ad",
             "adi": "adi", "ad": "adi", "soyadi": "soyadi", "soyad": "soyadi",
             "sinifi": "sinif", "sinif": "sinif", "sinifsube": "sinif", "sinifisubesi": "sinif",
             "subesi": "sube", "sube": "sube",
             "veliadisoyadi": "veli_adi", "veliadi": "veli_adi", "velisi": "veli_adi", "veli": "veli_adi",
             "veliadsoyad": "veli_adi",
             "velitelefonu": "veli_tel", "velitel": "veli_tel", "velicep": "veli_tel", "velicepteli": "veli_tel",
             "velicepno": "veli_tel", "velitelefon": "veli_tel", "telefon": "veli_tel", "tel": "veli_tel",
             "ceptelefonu": "veli_tel", "iletisim": "veli_tel",
             "ogrencitelefonu": "ogrenci_tel", "ogrencitel": "ogrenci_tel", "ogrencicep": "ogrenci_tel"}

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
         "Aralık"]


def hazirla(veri):
    with veri.kilit:
        veri.db.executescript(SEMA)
        veri.db.commit()


def tarih_metni(iso, gunlu=True):
    try:
        t = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return "%d %s %d%s" % (t.day, AYLAR[t.month - 1], t.year, (" " + GUNLER[t.weekday()]) if gunlu else "")


# ---------------------------------------------------------------- öğrenci listesi
def okul_ogrencileri(veri):
    hazirla(veri)
    return sorted(veri.sorgu("SELECT * FROM okul_ogrencileri"),
                  key=lambda o: (C.sube_sira_anahtari(o["sinif"]) if o["sinif"] else (), C.tr_sira(o["ad"])))


def okul_ogrencisi(veri, oid):
    return veri.tek("SELECT * FROM okul_ogrencileri WHERE id=?", (oid,)) if oid else None


SINIFSIZ = "Sınıfı girilmemiş"


def siniflar(ogrenciler):
    """Öğrenci listesindeki sınıflar (sıralı) ve öğrenci sayıları: [(sınıf, sayı)]."""
    sayac = {}
    for o in ogrenciler:
        k = (o["sinif"] or "").strip() or SINIFSIZ
        sayac[k] = sayac.get(k, 0) + 1
    return sorted(sayac.items(), key=lambda x: (x[0] == SINIFSIZ, C.sube_sira_anahtari(x[0])))


def ogrenci_suz(ogrenciler, sinif=None, aranan=""):
    """sinif: None = bütün sınıflar; aranan: ad, numara (sınıf seçilmediyse sınıf da) içinde geçen metin."""
    aranan = C.katla(aranan or "")
    sonuc = []
    for o in ogrenciler:
        osinif = (o["sinif"] or "").strip() or SINIFSIZ
        if sinif is not None and C.katla(osinif) != C.katla(sinif):
            continue
        if aranan and aranan not in C.katla("%s %s %s" % (o["ad"], o["ogrenci_no"], "" if sinif else o["sinif"])):
            continue
        sonuc.append(o)
    return sonuc


def ogrenci_kaydet(veri, bilgi, oid=None):
    hazirla(veri)
    alanlar = ("ogrenci_no", "ad", "sinif", "veli_adi", "veli_tel", "ogrenci_tel")
    degerler = [str(bilgi.get(a) or "").strip() for a in alanlar]
    if oid:
        veri.calistir("UPDATE okul_ogrencileri SET %s, guncelleme=? WHERE id=?" % ", ".join("%s=?" % a for a in alanlar),
                      degerler + [C.simdi_iso(), oid])
        return oid
    return veri.calistir("INSERT INTO okul_ogrencileri (%s, guncelleme) VALUES (?,?,?,?,?,?,?)" % ", ".join(alanlar),
                         degerler + [C.simdi_iso()]).lastrowid


def ogrenci_sil(veri, oid):
    veri.calistir("DELETE FROM okul_ogrencileri WHERE id=?", (oid,))


def _baslik_alani(baslik):
    """Başlığı alana çevirir; tam eşleşme yoksa 'Veli Cep Telefonu', 'Velinin Adı Soyadı' gibi yazımları da tanır."""
    t = OZ._sade(baslik)
    if t in BASLIKLAR:
        return BASLIKLAR[t]
    tel = "tel" in t or "cep" in t or "gsm" in t
    if "veli" in t or "anne" in t or "baba" in t:
        return "veli_tel" if tel else ("veli_adi" if "ad" in t else None)
    if "ogrenci" in t and tel:
        return "ogrenci_tel"
    return None


def ogrenci_listesini_oku(yol):
    """Okulun öğrenci listesi (Excel, e-Okul çıktısı). Dönüş: [{ogrenci_no, ad, sinif, veli_adi, veli_tel, ogrenci_tel}]"""
    try:
        sayfalar = OZ._tablo_satirlari(yol)
    except OZ.ListeOkunamadi:
        raise
    except Exception as e:
        raise OZ.ListeOkunamadi("Dosya açılamadı: %s" % e)
    for satirlar in sayfalar:
        for i, satir in enumerate(satirlar[:20]):
            sutunlar = {}
            for j, v in enumerate(satir):
                alan = _baslik_alani(v) if isinstance(v, str) else None
                if alan and alan not in sutunlar:
                    sutunlar[alan] = j
            if not ("ad" in sutunlar or ("adi" in sutunlar and "soyadi" in sutunlar)):
                continue
            liste = []
            for r in satirlar[i + 1:]:
                def al(alan):
                    j = sutunlar.get(alan)
                    return r[j] if j is not None and j < len(r) else None
                ad = OZ.metin(al("ad")) if "ad" in sutunlar else ("%s %s" % (OZ.metin(al("adi")),
                                                                              OZ.metin(al("soyadi")))).strip()
                if not ad or len(ad) < 3 or OZ._sade(ad) in ("adisoyadi", "toplam"):
                    continue
                sinif = OZ.sinif_sade(OZ.metin(al("sinif")))
                if al("sube") and "/" not in sinif:
                    sinif = ("%s/%s" % (sinif, OZ.metin(al("sube")))).strip("/")
                liste.append({"ogrenci_no": OZ.metin(al("ogrenci_no")), "ad": ad, "sinif": sinif,
                              "veli_adi": OZ.metin(al("veli_adi")), "veli_tel": OZ.metin(al("veli_tel")),
                              "ogrenci_tel": OZ.metin(al("ogrenci_tel"))})
            if liste:
                return liste
    raise OZ.ListeOkunamadi("Dosyada öğrenci listesi bulunamadı. Listede en az 'Adı Soyadı' (ya da 'Adı' ve "
                            "'Soyadı') sütunu olmalıdır. 'Örnek Excel' düğmesiyle örnek liste alabilirsiniz.")


def ogrenci_listesini_aktar(veri, gelenler):
    """Okul numarası ya da ad soyaddan eşleştirir; var olanların boş olmayan bilgileri güncellenir.
    Dönüş: (eklenen, güncellenen)"""
    hazirla(veri)
    mevcut = okul_ogrencileri(veri)
    eklenen = guncellenen = 0
    for o in gelenler:
        m = OZ._eslestir(mevcut, o)
        if m:
            bilgi = dict(m)
            for a, v in o.items():
                if v:
                    bilgi[a] = v
            ogrenci_kaydet(veri, bilgi, m["id"])
            guncellenen += 1
        else:
            ogrenci_kaydet(veri, o)
            eklenen += 1
            mevcut = okul_ogrencileri(veri)
    return eklenen, guncellenen


def ornek_excel(yol):
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Öğrenciler"
    ws.append(["Okul No", "Adı Soyadı", "Sınıfı", "Veli Adı Soyadı", "Veli Telefonu", "Öğrenci Telefonu"])
    ws.append([125, "Ali Yılmaz", "5/A", "Ayşe Yılmaz", "0505 123 45 67", ""])
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, w in zip("ABCDEF", (10, 26, 8, 26, 18, 18)):
        ws.column_dimensions[col].width = w
    wb.save(yol)


def sinif_ogretmeni(veri, sinif):
    """Öğrencinin şubesinin sınıf (rehber) öğretmeni: {ad_soyad, telefon, id} ya da None."""
    if not sinif:
        return None
    hedef = C.katla(sinif)
    for s in veri.subeler():
        if C.katla(s["ad"]) == hedef and s["ogretmen_id"]:
            return {"id": s["ogretmen_id"], "ad_soyad": s["ogretmen"], "telefon": s["telefon"]}
    return None


# ---------------------------------------------------------------- randevular
def randevu(veri, rid):
    r = veri.tek("SELECT * FROM randevular WHERE id=?", (rid,))
    return _zenginlestir(veri, r) if r else None


def _zenginlestir(veri, r):
    """Kişi adı, sınıf ve telefonları öğrenci/öğretmen kaydından tamamlar."""
    r = dict(r)
    r["sinif"] = ""
    o = okul_ogrencisi(veri, r["ogrenci_id"])
    if o:
        r["ogrenci_adi"], r["sinif"] = o["ad"], o["sinif"]
        r["ogrenci_tel"], r["veli_adi"], r["veli_tel"] = o["ogrenci_tel"], o["veli_adi"], o["veli_tel"]
    if r["tur"] == "ogretmen" and r["ogretmen_id"]:
        t = veri.ogretmen(r["ogretmen_id"])
        if t:
            r["kisi_adi"], r["telefon"] = t["ad_soyad"], t["telefon"] or r["telefon"]
    return r


def kisi_metni(r):
    """Listede görünen: 'Ali Yılmaz (5/A)', 'Ayşe Yılmaz (Ali Yılmaz'ın velisi, 5/A)'"""
    sinif = (", %s" % r["sinif"]) if r.get("sinif") else ""
    if r["tur"] == "ogrenci":
        return "%s%s" % (r.get("ogrenci_adi") or r["kisi_adi"], (" (%s)" % r["sinif"]) if r.get("sinif") else "")
    if r["tur"] == "veli":
        return "%s (%s velisi%s)" % (r["kisi_adi"] or "Veli", r.get("ogrenci_adi") or "öğrencinin", sinif)
    if r["tur"] == "ogretmen":
        return "%s (öğretmen)" % r["kisi_adi"]
    return r["kisi_adi"]


def randevular(veri, bas=None, bit=None):
    hazirla(veri)
    sql, args = "SELECT * FROM randevular WHERE 1=1", []
    if bas:
        sql += " AND tarih>=?"
        args.append(bas)
    if bit:
        sql += " AND tarih<=?"
        args.append(bit)
    return [_zenginlestir(veri, r) for r in veri.sorgu(sql + " ORDER BY tarih, saat", args)]


def randevu_kaydet(veri, bilgi, rid=None):
    hazirla(veri)
    alanlar = ("tur", "ogrenci_id", "ogretmen_id", "kisi_adi", "telefon", "tarih", "saat", "sure", "yer", "konu",
               "notlar")
    degerler = [bilgi.get(a) for a in alanlar]
    if rid:
        eski = veri.tek("SELECT tarih, saat FROM randevular WHERE id=?", (rid,))
        veri.calistir("UPDATE randevular SET %s WHERE id=?" % ", ".join("%s=?" % a for a in alanlar), degerler + [rid])
        if eski and (eski["tarih"], eski["saat"]) != (bilgi.get("tarih"), bilgi.get("saat")):
            veri.calistir("UPDATE randevular SET bildirim=NULL, hatirlatma=NULL, durum='Planlandı' WHERE id=?", (rid,))
    else:
        rid = veri.calistir("INSERT INTO randevular (%s, durum, olusma) VALUES (%s,?,?)"
                            % (", ".join(alanlar), ",".join("?" * len(alanlar))),
                            degerler + ["Planlandı", C.simdi_iso()]).lastrowid
    takvimi_esitle(veri)
    return rid


def durum_yaz(veri, rid, durum, notlar=None):
    veri.calistir("UPDATE randevular SET durum=? WHERE id=?", (durum, rid))
    if notlar is not None:
        veri.calistir("UPDATE randevular SET notlar=? WHERE id=?", (notlar, rid))
    takvimi_esitle(veri)


def erehberlik_yaz(veri, rid, islendi=True):
    veri.calistir("UPDATE randevular SET erehberlik=? WHERE id=?", (1 if islendi else 0, rid))
    takvimi_esitle(veri)


def bildirim_yaz(veri, rid, alan="bildirim"):
    veri.calistir("UPDATE randevular SET %s=? WHERE id=?" % alan, (C.simdi_iso(), rid))


def randevu_sil(veri, rid):
    veri.calistir("DELETE FROM takvim WHERE kaynak=? AND anahtar=?", (KAYNAK, "ran|%d" % rid))
    veri.calistir("DELETE FROM randevular WHERE id=?", (rid,))


def gun_secenekleri(veri, secili=None, ileri=90, geri=14, haric=None):
    """Randevu günü seçimi: bugünden itibaren hafta içi günler (ileri gün sayısı kadar), sonra geçmiş günler.
    Her günün yanında o günkü planlı randevu sayısı. Dönüş: [(iso, etiket)]"""
    bugun = datetime.date.today()
    sayilar = {}
    for r in veri.sorgu("SELECT tarih FROM randevular WHERE durum='Planlandı' AND tarih>=? AND id!=?",
                        ((bugun - datetime.timedelta(days=geri)).isoformat(), haric or 0)):
        sayilar[r["tarih"]] = sayilar.get(r["tarih"], 0) + 1

    def etiket(g, ek=""):
        ad = "Bugün" if g == bugun else ("Yarın" if g == bugun + datetime.timedelta(days=1) else "")
        n = sayilar.get(g.isoformat(), 0)
        return "%s%s%s%s" % ((ad + ", ") if ad else "", tarih_metni(g.isoformat()),
                             (" (%d randevu)" % n) if n else "", ek)
    liste = []
    for i in range(ileri + 1):
        g = bugun + datetime.timedelta(days=i)
        if g.weekday() < 5 or (secili and g.isoformat() == secili):
            liste.append((g.isoformat(), etiket(g)))
    for i in range(1, geri + 1):
        g = bugun - datetime.timedelta(days=i)
        if g.weekday() < 5 or (secili and g.isoformat() == secili):
            liste.append((g.isoformat(), etiket(g, " - geçmiş tarih")))
    if secili and secili not in [x[0] for x in liste]:
        liste.insert(0, (secili, etiket(datetime.date.fromisoformat(secili),
                                         " - kayıtlı tarih" if secili >= bugun.isoformat() else " - geçmiş tarih")))
    return liste


def saat_secenekleri(veri, tarih, bas="08:00", bit="17:30", adim=None, haric=None):
    """Gün içindeki saatler; dolu saatlerin yanında kiminle olduğu yazar. Dönüş: [(saat, etiket)]"""
    adim = adim or int(veri.ayar("ran_saat_adimi", "10") or 10)
    dolu = {}
    if tarih:
        for r in randevular(veri, tarih, tarih):
            if r["durum"] == "Planlandı" and r["id"] != haric and _dakika(r["saat"]) is not None:
                b = _dakika(r["saat"])
                for m in range(b, b + (r["sure"] or VARSAYILAN_SURE), 1):
                    dolu.setdefault(m, kisi_metni(r))
    liste = []
    m, son = _dakika(bas), _dakika(bit)
    while m <= son:
        saat = "%02d:%02d" % (m // 60, m % 60)
        liste.append((saat, "%s - dolu: %s" % (saat, dolu[m]) if m in dolu else saat))
        m += adim
    return liste


def _dakika(saat):
    try:
        s, d = [int(x) for x in str(saat).split(":")[:2]]
        return s * 60 + d
    except (TypeError, ValueError):
        return None


def cakisanlar(veri, tarih, saat, sure, haric=None):
    """Aynı gün süresi çakışan planlı randevular."""
    bas = _dakika(saat)
    if bas is None:
        return []
    sonuc = []
    for r in randevular(veri, tarih, tarih):
        if r["id"] == haric or r["durum"] != "Planlandı":
            continue
        b2 = _dakika(r["saat"])
        if b2 is None:
            continue
        if bas < b2 + (r["sure"] or VARSAYILAN_SURE) and b2 < bas + (sure or VARSAYILAN_SURE):
            sonuc.append(r)
    return sonuc


def erehberlik_takibi(veri):
    return veri.ayar("ran_erehberlik", "1") == "1"


@C.otomatik
def takvimi_esitle(veri):
    """Planlanan randevular ve (ayar açıksa) e-Rehberlik'e işlenmemiş görüşmeler için takvim kayıtları."""
    hazirla(veri)
    takip = erehberlik_takibi(veri)
    mevcut = {k["anahtar"]: k for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak=?", (KAYNAK,))}
    istenen = set()
    for r in randevular(veri):
        a = "ran|%d" % r["id"]
        kisi = kisi_metni(r)
        if r["durum"] == "Planlandı":
            ad = "Randevu %s - %s" % (r["saat"] or "", kisi)
            aciklama = ("%s%s, %s. Konu: %s. Görüşmeden sonra Randevular sayfasında durumunu işaretleyin."
                        % (tarih_metni(r["tarih"]), (" saat " + r["saat"]) if r["saat"] else "",
                           r["yer"] or VARSAYILAN_YER, r["konu"] or "-"))
            tamam = 0
        elif r["durum"] == "Yapıldı" and takip and not r["erehberlik"]:
            ad = "Görüşmeyi e-Rehberlik'e işleyin - %s" % kisi
            aciklama = ("%s tarihinde yapılan görüşme (%s) e-Rehberlik'e işlenmedi. İşleyince Randevular sayfasında "
                        "'e-Rehberlik'e işlendi' düğmesine basın." % (tarih_metni(r["tarih"], False), r["konu"] or "-"))
            tamam = 0
        else:
            if a in mevcut and not mevcut[a]["tamam"]:
                veri.takvim_tamam(mevcut[a]["id"], True)
            istenen.add(a)
            continue
        istenen.add(a)
        bas = (datetime.date.fromisoformat(r["tarih"]) - datetime.timedelta(days=1)).isoformat()
        k = mevcut.get(a)
        if k:
            if (k["ad"], k["tarih"], k["aciklama"], k["baslangic"], k["tamam"]) != (ad, r["tarih"], aciklama, bas, tamam):
                veri.calistir("UPDATE takvim SET ad=?, tarih=?, aciklama=?, baslangic=?, tamam=?, tamam_tarihi=NULL "
                              "WHERE id=?", (ad, r["tarih"], aciklama, bas, tamam, k["id"]))
        else:
            veri.calistir("INSERT INTO takvim (ad, tarih, aciklama, kaynak, anahtar, baslangic) VALUES (?,?,?,?,?,?)",
                          (ad, r["tarih"], aciklama, KAYNAK, a, bas))
    for a, k in mevcut.items():
        if a not in istenen:
            veri.calistir("DELETE FROM takvim WHERE id=?", (k["id"],))


# ---------------------------------------------------------------- mesajlar
def _okul_imza(veri):
    rehber = veri.ayar("rehber_adi")
    okul = veri.ayar("okul_adi")
    if rehber:
        return "\n%s - %s Rehber Öğretmeni" % (rehber, okul) if okul else "\n" + rehber
    return ""


def _zaman(r):
    return "Tarih: %s%s\nYer: %s" % (tarih_metni(r["tarih"]), ("\nSaat: %s" % r["saat"]) if r["saat"] else "",
                                     r["yer"] or VARSAYILAN_YER)


def bildirim_alicilari(veri, r, hatirlatma=False):
    """Randevu bilgisinin gidebileceği kişiler ve her birine kendi mesajı.
    hatirlatma: False = randevu bilgisi, True = ertesi günkü randevunun hatırlatması,
    "bugun" = randevu günü kişi gelmediğinde (ya da gelmeden önce) yeniden hatırlatma.
    Konu ve görüşme notu mesaja yazılmaz (kişisel veri)."""
    alicilar = []
    imza = _okul_imza(veri)
    zaman = _zaman(r)
    ogr = r.get("ogrenci_adi") or ""
    bugun = hatirlatma == "bugun"
    on = "Hatırlatma: " if hatirlatma else ""
    ne_zaman = "bugün" if bugun else ("yarın" if hatirlatma else "aşağıdaki tarihte")
    bekliyoruz = "\nSizi rehberlik servisinde bekliyoruz." if bugun else ""
    if r["tur"] == "ogrenci":
        veli = r.get("veli_adi") or "Veli"
        if r.get("veli_tel"):
            alicilar.append({"ad": veli, "telefon": r["veli_tel"], "sube": "Veli", "secili": not bugun,
                             "mesaj": "Sayın %s,\n%sÖğrenciniz %s ile rehberlik servisinde %s görüşme yapılacaktır.\n"
                                      "%s\nBilgilerinize sunarım.%s" % (veli, on, ogr, ne_zaman, zaman, imza)})
        if r.get("ogrenci_tel"):
            alicilar.append({"ad": ogr, "telefon": r["ogrenci_tel"], "sube": "Öğrenci", "secili": bugun,
                             "mesaj": "Merhaba %s,\n%sRehberlik servisinde %s seninle görüşmemiz var.%s\n%s%s"
                                      % (ogr, on, ne_zaman, "\nSeni bekliyorum." if bugun else "", zaman, imza)})
        ogt = sinif_ogretmeni(veri, r.get("sinif"))
        if ogt and ogt["telefon"]:
            if bugun:
                metin_ = ("Sayın %s,\n%s sınıfınızdaki %s öğrencisinin bugün rehberlik servisinde görüşmesi vardı; "
                          "öğrenci henüz gelmedi. Uygunsa öğrenciyi rehberlik servisine göndermenizi rica ederim.\n%s%s"
                          % (ogt["ad_soyad"], r["sinif"], ogr, zaman, imza))
            else:
                metin_ = ("Sayın %s,\n%s%s sınıfınızdaki %s öğrencisinin rehberlik servisinde %s görüşmesi "
                          "vardır. Öğrencinin belirtilen saatte gelmesini rica ederim.\n%s%s"
                          % (ogt["ad_soyad"], on, r["sinif"], ogr, "yarın" if hatirlatma else "", zaman, imza))
            alicilar.append({"ad": ogt["ad_soyad"], "telefon": ogt["telefon"], "sube": "Sınıf öğretmeni",
                             "ogretmen_id": ogt["id"], "mesaj": metin_})
    elif r["tur"] == "veli":
        kisi = r["kisi_adi"] or "Veli"
        alicilar.append({"ad": kisi, "telefon": r["telefon"] or r.get("veli_tel") or "", "sube": "Veli",
                         "mesaj": "Sayın %s,\n%sÖğrenciniz %s ile ilgili görüşmek üzere rehberlik servisinde %s "
                                  "randevunuz vardır.%s\n%s\nGelemeyecekseniz lütfen haber veriniz.%s"
                                  % (kisi, on, ogr, ne_zaman, bekliyoruz, zaman, imza)})
    else:
        alicilar.append({"ad": r["kisi_adi"], "telefon": r["telefon"] or "", "sube": TUR_ADI.get(r["tur"], ""),
                         "ogretmen_id": r.get("ogretmen_id"),
                         "mesaj": "Sayın %s,\n%sRehberlik servisinde %s görüşme randevunuz vardır.%s\n%s%s"
                                  % (r["kisi_adi"], on, ne_zaman, bekliyoruz, zaman, imza)})
    for a in alicilar:
        a["mesaj"] = a["mesaj"].replace("  ", " ").replace(" görüşmesi vardır", " görüşmesi vardır")
        a["secili"] = a.get("secili", True) and bool(C.numara_temizle(a["telefon"]))
        a["randevu_id"] = r["id"]
    return alicilar


def degisiklik_alicilari(veri, r, tur, eski=None):
    """Erteleme ya da iptal bildirimi. tur: 'ertele' | 'iptal'; eski: ertelemede eski {'tarih','saat'}.
    Alıcılar randevu bildirimiyle aynı kişilerdir."""
    imza = _okul_imza(veri)
    ogr = r.get("ogrenci_adi") or ""
    eski = eski or {"tarih": r["tarih"], "saat": r["saat"]}
    eski_metin = "%s%s" % (tarih_metni(eski["tarih"]), (" saat " + eski["saat"]) if eski.get("saat") else "")
    alicilar = bildirim_alicilari(veri, r)
    for a in alicilar:
        if a["sube"] == "Sınıf öğretmeni":
            konu = "%s sınıfınızdaki %s öğrencisinin rehberlik servisindeki görüşmesi" % (r.get("sinif") or "", ogr)
        elif a["sube"] == "Öğrenci":
            konu = "Rehberlik servisinde seninle yapacağımız görüşme"
        elif r["tur"] == "ogrenci":
            konu = "Öğrenciniz %s ile rehberlik servisinde yapılacak görüşme" % ogr
        else:
            konu = "Rehberlik servisindeki randevunuz"
        hitap = ("Merhaba %s," if a["sube"] == "Öğrenci" else "Sayın %s,") % a["ad"]
        if tur == "ertele":
            a["mesaj"] = ("%s\n%s ertelenmiştir.\nEski tarih: %s\nYeni %s\nAnlayışınız için teşekkür ederim.%s"
                          % (hitap, konu, eski_metin, _zaman(r).replace("Tarih:", "tarih:", 1), imza))
        else:
            a["mesaj"] = ("%s\n%s tarihli %s iptal edilmiştir. Yeni bir randevu gerekirse ayrıca bilgi "
                          "verilecektir.%s" % (hitap, eski_metin, konu[0].lower() + konu[1:], imza))
    return alicilar


def ertele(veri, rid, tarih, saat, neden=""):
    """Randevuyu yeni tarihe taşır; eski tarih notlara yazılır. Dönüş: eski {'tarih','saat'}."""
    r = veri.tek("SELECT * FROM randevular WHERE id=?", (rid,))
    eski = {"tarih": r["tarih"], "saat": r["saat"]}
    not_ = "Ertelendi: %s%s%s" % (datetime.date.fromisoformat(r["tarih"]).strftime("%d.%m.%Y"),
                                  (" " + r["saat"]) if r["saat"] else "", (" (%s)" % neden) if neden else "")
    notlar = ((r["notlar"] + "\n") if r["notlar"] else "") + not_
    veri.calistir("UPDATE randevular SET tarih=?, saat=?, durum='Planlandı', bildirim=NULL, hatirlatma=NULL, notlar=? "
                  "WHERE id=?", (tarih, saat, notlar, rid))
    takvimi_esitle(veri)
    return eski


# ---------------------------------------------------------------- dışa aktarma
def excele_aktar(veri, liste, yol):
    """Görüşme kayıtları (rehberlik servisi randevu defteri)."""
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Randevular"
    ws.append(["Tarih", "Saat", "Süre (dk)", "Kiminle", "Adı Soyadı", "Öğrenci", "Sınıf", "Konu", "Yer", "Durum",
               "e-Rehberlik'e işlendi", "Not"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in liste:
        ws.append([datetime.date.fromisoformat(r["tarih"]).strftime("%d.%m.%Y"), r["saat"], r["sure"],
                   TUR_ADI.get(r["tur"], ""), r["kisi_adi"] or r.get("ogrenci_adi") or "", r.get("ogrenci_adi") or "",
                   r.get("sinif") or "", r["konu"], r["yer"], r["durum"], "Evet" if r["erehberlik"] else "Hayır",
                   r["notlar"]])
    for col, w in zip("ABCDEFGHIJKL", (12, 7, 9, 10, 24, 24, 8, 26, 18, 11, 12, 50)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    wb.save(yol)
    return yol
