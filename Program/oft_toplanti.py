# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - kurul toplantıları ve tutanakları.

Okulda rehber öğretmenin yürüttüğü üç kurul için yılda üç toplantı izlenir:
  - Rehberlik ve Psikolojik Danışma Hizmetleri Yürütme Komisyonu (RPD Yönetmeliği 14.08.2020/31213):
    birinci ve ikinci dönemin ilk ayı ile ders yılının son ayında, yılda en az üç kez toplanır.
  - BEP Geliştirme Birimi (Özel Eğitim Hizmetleri Yönetmeliği)
  - Okul Psikososyal Destek Ekibi
Her toplantının hazır gündemi vardır; öğretmen tarih, saat ve yeri belirler, üyelere WhatsApp ile davet gönderir,
toplantıdan sonra katılanları ve her gündem maddesinin kararını yazar, program imza tablolu Word tutanağını hazırlar.
Toplantılar 'Toplantı' kaynaklı takvim kayıtlarıyla Yaklaşan İşler'e ve hatırlatmalara girer (anahtar: top|<id>).
Toplantının tamamlandı bilgisi takvim kaydındadır.
"""
import datetime
import json
import os
import re
import zipfile
from xml.sax.saxutils import escape

import oft_cekirdek as C

KAYNAK = "Toplantı"
ON_GUN = 7  # toplantı gününden kaç gün önce hatırlatma başlar

DONEMLER = {1: "1. dönem başı", 2: "2. dönem başı", 3: "yıl sonu"}
# Toplantının yapılması gereken son gün (ay, gün) ve hangi eğitim yılı yarısında olduğu (0: ilk yıl, 1: ikinci yıl)
SON_GUNLER = {1: (0, 9, 30), 2: (1, 2, 28), 3: (1, 6, 20)}

ACILIS = "Açılış ve yoklama"
ONCEKI = "Bir önceki toplantıda alınan kararların gözden geçirilmesi"
KAPANIS = "Dilek ve temenniler, kapanış"

KURULLAR = {
    "rpd": {
        "ad": "Rehberlik ve Psikolojik Danışma Hizmetleri Yürütme Komisyonu",
        "kisa": "RPD Hizmetleri Yürütme Komisyonu",
        "gorevler": ["Komisyon başkanı (okul müdürü)", "Müdür yardımcısı", "Rehber öğretmen / psikolojik danışman",
                     "Sınıf rehber öğretmeni (sınıf düzeyi temsilcisi)",
                     "Öğrenci davranışlarını değerlendirme kurulu temsilcisi", "Okul-aile birliği temsilcisi", "Üye"],
        "dayanak": "Rehberlik ve Psikolojik Danışma Hizmetleri Yönetmeliği (14.08.2020 tarihli, 31213 sayılı "
                   "Resmî Gazete)",
        "gundem": {
            1: [ACILIS,
                "Rehberlik ve Psikolojik Danışma Hizmetleri Yönetmeliği'nde yürütme komisyonunun görevlerinin okunması",
                "Geçen eğitim öğretim yılı rehberlik ve psikolojik danışma hizmetlerinin değerlendirilmesi",
                "Ulusal, il ve yerel hedeflerin görüşülmesi, okulun özel hedefinin belirlenmesi",
                "Okul rehberlik ve psikolojik danışma programının ve sınıf rehberlik planlarının görüşülmesi",
                "Sınıf rehber öğretmenlerinin yapacağı çalışmalar (öğrenci tanıma, risk haritası, RİBA)",
                "Özel eğitim ihtiyacı olan ve kaynaştırma/bütünleştirme yoluyla eğitim alan öğrencilerle ilgili "
                "çalışmalar",
                "Veli bilgilendirme ve veli eğitimi çalışmalarının planlanması",
                "Komisyon üyelerinin görüş ve önerileri", KAPANIS],
            2: [ACILIS, ONCEKI,
                "Birinci dönem rehberlik ve psikolojik danışma hizmetlerinin değerlendirilmesi",
                "Birinci dönem sınıf rehberlik faaliyetlerinin değerlendirilmesi",
                "Risk haritası ve RİBA sonuçlarına göre yapılan çalışmaların değerlendirilmesi",
                "İkinci dönem yapılacak çalışmaların planlanması",
                "Komisyon üyelerinin görüş ve önerileri", KAPANIS],
            3: [ACILIS, ONCEKI,
                "Eğitim öğretim yılı boyunca yürütülen rehberlik ve psikolojik danışma hizmetlerinin değerlendirilmesi",
                "Sınıf rehberlik faaliyetlerinin ve yıl sonu çalışma raporlarının değerlendirilmesi",
                "Okulun özel hedefine ulaşılma durumunun değerlendirilmesi",
                "Gelecek eğitim öğretim yılı için öneriler",
                "Komisyon üyelerinin görüş ve önerileri", KAPANIS],
        },
    },
    "bep": {
        "ad": "Bireyselleştirilmiş Eğitim Programı (BEP) Geliştirme Birimi",
        "kisa": "BEP Geliştirme Birimi",
        "gorevler": ["Birim başkanı (okul müdürü ya da müdür yardımcısı)", "Rehber öğretmen / psikolojik danışman",
                     "Sınıf öğretmeni", "Ders öğretmeni", "Özel eğitim öğretmeni", "Veli", "Öğrenci", "Üye"],
        "dayanak": "Özel Eğitim Hizmetleri Yönetmeliği",
        "gundem": {
            1: [ACILIS, "BEP geliştirme biriminin görevlerinin okunması",
                "Kaynaştırma/bütünleştirme yoluyla eğitim alan öğrencilerin ve RAM kararlarının gözden geçirilmesi",
                "Öğrencilerin eğitsel performanslarının belirlenmesi",
                "Bireyselleştirilmiş eğitim programlarının (BEP) hazırlanması",
                "Destek eğitim odası hizmetlerinin planlanması",
                "Sınav, değerlendirme ve ortam düzenlemelerinin görüşülmesi",
                "Velilerle iş birliği ve veli bilgilendirme", KAPANIS],
            2: [ACILIS, ONCEKI,
                "Birinci dönem BEP hedeflerine ulaşılma durumunun değerlendirilmesi",
                "BEP'lerin gözden geçirilmesi ve gerekli düzenlemelerin yapılması",
                "Destek eğitim odası çalışmalarının değerlendirilmesi",
                "RAM'e yönlendirilecek ya da yeniden değerlendirilecek öğrencilerin görüşülmesi", KAPANIS],
            3: [ACILIS, ONCEKI,
                "Yıl sonu BEP değerlendirmesi",
                "Öğrencilerin gelecek yıla ilişkin eğitim ihtiyaçlarının belirlenmesi",
                "Kademe geçişi yapacak ve raporu yenilenecek öğrencilerin görüşülmesi", KAPANIS],
        },
    },
    "psd": {
        "ad": "Okul Psikososyal Destek Ekibi",
        "kisa": "Psikososyal Destek Ekibi",
        "gorevler": ["Ekip başkanı (okul müdürü)", "Müdür yardımcısı", "Rehber öğretmen / psikolojik danışman",
                     "Öğretmen", "Üye"],
        "dayanak": "Okullarda psikososyal koruma, önleme ve krize müdahale hizmetleri",
        "gundem": {
            1: [ACILIS, "Okul psikososyal destek ekibinin görevlerinin okunması",
                "Okulun psikososyal risklerinin ve geçen yıl yaşanan kriz durumlarının değerlendirilmesi",
                "Kriz anında izlenecek yolun ve ekip içi görev dağılımının gözden geçirilmesi",
                "Önleme çalışmalarının planlanması (ihmal ve istismar, akran zorbalığı, bağımlılık, afet)",
                "Risk altındaki öğrencilere yönelik çalışmalar", KAPANIS],
            2: [ACILIS, ONCEKI,
                "Birinci dönem yaşanan kriz durumlarının ve yapılan müdahalelerin değerlendirilmesi",
                "İkinci dönem önleme çalışmalarının planlanması", KAPANIS],
            3: [ACILIS, ONCEKI,
                "Yıl içinde yapılan psikososyal destek çalışmalarının değerlendirilmesi",
                "Gelecek eğitim öğretim yılı için öneriler", KAPANIS],
        },
    },
}
HAZIR_KURULLAR = ["rpd", "bep", "psd"]
for _k in HAZIR_KURULLAR:
    KURULLAR[_k]["donemler"] = [1, 2, 3]
KURUL_SIRASI = list(HAZIR_KURULLAR)  # öğretmenin eklediği kurullar sona eklenir (ozel_kurullari_yukle)
GENEL_GORUSME = "Görüşülecek konu"

SEMA = """
CREATE TABLE IF NOT EXISTS kurul_uyeleri (
    id INTEGER PRIMARY KEY, kurul TEXT NOT NULL, ad TEXT NOT NULL, gorev TEXT DEFAULT '', telefon TEXT DEFAULT '',
    ogretmen_id INTEGER);
