# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - RAM Okul Rehberlik Servisi Ziyaret Formu (ÖRGM S.İ.6.b).

Form RAM'ın okul rehberlik servisi ziyaretinde doldurulur; rehber öğretmen ziyaretten önce ya da ziyaret sırasında
programın önerileriyle hazırlar. Program okul bilgilerini, RPD komisyonu, yıllık plan ve plan işlerinin
gerçekleşme durumunu ve sık karşılaşılan sorunlara ilişkin önerileri kendi kayıtlarından getirir.
Çıktılar: formun düzeninde Word belgesi ve RAM'ın programına aktarılabilecek veri dosyası (JSON).
Bir sonraki yılın formu, öğretmenin bir kez yazdığı bilgiler (rehber öğretmen bilgileri, oda, donanım...) ile başlar.
"""
import collections
import datetime
import json
import os

import oft_cekirdek as C
import oft_toplanti as TP

FORM_KODU = "S.İ.6.b"
FORM_ADI = "Okul Rehberlik Servisi Ziyaret Formu"
VERI_SURUMU = 1

SEMA = """
CREATE TABLE IF NOT EXISTS ziyaret_formlari (
    id INTEGER PRIMARY KEY, egitim_yili INTEGER, tarih TEXT, ziyaret_eden TEXT DEFAULT '', alanlar TEXT DEFAULT '{}',
    takvim_id INTEGER, olusma TEXT, guncelleme TEXT);