CREATE TABLE IF NOT EXISTS ozel_kurullar (
    id INTEGER PRIMARY KEY, ad TEXT NOT NULL, kisa TEXT DEFAULT '', gorevler TEXT DEFAULT '[]',
    donemler TEXT DEFAULT '[1,2,3]', gundem TEXT DEFAULT '[]', olusma TEXT);
CREATE TABLE IF NOT EXISTS toplantilar (
    id INTEGER PRIMARY KEY, kurul TEXT NOT NULL, egitim_yili INTEGER NOT NULL, donem INTEGER NOT NULL,
    son_tarih TEXT, tarih TEXT, saat TEXT DEFAULT '', yer TEXT DEFAULT '', gundem TEXT DEFAULT '[]',
    kararlar TEXT DEFAULT '[]', katilanlar TEXT DEFAULT '[]', ek_katilanlar TEXT DEFAULT '', atlandi INTEGER DEFAULT 0,
    tutanak TEXT DEFAULT '', olusma TEXT);
"""

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
         "Aralık"]


def tr_buyuk(metin):
    return str(metin or "").replace("i", "İ").replace("ı", "I").upper()


def hazirla(veri):
    with veri.kilit:
        veri.db.executescript(SEMA)
        veri.db.commit()
    ozel_kurullari_yukle(veri)


# ---------------------------------------------------------------- öğretmenin eklediği kurullar
def ozel_kurullari_yukle(veri):
    """Öğretmenin eklediği kurulları KURULLAR'a 'oz<id>' koduyla ekler (hazır kurullardan sonra)."""
    with veri.kilit:
        satirlar = [dict(r) for r in veri.db.execute("SELECT * FROM ozel_kurullar ORDER BY id").fetchall()]
    for k in [k for k in KURULLAR if k not in HAZIR_KURULLAR]:
        del KURULLAR[k]
    del KURUL_SIRASI[len(HAZIR_KURULLAR):]
    for r in satirlar:
        kod = "oz%d" % r["id"]
        try:
            gorevler = json.loads(r["gorevler"] or "[]")
            donemler = [d for d in json.loads(r["donemler"] or "[]") if d in DONEMLER]
            gundem = json.loads(r["gundem"] or "[]")
        except ValueError:
            gorevler, donemler, gundem = [], [1, 2, 3], []
        gorevler = gorevler or ["Başkan", "Üye"]
        if "Üye" not in gorevler:
            gorevler.append("Üye")
        gundem = gundem or [ACILIS, ONCEKI, GENEL_GORUSME, KAPANIS]
        KURULLAR[kod] = {"ad": r["ad"], "kisa": r["kisa"] or r["ad"], "gorevler": gorevler, "dayanak": "",
                         "donemler": donemler, "ozel": True, "id": r["id"],
                         "gundem": {d: [g for g in gundem if not (d == 1 and g == ONCEKI)] for d in (1, 2, 3)}}
        KURUL_SIRASI.append(kod)


def ozel_kurul_kaydet(veri, ad, kisa, gorevler, donemler, gundem, kod=None):
    """Yeni kurul ekler (kurul açık işaretlenir) ya da var olanı düzenler. Dönüş: kurul kodu."""
    hazirla(veri)
    degerler = (ad.strip(), (kisa or "").strip(), json.dumps(gorevler, ensure_ascii=False),
                json.dumps(sorted(donemler)), json.dumps(gundem, ensure_ascii=False))
    if kod:
        veri.calistir("UPDATE ozel_kurullar SET ad=?, kisa=?, gorevler=?, donemler=?, gundem=? WHERE id=?",
                      degerler + (KURULLAR[kod]["id"],))
        # Artık toplanılmayan dönemlerin henüz yapılmamış toplantıları kaldırılır
        for t in veri.sorgu("SELECT id, donem, tutanak FROM toplantilar WHERE kurul=? AND donem>0", (kod,)):
            if t["donem"] not in donemler and not t["tutanak"] and not tamam_mi(veri, t["id"]):
                toplanti_sil(veri, t["id"])
    else:
        yeni = veri.calistir("INSERT INTO ozel_kurullar (ad, kisa, gorevler, donemler, gundem, olusma) "
                             "VALUES (?,?,?,?,?,?)", degerler + (C.simdi_iso(),)).lastrowid
        kod = "oz%d" % yeni
    ozel_kurullari_yukle(veri)
    if kod not in acik_kurullar(veri):
        kurullari_yaz(veri, acik_kurullar(veri) + [kod])
    takvimi_esitle(veri)
    return kod


def ozel_kurul_sil(veri, kod):
    """Kurulu, üyelerini ve bütün toplantılarını (takvim kayıtlarıyla) siler."""
    for t in veri.sorgu("SELECT id FROM toplantilar WHERE kurul=?", (kod,)):
        toplanti_sil(veri, t["id"])
    veri.calistir("DELETE FROM kurul_uyeleri WHERE kurul=?", (kod,))
    veri.calistir("DELETE FROM ozel_kurullar WHERE id=?", (KURULLAR[kod]["id"],))
    ozel_kurullari_yukle(veri)


def egitim_yili(bugun=None):
    b = bugun or datetime.date.today()
    return b.year if b.month >= 8 else b.year - 1


def yil_metni(yil):
    return "%d-%d" % (yil, yil + 1)


def acik_kurullar(veri):
    deger = veri.ayar("top_kurullar", ",".join(HAZIR_KURULLAR))
    return [k for k in KURUL_SIRASI if k in deger.split(",")]


def kurullari_yaz(veri, kurullar):
    veri.ayar_yaz("top_kurullar", ",".join(k for k in KURUL_SIRASI if k in kurullar))


def son_tarih(yil, donem):
    ek, ay, gun = SON_GUNLER[donem]
    y = yil + ek
    if ay == 2 and gun > 28:
        gun = 29 if (y % 4 == 0 and (y % 100 or y % 400 == 0)) else 28
    return datetime.date(y, ay, gun)


def tarih_metni(iso, gunlu=True):
    """'10 Şubat 2027 Çarşamba'"""
    try:
        t = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    m = "%d %s %d" % (t.day, AYLAR[t.month - 1], t.year)
    return m + (" " + GUNLER[t.weekday()] if gunlu else "")


def kisa_tarih(iso):
    try:
        return datetime.date.fromisoformat(iso).strftime("%d.%m.%Y")
    except (TypeError, ValueError):
        return ""