"""

EH_SORULARI = [  # (alan, soru)
    ("oda", "Rehberlik servisine ait oda var mı?"),
    ("bireysel", "Rehberlik servisi bireysel görüşmeler için uygun mu?"),
    ("donanim", "Rehberlik servisinin donanımı yeterli mi?"),
    ("komisyon", "Rehberlik ve psikolojik danışma hizmetleri yürütme komisyonu oluşturuldu mu?"),
    ("plan", "Okul Rehberlik ve Psikolojik Danışma Hizmetleri Planı hazırlandı mı?"),
    ("uygulanabiliyor", "Planlanan çalışmalar uygulanabiliyor mu?"),
]
LISTE_SORULARI = [  # (alan, soru) - üçer madde
    ("sorunlar", "Okulda sık karşılaşılan sorunlar nelerdir?"),
    ("sorun_calismalari", "Sık karşılaşılan sorunlar ile ilgili yapılan çalışmalar nelerdir?"),
    ("ozgun", "Okulda yapılan özgün rehberlik çalışmaları/projeler nelerdir?"),
    ("rehber_beklenti", "Rehberlik öğretmeninin RAM'dan beklentileri nelerdir?"),
    ("idare_beklenti", "Okul idaresi ve diğer personelin RAM'dan beklentileri nelerdir?"),
]
REHBER_ALANLARI = [("ad", "Adı ve soyadı"), ("mezuniyet", "Mezun olduğu lisans/yüksek lisans/doktora programı"),
                   ("kadro", "Kadro/görevlendirme durumu"), ("kidem", "Mesleki kıdemi"),
                   ("sure", "Okulda çalışma süresi")]
KADRO_SECENEKLERI = ["Kadrolu", "Görevlendirme", "Sözleşmeli", "Ücretli"]
# Bir yıldan ötekine taşınan (öğretmenin bir kez yazdığı) alanlar
KALICI = ("norm", "mevcut", "rehberler", "oda", "bireysel", "donanim", "donanim_eksik", "ihtiyac_test", "ozgun",
          "rehber_beklenti", "idare_beklenti")
GENEL_KONULAR = {"Bireysel görüşme", "Veli görüşmesi", "Öğretmen görüşmesi", "Diğer", ""}


def hazirla(veri):
    with veri.kilit:
        veri.db.executescript(SEMA)
        veri.db.commit()


def bos_alanlar():
    a = {"okul_adi": "", "sube_sayisi": "", "ogrenci_sayisi": "", "norm": "", "mevcut": "", "ogretmen_sayisi": "",
         "rehberler": [], "donanim_eksik": "", "ihtiyac_test": "", "uygulanabiliyor_neden": ""}
    for k, _ in EH_SORULARI:
        a[k] = ""
    for k, _ in LISTE_SORULARI:
        a[k] = ["", "", ""]
    return a


def formlar(veri):
    hazirla(veri)
    return veri.sorgu("SELECT * FROM ziyaret_formlari ORDER BY COALESCE(tarih, olusma) DESC")


def form(veri, fid):
    r = veri.tek("SELECT * FROM ziyaret_formlari WHERE id=?", (fid,))
    if not r:
        return None
    r = dict(r)
    a = bos_alanlar()
    try:
        a.update(json.loads(r["alanlar"] or "{}"))
    except ValueError:
        pass
    r["alanlar"] = a
    return r


def yeni_form(veri):
    """Yeni form: son formdaki kalıcı bilgiler + programdan gelen güncel bilgiler."""
    hazirla(veri)
    a = bos_alanlar()
    onceki = formlar(veri)
    if onceki:
        eski = form(veri, onceki[0]["id"])["alanlar"]
        for k in KALICI:
            if eski.get(k):
                a[k] = eski[k]
    a.update(okul_bilgileri(veri))
    if not a["rehberler"] and veri.ayar("rehber_adi"):
        a["rehberler"] = [{"ad": veri.ayar("rehber_adi"), "mezuniyet": "", "kadro": "", "kidem": "", "sure": ""}]
    fid = veri.calistir("INSERT INTO ziyaret_formlari (egitim_yili, alanlar, olusma, guncelleme) VALUES (?,?,?,?)",
                        (TP.egitim_yili(), json.dumps(a, ensure_ascii=False), C.simdi_iso(), C.simdi_iso())).lastrowid
    return fid


def kaydet(veri, fid, alanlar, tarih=None, ziyaret_eden=""):
    veri.calistir("UPDATE ziyaret_formlari SET alanlar=?, tarih=?, ziyaret_eden=?, guncelleme=? WHERE id=?",
                  (json.dumps(alanlar, ensure_ascii=False), tarih, ziyaret_eden, C.simdi_iso(), fid))
    takvim_esitle(veri, fid)


def sil(veri, fid):
    r = veri.tek("SELECT takvim_id FROM ziyaret_formlari WHERE id=?", (fid,))
    if r and r["takvim_id"]:
        veri.calistir("DELETE FROM takvim WHERE id=?", (r["takvim_id"],))
    veri.calistir("DELETE FROM ziyaret_formlari WHERE id=?", (fid,))


def takvim_esitle(veri, fid):
    """Ziyaret tarihi ileride ise Yaklaşan İşler'e 'formu hazırla' kaydı (öğretmenin kendi kaydı gibi)."""
    r = veri.tek("SELECT * FROM ziyaret_formlari WHERE id=?", (fid,))
    if not r:
        return
    kid = r["takvim_id"]
    k = veri.takvim_kaydi(kid) if kid else None
    if not r["tarih"]:
        if k and not k["tamam"]:
            veri.calistir("DELETE FROM takvim WHERE id=?", (kid,))
            veri.calistir("UPDATE ziyaret_formlari SET takvim_id=NULL WHERE id=?", (fid,))
        return
    ad = "RAM okul ziyareti - ziyaret formunu hazırlayın"
    aciklama = ("RAM'ın rehberlik servisi ziyareti. Ziyaretten önce Dosya menüsündeki 'RAM okul ziyaret formu' ile "
                "formu hazırlayın; program okul bilgilerini, komisyon ve plan durumunu kendisi doldurur.")
    if k:
        if k["tarih"] != r["tarih"]:
            veri.calistir("UPDATE takvim SET tarih=?, baslangic=? WHERE id=?",
                          (r["tarih"], _once(r["tarih"], 7), kid))
    else:
        kid = veri.calistir("INSERT INTO takvim (ad, tarih, aciklama, kaynak, anahtar, baslangic) VALUES (?,?,?,?,?,?)",
                            (ad, r["tarih"], aciklama, "Kullanıcı", "ziy|%d" % fid, _once(r["tarih"], 7))).lastrowid
        veri.calistir("UPDATE ziyaret_formlari SET takvim_id=? WHERE id=?", (kid, fid))


def _once(iso, gun):
    return (datetime.date.fromisoformat(iso) - datetime.timedelta(days=gun)).isoformat()


# ---------------------------------------------------------------- programdan gelen bilgiler
def okul_bilgileri(veri):
    subeler = veri.subeler()
    ogrenci = sum(int(s["mevcut"] or 0) for s in subeler)
    if not ogrenci:
        try:
            ogrenci = len(veri.sorgu("SELECT id FROM okul_ogrencileri"))
        except Exception:
            ogrenci = 0
    return {"okul_adi": veri.ayar("okul_adi") or "", "sube_sayisi": str(len(subeler)) if subeler else "",
            "ogrenci_sayisi": str(ogrenci) if ogrenci else "",
            "ogretmen_sayisi": str(len(veri.ogretmenler())) if veri.ogretmenler() else ""}