# ---------------------------------------------------------------- üyeler
def uyeler(veri, kurul):
    """Üyeler; öğretmenlerden seçilenlerin adı ve telefonu öğretmen listesinden gelir. Görev sırasına göre."""
    hazirla(veri)
    sira = {g: i for i, g in enumerate(KURULLAR[kurul]["gorevler"])}
    sonuc = []
    for u in veri.sorgu("""SELECT u.*, o.ad_soyad AS ogr_ad, o.telefon AS ogr_tel FROM kurul_uyeleri u
                           LEFT JOIN ogretmenler o ON o.id=u.ogretmen_id WHERE u.kurul=?""", (kurul,)):
        if u["ogretmen_id"] and u["ogr_ad"]:
            u["ad"] = u["ogr_ad"]
            u["telefon"] = u["ogr_tel"] or u["telefon"]
        sonuc.append(u)
    return sorted(sonuc, key=lambda u: (sira.get(u["gorev"], len(sira)), C.tr_sira(u["ad"])))


def uye_kaydet(veri, kurul, ad, gorev, telefon="", ogretmen_id=None, uid=None):
    hazirla(veri)
    if uid:
        veri.calistir("UPDATE kurul_uyeleri SET ad=?, gorev=?, telefon=?, ogretmen_id=? WHERE id=?",
                      (ad, gorev, telefon, ogretmen_id, uid))
        return uid
    return veri.calistir("INSERT INTO kurul_uyeleri (kurul, ad, gorev, telefon, ogretmen_id) VALUES (?,?,?,?,?)",
                         (kurul, ad, gorev, telefon, ogretmen_id)).lastrowid


def uye_sil(veri, uid):
    veri.calistir("DELETE FROM kurul_uyeleri WHERE id=?", (uid,))


# ---------------------------------------------------------------- toplantılar
def _coz(t):
    t = dict(t)
    for alan in ("gundem", "kararlar", "katilanlar"):
        try:
            t[alan] = json.loads(t[alan] or "[]")
        except ValueError:
            t[alan] = []
    t["kararlar"] = (t["kararlar"] + [""] * len(t["gundem"]))[:len(t["gundem"])]
    return t


def toplanti(veri, tid):
    r = veri.tek("SELECT * FROM toplantilar WHERE id=?", (tid,))
    return _coz(r) if r else None


def toplantilar(veri, yil=None):
    hazirla(veri)
    sql, args = "SELECT * FROM toplantilar", ()
    if yil is not None:
        sql, args = sql + " WHERE egitim_yili=?", (yil,)
    sira = {k: i for i, k in enumerate(KURUL_SIRASI)}
    liste = [_coz(t) for t in veri.sorgu(sql, args) if t["kurul"] in KURULLAR]
    return sorted(liste, key=lambda t: (-t["egitim_yili"], t["tarih"] or t["son_tarih"] or "",
                                        sira.get(t["kurul"], 9), t["donem"]))


def toplanti_adi(t, yilli=False):
    k = KURULLAR[t["kurul"]]["kisa"]
    if t["donem"] in DONEMLER and KURULLAR[t["kurul"]].get("ozel"):
        ad = "%s toplantısı (%s)" % (k, DONEMLER[t["donem"]])  # yılda üçten az toplanabilir; sıra numarası yok
    elif t["donem"] in DONEMLER:
        ad = "%s %d. toplantısı (%s)" % (k, t["donem"], DONEMLER[t["donem"]])
    else:
        ad = "%s ek toplantısı" % k
    return ad + ((" %s" % yil_metni(t["egitim_yili"])) if yilli else "")


def toplanti_no(veri, t):
    """Yıl içindeki sıra numarası (ek toplantılar tarihe göre araya girer)."""
    ayni = [x for x in veri.sorgu("SELECT id, donem, tarih, son_tarih FROM toplantilar WHERE kurul=? AND egitim_yili=?",
                                  (t["kurul"], t["egitim_yili"]))]
    ayni.sort(key=lambda x: (x["tarih"] or x["son_tarih"] or "", x["donem"]))
    for i, x in enumerate(ayni):
        if x["id"] == t["id"]:
            return i + 1
    return t["donem"]


def yili_hazirla(veri, yil=None, bugun=None):
    """Açık kurullar için eğitim yılının üç toplantısını oluşturur. Oluşturulduğu gün son tarihi geçmiş olanlar
    'atlandı' sayılır (takvime girmez; yapıldıysa tutanağı yine yazılabilir)."""
    hazirla(veri)
    bugun = bugun or datetime.date.today()
    yil = egitim_yili(bugun) if yil is None else yil
    for kurul in acik_kurullar(veri):
        for donem in KURULLAR[kurul]["donemler"]:
            if veri.tek("SELECT id FROM toplantilar WHERE kurul=? AND egitim_yili=? AND donem=?",
                        (kurul, yil, donem)):
                continue
            son = son_tarih(yil, donem)
            veri.calistir("""INSERT INTO toplantilar (kurul, egitim_yili, donem, son_tarih, gundem, atlandi, olusma)
                             VALUES (?,?,?,?,?,?,?)""",
                          (kurul, yil, donem, son.isoformat(),
                           json.dumps(KURULLAR[kurul]["gundem"][donem], ensure_ascii=False),
                           1 if son < bugun else 0, C.simdi_iso()))


def ek_toplanti(veri, kurul, tarih, yil=None):
    hazirla(veri)
    yil = egitim_yili(datetime.date.fromisoformat(tarih)) if yil is None else yil
    gundem = KURULLAR[kurul]["gundem"][2] if KURULLAR[kurul].get("ozel") else [ACILIS, ONCEKI, GENEL_GORUSME, KAPANIS]
    return veri.calistir("""INSERT INTO toplantilar (kurul, egitim_yili, donem, son_tarih, tarih, gundem, olusma)
                            VALUES (?,?,0,?,?,?,?)""",
                         (kurul, yil, tarih, tarih, json.dumps(gundem, ensure_ascii=False), C.simdi_iso())).lastrowid


def toplanti_sil(veri, tid):
    veri.calistir("DELETE FROM takvim WHERE kaynak=? AND anahtar=?", (KAYNAK, anahtar(tid)))
    veri.calistir("DELETE FROM toplantilar WHERE id=?", (tid,))


def planla(veri, tid, tarih, saat, yer, gundem):
    veri.calistir("UPDATE toplantilar SET tarih=?, saat=?, yer=?, gundem=? WHERE id=?",
                  (tarih, saat, yer, json.dumps([g for g in gundem if g.strip()], ensure_ascii=False), tid))
    if tarih and tarih >= datetime.date.today().isoformat():
        veri.calistir("UPDATE toplantilar SET atlandi=0 WHERE id=?", (tid,))  # dönemi geçmiş olsa da yapılacak
    takvimi_esitle(veri)


def tutanak_kaydet(veri, tid, katilanlar, kararlar, ek_katilanlar=""):
    veri.calistir("UPDATE toplantilar SET katilanlar=?, kararlar=?, ek_katilanlar=? WHERE id=?",
                  (json.dumps(list(katilanlar)), json.dumps(list(kararlar), ensure_ascii=False), ek_katilanlar, tid))


def onceki_toplanti(veri, t):
    """Aynı kurulun bu toplantıdan önceki toplantısı (geçen yılın son toplantısı dahil)."""
    hepsi = [x for x in toplantilar(veri) if x["kurul"] == t["kurul"] and x["id"] != t["id"]]
    anahtar_ = (t["tarih"] or t["son_tarih"] or "")
    once = [x for x in hepsi if (x["tarih"] or x["son_tarih"] or "") < anahtar_ and any(k.strip() for k in x["kararlar"])]
    return max(once, key=lambda x: x["tarih"] or x["son_tarih"] or "") if once else None


def onceki_kararlar_metni(veri, t):
    o = onceki_toplanti(veri, t)
    if not o:
        return ""
    kararlar = [k.strip() for g, k in zip(o["gundem"], o["kararlar"]) if k.strip() and g not in (ACILIS,)]
    if not kararlar:
        return ""
    return ("%s tarihli toplantıda alınan kararlar okundu ve uygulanma durumları gözden geçirildi:\n" %
            kisa_tarih(o["tarih"] or o["son_tarih"])) + "\n".join("- " + k for k in kararlar)


# ---------------------------------------------------------------- takvim
def anahtar(tid):
    return "top|%d" % tid


def takvim_kaydi(veri, tid):
    return veri.tek("SELECT * FROM takvim WHERE kaynak=? AND anahtar=?", (KAYNAK, anahtar(tid)))


def tamam_mi(veri, tid):
    k = takvim_kaydi(veri, tid)
    return bool(k and k["tamam"])


def tamamla(veri, tid, tamam=True):
    takvimi_esitle(veri)
    k = takvim_kaydi(veri, tid)
    if k:
        veri.takvim_tamam(k["id"], tamam)