def oneriler(veri):
    """Programın kayıtlarından cevap önerileri. Dönüş: {alan: (değer, açıklama)} ve liste soruları için
    {alan: [öneri metinleri]}."""
    tek, liste = {}, {}
    yil = TP.egitim_yili()
    # RPD Hizmetleri Yürütme Komisyonu
    try:
        uyeler = TP.uyeler(veri, "rpd")
        rpd = [t for t in TP.toplantilar(veri, yil) if t["kurul"] == "rpd"]
        yapilan = [t for t in rpd if TP.tamam_mi(veri, t["id"])]
        if uyeler:
            tek["komisyon"] = ("Evet", "Programda %d üyesi kayıtlı; bu yıl %d toplantısı tamamlandı."
                               % (len(uyeler), len(yapilan)))
        else:
            tek["komisyon"] = ("", "Programda komisyon üyesi girilmemiş (Toplantılar sayfası).")
    except Exception:
        pass
    # Yıllık plan ve planlanan çalışmaların gerçekleşmesi
    bugun = datetime.date.today().isoformat()
    bas = "%d-08-01" % yil
    plan = [k for k in veri.sorgu("SELECT * FROM takvim WHERE kaynak='Plan' AND tarih>=? AND (gizli IS NULL OR gizli=0)",
                                  (bas,))]
    if plan:
        tek["plan"] = ("Evet", "Yıllık plan programa yüklenmiş (%d çalışma)." % len(plan))
        vadesi = [k for k in plan if k["tarih"] <= bugun]
        biten = [k for k in vadesi if k["tamam"]]
        geciken = [k for k in vadesi if not k["tamam"]]
        if vadesi:
            oran = len(biten) * 100 // len(vadesi)
            aciklama = ("Tarihi gelen %d plan çalışmasından %d tanesi tamamlandı (%%%d), %d tanesi bekliyor."
                        % (len(vadesi), len(biten), oran, len(geciken)))
            tek["uygulanabiliyor"] = ("Evet" if oran >= 70 else "Hayır", aciklama)
            if geciken:
                tek["uygulanabiliyor_neden"] = ("", "Tamamlanmayan çalışmalar: " + "; ".join(
                    k["ad"] for k in geciken[:5]) + (" ..." if len(geciken) > 5 else ""))
        # yapılan çalışmalar
        liste["sorun_calismalari"] = [k["ad"] for k in sorted(biten, key=lambda k: k["tarih"], reverse=True)][:15]
    else:
        tek["plan"] = ("", "Yıllık plan programa yüklenmemiş (Yaklaşan İşler > Yıllık planı yükle).")
    # Sık karşılaşılan sorunlar: randevu konuları, RİBA özel hedefleri
    sorunlar = []
    try:
        sayac = collections.Counter(r["konu"] for r in veri.sorgu("SELECT konu FROM randevular WHERE tarih>=?", (bas,))
                                    if r["konu"] not in GENEL_KONULAR)
        sorunlar += ["%s (bu yıl %d görüşme)" % (k, n) for k, n in sayac.most_common(5)]
    except Exception:
        pass
    try:
        import oft_plan_denetim as PD
        sorunlar += ["%s (RİBA özel hedefi)" % h for h in PD.riba_hedeflerini_al(veri)]
    except Exception:
        pass
    try:
        ozel = veri.sorgu("SELECT id FROM ozel_ogrenciler")
        if ozel:
            sorunlar.append("Özel gereksinimli öğrencilerin eğitimi ve takibi (%d öğrenci)" % len(ozel))
    except Exception:
        pass
    if sorunlar:
        liste["sorunlar"] = sorunlar
    return tek, liste


# ---------------------------------------------------------------- çıktılar
def _eh(deger):
    d = (deger or "").strip()
    return "Evet (X)   Hayır ( )" if d == "Evet" else ("Evet ( )   Hayır (X)" if d == "Hayır" else "Evet ( )   Hayır ( )")


def _maddeler(liste):
    return "\n".join("%d. %s" % (i + 1, (m or "").strip()) for i, m in enumerate((list(liste or []) + ["", "", ""])[:3]))