@C.otomatik
def takvimi_esitle(veri, bugun=None):
    """Her toplantı için bir takvim kaydı: tarih = toplantı günü (belirlenmediyse yapılması gereken son gün),
    ilk hatırlatma ON_GUN gün önce. Kapalı kurulların ve atlanan toplantıların kayıtları gizlenir."""
    yili_hazirla(veri, bugun=bugun)
    acik = set(acik_kurullar(veri))
    mevcut = {k["anahtar"]: k for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak=?", (KAYNAK,))}
    istenen = set()
    for t in toplantilar(veri):
        a = anahtar(t["id"])
        istenen.add(a)
        tarih = t["tarih"] or t["son_tarih"]
        if not tarih:
            continue
        ad = toplanti_adi(t)
        if t["tarih"]:
            aciklama = ("Toplantı %s%s%s. Üyelere davet gönderin; toplantıdan sonra Toplantılar sayfasında katılanları "
                        "ve kararları yazıp tutanağı oluşturun." %
                        (tarih_metni(t["tarih"]), (" saat " + t["saat"]) if t["saat"] else "",
                         (", " + t["yer"]) if t["yer"] else ""))
        else:
            ad += " - tarih belirlenmedi"
            aciklama = ("Toplantının tarihi henüz belirlenmedi; en geç %s tarihine kadar yapılmalı. Toplantılar "
                        "sayfasından tarih, saat ve yeri belirleyip üyelere davet gönderin." % tarih_metni(tarih))
        bas = (datetime.date.fromisoformat(tarih) - datetime.timedelta(days=ON_GUN)).isoformat()
        k = mevcut.get(a)
        gizli = 0 if (t["kurul"] in acik and not t["atlandi"]) else 1
        if k:
            if (k["ad"], k["tarih"], k["aciklama"], k["baslangic"], k["gizli"]) != (ad, tarih, aciklama, bas, gizli):
                veri.calistir("UPDATE takvim SET ad=?, tarih=?, aciklama=?, baslangic=?, gizli=? WHERE id=?",
                              (ad, tarih, aciklama, bas, gizli, k["id"]))
        else:
            veri.calistir("""INSERT INTO takvim (ad, tarih, aciklama, kaynak, anahtar, baslangic, gizli)
                             VALUES (?,?,?,?,?,?,?)""", (ad, tarih, aciklama, KAYNAK, a, bas, gizli))
    for a, k in mevcut.items():
        if a not in istenen:
            veri.calistir("DELETE FROM takvim WHERE id=?", (k["id"],))


def durum(veri, t, bugun=None):
    """(durum metni, renk kodu) renk: 'tamam' | 'gecikti' | 'yakin' | ''"""
    bugun = bugun or datetime.date.today()
    k = takvim_kaydi(veri, t["id"])
    if k and k["tamam"]:
        return "Tamamlandı" + (" (tutanak hazır)" if t["tutanak"] else ""), "tamam"
    if t["kurul"] not in acik_kurullar(veri):
        return "Kurul kapalı", ""
    if t["tarih"]:
        kalan = (datetime.date.fromisoformat(t["tarih"]) - bugun).days
        if kalan < 0:
            return "Toplantı yapıldı mı? Katılanları ve kararları girin", "gecikti"
        if kalan == 0:
            return "Toplantı bugün", "yakin"
        return "Planlandı (%d gün kaldı)" % kalan, "yakin" if kalan <= ON_GUN else ""
    if t["atlandi"]:
        return "Dönemi geçti (yapıldıysa tutanağını girebilirsiniz)", ""
    kalan = (datetime.date.fromisoformat(t["son_tarih"]) - bugun).days
    if kalan < 0:
        return "Tarih belirlenmedi, süresi %d gün önce geçti" % -kalan, "gecikti"
    return "Tarih belirlenmedi (en geç %s, %d gün kaldı)" % (kisa_tarih(t["son_tarih"]), kalan), \
        "yakin" if kalan <= ON_GUN else ""


# ---------------------------------------------------------------- davet
def davet_metni(veri, t, kisiye=True):
    """WhatsApp davet metni. kisiye=True ise '{ad}' yer tutucusuyla başlar (GonderDialog doldurur)."""
    kurul = KURULLAR[t["kurul"]]
    no = toplanti_no(veri, t)
    satirlar = ["Sayın {ad}," if kisiye else "Değerli kurul üyeleri,", ""]
    satirlar.append("%s eğitim öğretim yılı %s %d. toplantısına davetlisiniz." %
                    (yil_metni(t["egitim_yili"]), kurul["ad"], no))
    satirlar.append("Tarih: %s" % (tarih_metni(t["tarih"]) or "(belirlenecek)"))
    if t["saat"]:
        satirlar.append("Saat: %s" % t["saat"])
    if t["yer"]:
        satirlar.append("Yer: %s" % t["yer"])
    satirlar += ["", "Gündem:"]
    satirlar += ["%d. %s" % (i + 1, g) for i, g in enumerate(t["gundem"])]
    satirlar += ["", "Katılımınızı rica ederim."]
    rehber = veri.ayar("rehber_adi")
    okul = veri.ayar("okul_adi")
    if rehber:
        satirlar.append(rehber + ((" - %s Rehber Öğretmeni" % okul) if okul else ""))
    return "\n".join(satirlar)


def davet_alicilari(veri, t):
    return [{"ad": u["ad"], "telefon": u["telefon"] or "", "sube": u["gorev"], "ogretmen_id": u["ogretmen_id"],
             "secili": bool(C.numara_temizle(u["telefon"]))} for u in uyeler(veri, t["kurul"])]


# ---------------------------------------------------------------- Word belgeleri
def _p(metin="", kalin=False, ortali=False, boyut=24, once=0, sonra=120, sag=False, girinti=0, sol=False):
    hiza = '<w:jc w:val="center"/>' if ortali else ('<w:jc w:val="right"/>' if sag else
                                                   ('<w:jc w:val="left"/>' if sol else '<w:jc w:val="both"/>'))
    sekme = '<w:tabs><w:tab w:val="left" w:pos="%d"/></w:tabs>' % (girinti + 2835) if "\t" in str(metin) else ""
    if sekme:
        metin = str(metin).replace("\t", "")
        on, _, arka = str(metin).partition(":")
        metin = None
    ppr = '<w:pPr>%s<w:spacing w:before="%d" w:after="%d"/>%s%s</w:pPr>' % (
        sekme, once, sonra, ('<w:ind w:left="%d" w:hanging="3005"/>' % (girinti + 3005)) if sekme else
        (('<w:ind w:left="%d"/>' % girinti) if girinti else ""), hiza)
    rpr = '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>%s' \
          '<w:sz w:val="%d"/><w:szCs w:val="%d"/></w:rPr>' % ("<w:b/>" if kalin else "", boyut, boyut)
    if metin is None:  # "Etiket<TAB>: değer" satırı
        runs = ('<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r><w:r>%s<w:tab/></w:r>'
                '<w:r>%s<w:t xml:space="preserve">: %s</w:t></w:r>' % (rpr, escape(on.rstrip()), rpr, rpr,
                                                                       escape(arka.strip())))
        return "<w:p>%s%s</w:p>" % (ppr, runs)
    parcalar = str(metin).split("\n")
    icerik = '<w:r>%s<w:br/></w:r>' % rpr
    runs = icerik.join('<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, escape(x)) for x in parcalar)
    return "<w:p>%s%s</w:p>" % (ppr, runs)


def _tablo(basliklar, satirlar, genislikler):
    kenar = "".join('<w:%s w:val="single" w:sz="6" w:space="0" w:color="000000"/>' % k
                    for k in ("top", "left", "bottom", "right", "insideH", "insideV"))
    grid = "".join('<w:gridCol w:w="%d"/>' % g for g in genislikler)

    def hucre(metin, gen, kalin=False):
        return ('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>%s</w:tc>'
                % (gen, _p(metin, kalin=kalin, ortali=kalin, sol=not kalin, once=60, sonra=60)))

    def satir(hucreler, kalin=False, yukseklik=0):
        trpr = ('<w:trPr><w:trHeight w:val="%d"/></w:trPr>' % yukseklik) if yukseklik else ""
        return "<w:tr>%s%s</w:tr>" % (trpr, "".join(hucre(h, g, kalin) for h, g in zip(hucreler, genislikler)))

    govde = satir(basliklar, kalin=True) + "".join(satir(s, yukseklik=560) for s in satirlar)
    return ('<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>%s</w:tblBorders>'
            '</w:tblPr><w:tblGrid>%s</w:tblGrid>%s</w:tbl>' % (sum(genislikler), kenar, grid, govde))


def _docx_yaz(yol, govde):
    belge = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>%s'
             '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" '
             'w:left="1418" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>' % govde)
    turler = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
              'wordprocessingml.document.main+xml"/></Types>')
    iliskiler = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                 'officeDocument" Target="word/document.xml"/></Relationships>')
    gecici = yol + ".tmp"
    with zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", turler)
        z.writestr("_rels/.rels", iliskiler)
        z.writestr("word/document.xml", belge)
    os.replace(gecici, yol)
    return yol


def _ust_bilgi(veri):
    okul = (veri.ayar("okul_adi") or "……………………………… OKULU").strip()
    ilce = (veri.ayar("ilce") or "").strip()
    satirlar = ["T.C.", ("%s KAYMAKAMLIĞI" % tr_buyuk(ilce)) if ilce else "……………… KAYMAKAMLIĞI",
                "%s MÜDÜRLÜĞÜ" % tr_buyuk(okul)]
    return "".join(_p(s, kalin=True, ortali=True, sonra=0) for s in satirlar)


def _dosya_adi(t, tur):
    ad = "%s %d. Toplantı %s - %s" % (KURULLAR[t["kurul"]]["kisa"], t["donem"] or 0, tur,
                                      yil_metni(t["egitim_yili"])) if t["donem"] else \
        "%s Ek Toplantı %s - %s" % (KURULLAR[t["kurul"]]["kisa"], tur, kisa_tarih(t["tarih"]))
    return C.dosya_adi_temizle(ad) + ".docx"


def _klasor():
    k = os.path.join(C.YOLLAR.ciktilar, "Toplantılar")
    os.makedirs(k, exist_ok=True)
    return k


def tutanak_olustur(veri, tid, yol=None):
    t = toplanti(veri, tid)
    kurul = KURULLAR[t["kurul"]]
    no = toplanti_no(veri, t)
    tum = uyeler(veri, t["kurul"])
    katilan_id = set(t["katilanlar"])
    katilanlar = [u for u in tum if u["id"] in katilan_id]
    katilmayanlar = [u for u in tum if u["id"] not in katilan_id]
    g = [_ust_bilgi(veri),
         _p("%s EĞİTİM ÖĞRETİM YILI" % yil_metni(t["egitim_yili"]), kalin=True, ortali=True, once=240, sonra=0),
         _p(tr_buyuk(kurul["ad"]), kalin=True, ortali=True, sonra=0),
         _p("%d. TOPLANTI TUTANAĞI" % no, kalin=True, ortali=True, sonra=240)]
    bilgi = [("Toplantı No", str(no)), ("Toplantı Tarihi", tarih_metni(t["tarih"]) or "………………"),
             ("Toplantı Saati", t["saat"] or "………"), ("Toplantı Yeri", t["yer"] or "………………")]
    for a, d in bilgi:
        g.append(_p("%s\t: %s" % (a, d), sonra=0))
    g.append(_p("Toplantıya Katılanlar\t: " + (", ".join("%s (%s)" % (u["ad"], u["gorev"]) for u in katilanlar)
                                               or "………………") +
                ((", " + t["ek_katilanlar"]) if t["ek_katilanlar"] else ""), once=0, sonra=0))
    if katilmayanlar and katilanlar:
        g.append(_p("Toplantıya Katılmayanlar\t: " + ", ".join(u["ad"] for u in katilmayanlar), sonra=0))
    g.append(_p("GÜNDEM MADDELERİ", kalin=True, once=240))
    for i, m in enumerate(t["gundem"]):
        g.append(_p("%d. %s" % (i + 1, m), sonra=0, girinti=284))
    g.append(_p("GÜNDEM MADDELERİNİN GÖRÜŞÜLMESİ", kalin=True, once=240))
    for i, (m, k) in enumerate(zip(t["gundem"], t["kararlar"])):
        if not k.strip():
            if m == ACILIS and katilanlar:
                baskan = katilanlar[0]
                k = "Toplantı %s %s başkanlığında açıldı; yoklama yapıldı, %s." % (
                    baskan["gorev"].split("(")[0].strip().lower() if baskan["gorev"] else "", baskan["ad"],
                    "üyelerin tamamı toplantıya katıldı" if not katilmayanlar else
                    "%d üyeden %d üye toplantıya katıldı" % (len(tum), len(katilanlar)))
            else:
                k = "…………………………………………………………………………………………………………"
        g.append(_p("%d. %s" % (i + 1, m), kalin=True, sonra=0))
        g.append(_p(k, girinti=284))
    alinan = [k.strip() for m, k in zip(t["gundem"], t["kararlar"]) if k.strip() and m not in (ACILIS, KAPANIS, ONCEKI)]
    if alinan:
        g.append(_p("ALINAN KARARLAR", kalin=True, once=240))
        for i, k in enumerate(alinan):
            g.append(_p("%d. %s" % (i + 1, k.replace("\n", " ")), sonra=60, girinti=284))
    g.append(_p("", sonra=120))
    imzalar = [(str(i + 1), u["ad"], u["gorev"], "") for i, u in enumerate(katilanlar or tum)]
    g.append(_tablo(["S.N.", "ADI SOYADI", "GÖREVİ", "İMZA"], imzalar, [700, 3200, 3600, 1800]))
    yol = yol or os.path.join(_klasor(), _dosya_adi(t, "Tutanağı"))
    _docx_yaz(yol, "".join(g))
    veri.calistir("UPDATE toplantilar SET tutanak=? WHERE id=?", (yol, tid))
    return yol