def word_olustur(veri, fid, yol):
    r = form(veri, fid)
    a = r["alanlar"]
    g = [TP._p("REHBERLİK VE ARAŞTIRMA MERKEZİ", kalin=True, ortali=True, sonra=0),
         TP._p(TP.tr_buyuk(FORM_ADI), kalin=True, ortali=True, sonra=0),
         TP._p("Tarih: %s" % (TP.kisa_tarih(r["tarih"]) or "....../....../.........."), sag=True, sonra=120),
         TP._p("%s REHBERLİK VE ARAŞTIRMA MERKEZİ (RAM)" % TP.tr_buyuk(veri.ayar("ilce") or "........................"),
               kalin=True, ortali=True, sonra=120)]
    genel = [("Okul Adı", a["okul_adi"]), ("Toplam Sınıf Şube Sayısı", a["sube_sayisi"]),
             ("Öğrenci Sayısı", a["ogrenci_sayisi"]),
             ("Rehberlik Öğretmeninin Normu/Mevcudu", "%s / %s" % (a["norm"] or "...", a["mevcut"] or "...")),
             ("Öğretmen Sayısı", a["ogretmen_sayisi"])]
    g.append(TP._tablo(["Bilgi", "Değer"], genel, [4500, 4800]))
    g.append(TP._p("Rehberlik Öğretmeninin", kalin=True, once=200))
    rehberler = (list(a["rehberler"]) + [{}] * 3)[:max(3, len(a["rehberler"]))]
    g.append(TP._tablo([ad for _, ad in REHBER_ALANLARI],
                       [[(x or {}).get(k, "") for k, _ in REHBER_ALANLARI] for x in rehberler],
                       [2100, 2300, 1700, 1500, 1700]))
    sorular = []
    for k, soru in EH_SORULARI:
        cevap = _eh(a.get(k))
        if k == "donanim":
            cevap += "\nHayır ise eksikler: %s" % (a.get("donanim_eksik") or "")
        if k == "uygulanabiliyor":
            cevap += "\nHayır ise nedenleri: %s" % (a.get("uygulanabiliyor_neden") or "")
        sorular.append((soru, cevap))
        if k == "donanim":
            sorular.append(("Rehberlik servisinde ihtiyaç duyduğunuz test, anket, envanter ve standart formlar nelerdir?",
                            a.get("ihtiyac_test") or ""))
    for k, soru in LISTE_SORULARI:
        sorular.append((soru, _maddeler(a.get(k))))
    g.append(TP._p("", sonra=60))
    g.append(TP._tablo(["Soru", "Cevap"], sorular, [4700, 4600]))
    g.append(TP._p("", sonra=240))
    g.append(TP._tablo(["Ziyaret Eden Rehb. Öğr.", "Okul Rehb. Öğr.", "Okul Müdürü"],
                       [(r["ziyaret_eden"] or "", "; ".join(x.get("ad", "") for x in a["rehberler"] if x.get("ad")),
                         mudur_adi(veri)), ("İmza", "İmza", "İmza")], [3100, 3100, 3100]))
    g.append(TP._p("%s  -  Özel Eğitim ve Rehberlik Hizmetleri Genel Müdürlüğü" % FORM_KODU, ortali=True, once=200,
                   boyut=18))
    TP._docx_yaz(yol, "".join(g))
    return yol


def mudur_adi(veri):
    """Okul müdürünün adı: kurul üyelerinde 'okul müdürü' görevli kişi (müdür yardımcısı değil)."""
    try:
        for kurul in TP.KURUL_SIRASI:
            for u in TP.uyeler(veri, kurul):
                g = C.katla(u["gorev"])
                if "mudur" in g and "yardimci" not in g:
                    return u["ad"]
    except Exception:
        pass
    return ""


def veri_dosyasi(veri, fid, yol):
    """RAM'ın kendi programına aktarabileceği veri (JSON)."""
    r = form(veri, fid)
    icerik = {"form": FORM_KODU, "form_adi": FORM_ADI, "veri_surumu": VERI_SURUMU, "program": C.PROGRAM_ADI,
              "program_surumu": C.SURUM, "olusturma": C.simdi_iso(), "ilce": veri.ayar("ilce") or "",
              "okul": r["alanlar"]["okul_adi"], "ziyaret_tarihi": r["tarih"] or "", "ziyaret_eden": r["ziyaret_eden"],
              "egitim_yili": "%d-%d" % (r["egitim_yili"], r["egitim_yili"] + 1), "alanlar": r["alanlar"],
              "sorular": {k: s for k, s in EH_SORULARI + LISTE_SORULARI}}
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(icerik, f, ensure_ascii=False, indent=1)
    return yol


def dosya_adlari(veri, fid):
    r = form(veri, fid)
    temel = C.dosya_adi_temizle("%s - RAM Ziyaret Formu - %s" % (
        r["alanlar"]["okul_adi"] or "Okul", TP.kisa_tarih(r["tarih"]) or datetime.date.today().strftime("%d.%m.%Y")))
    klasor = veri.yollar.ciktilar
    return os.path.join(klasor, temel + ".docx"), os.path.join(klasor, temel + ".json")