def _imza_unvani(gorev):
    """'Komisyon başkanı (okul müdürü)' -> 'Okul Müdürü'"""
    m = re.search(r"\(([^)]+)\)", gorev or "")
    ic = m.group(1) if m else (gorev or "")
    ic = ic.split(" ya da ")[0].strip()
    return " ".join(w[:1].replace("i", "İ").upper() + w[1:] for w in ic.split())


def cagri_olustur(veri, tid, yol=None):
    """Üyelere toplantı çağrı yazısı (tebliğ-tebellüğ imza tablolu)."""
    t = toplanti(veri, tid)
    kurul = KURULLAR[t["kurul"]]
    no = toplanti_no(veri, t)
    tum = uyeler(veri, t["kurul"])
    g = [_ust_bilgi(veri), _p("", sonra=120),
         _p("Sayı\t: ", sonra=0), _p("Konu\t: %s %d. Toplantısı" % (kurul["kisa"], no), sonra=240),
         _p(tr_buyuk(kurul["ad"]) + " ÜYELERİNE", kalin=True, ortali=True, sonra=240),
         _p("%s eğitim öğretim yılı %s %d. toplantısı aşağıdaki gündem maddelerini görüşmek üzere yapılacaktır. "
            "Toplantıya katılmanızı rica ederim." % (yil_metni(t["egitim_yili"]), kurul["ad"], no)),
         _p("Tarih\t: %s" % (tarih_metni(t["tarih"]) or "……………………"), sonra=0, girinti=284),
         _p("Saat\t: %s" % (t["saat"] or "………"), sonra=0, girinti=284),
         _p("Yer\t: %s" % (t["yer"] or "……………………"), girinti=284)]
    baskan = tum[0] if tum else None
    g.append(_p(baskan["ad"] if baskan else "………………………", ortali=False, sag=True, once=360, sonra=0))
    g.append(_p(_imza_unvani(baskan["gorev"]) if baskan else "Okul Müdürü", sag=True, sonra=240))
    g.append(_p("GÜNDEM", kalin=True))
    for i, m in enumerate(t["gundem"]):
        g.append(_p("%d. %s" % (i + 1, m), sonra=0, girinti=284))
    g.append(_p("TEBLİĞ EDİLDİ", kalin=True, once=360))
    g.append(_tablo(["S.N.", "ADI SOYADI", "GÖREVİ", "İMZA"],
                    [(str(i + 1), u["ad"], u["gorev"], "") for i, u in enumerate(tum)], [700, 3200, 3600, 1800]))
    yol = yol or os.path.join(_klasor(), _dosya_adi(t, "Çağrı Yazısı"))
    return _docx_yaz(yol, "".join(g))
