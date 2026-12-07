# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - yıllık rehberlik planının kontrolü.

Plan yüklenirken (Yaklaşan İşler > Yıllık planı yükle) planın eksiklikleri ve hataları öğretmene bildirilir.
Ölçütler, Çubuk RAM'in okul planlarını değerlendirdiği programdan (okul_calisma_plan_degerlendirme_v2) alınmıştır:
A. Hedefler (genel, yerel, özel; RİBA uyumu), B. Hedeflere yönelik öğrenci/öğretmen/veli çalışmaları,
C. Kapsam ve mevzuat (kademe, bütün öğrenciler, RİBA Mayıs), D. Zorunlu çalışmalar (RPD komisyonu, BEP birimi,
risk haritası, psikososyal destek, akademik başarı, şiddetin önlenmesi, bağımlılıkla mücadele).
Okunan biçim: e-Rehberlik'ten indirilen Excel plan (aylık sayfalar ve HEDEFLER sayfası).
Bu dosyanın ölçüt bölümü değerlendirme programından kopyalanmıştır; ölçütler orada değişirse burası da güncellenmelidir.
"""
import json
import os
import re
import unicodedata
from datetime import datetime

import openpyxl


# ---------------------------------------------------------------- değiştirilebilir ölçütler
# Varsayılanlar aşağıdadır. RAM, GitHub'daki veri/guncel_veri.json dosyasına "plan_olcutleri" anahtarıyla
# bunlardan istediğini yazarak yeni program sürümü çıkarmadan değiştirebilir (ertesi gün bütün öğretmenlerde geçerli):
#   "surum"            : ölçütlerin sürümü/tarihi (raporda yazar), ör. "2027-2028"
#   "hedef_listesi"    : Bakanlığın hedef listesi (tamamı)
#   "paydas"           : rehber öğretmeni olan okulda her hedef için en az çalışma {"ÖĞRENCİ":2,"ÖĞRETMEN":1,"VELİ":2}
#   "riba_aylari"      : RİBA'nın planlanabileceği aylar, ör. [5]
#   "rpd_en_az_ay"     : RPD Yürütme Komisyonu toplantısının en az kaç farklı ayda planlanacağı
#   "anahtarlar"       : K13-K17 için aranan kelime grupları {"K15": [["risk","harita"]], ...}
#                        (bir faaliyet gruplardan birinin bütün kelimelerini içerirse sayılır; Türkçe harfsiz, küçük)
#   "kapali"           : değerlendirmeden çıkarılan ölçütler, ör. ["K12"]
#   "ek_olcutler"      : yeni zorunlu konular: [{"no":"K20","grup":"D","metin":"Afet bilinci çalışmaları",
#                        "kelimeler":[["afet"],["deprem"]],"en_az":1,"kitle":"VELİ"(isteğe bağlı),
#                        "kademeler":["lise"](isteğe bağlı),"var":"Planda {n} afet çalışması var.","yok":"..."}]
VARSAYILAN_OLCUT = {
    "surum": "2026-2027",
    "paydas": {"ÖĞRENCİ": 2, "ÖĞRETMEN": 1, "VELİ": 2},
    "paydas_rehbersiz": {"ÖĞRENCİ": 2, "ÖĞRETMEN": 1, "VELİ": 1},
    "riba_aylari": [5],
    "rpd_en_az_ay": 2,
    "anahtarlar": {"K13": [["komisyon", "toplant"]], "K14": [["bep", "toplant"]], "K15": [["risk", "harita"]],
                   "K16": [["psikososyal", "toplant"]], "K17": [["akademik"], ["basar"], ["sinav"]]},
    "kapali": [],
    "ek_olcutler": [],
}
OLCUT = json.loads(json.dumps(VARSAYILAN_OLCUT))


def olcutleri_uygula(veri_dosyasi=None):
    """guncel_veri.json'daki "plan_olcutleri" ile varsayılanları birleştirir. Hatalı alan yok sayılır."""
    global HEDEF_LISTESI, _HEDEF_LISTESI_TEMIZ, _HEDEF_LISTESI_ANAHTAR
    yeni = json.loads(json.dumps(VARSAYILAN_OLCUT))
    hedefler = list(_VARSAYILAN_HEDEF_LISTESI)
    gelen = {}
    if veri_dosyasi:
        try:
            with open(veri_dosyasi, encoding="utf-8") as f:
                gelen = json.load(f).get("plan_olcutleri") or {}
        except (OSError, ValueError, AttributeError):
            gelen = {}
    if isinstance(gelen, dict):
        for k in ("surum",):
            if isinstance(gelen.get(k), str):
                yeni[k] = gelen[k]
        for k in ("paydas", "paydas_rehbersiz"):
            if isinstance(gelen.get(k), dict):
                yeni[k].update({a: int(v) for a, v in gelen[k].items() if a in yeni[k] and str(v).isdigit()})
        if isinstance(gelen.get("riba_aylari"), list):
            aylar = [int(a) for a in gelen["riba_aylari"] if str(a).isdigit() and 1 <= int(a) <= 12]
            yeni["riba_aylari"] = aylar or yeni["riba_aylari"]
        if str(gelen.get("rpd_en_az_ay", "")).isdigit():
            yeni["rpd_en_az_ay"] = int(gelen["rpd_en_az_ay"])
        if isinstance(gelen.get("anahtarlar"), dict):
            for kod, gruplar in gelen["anahtarlar"].items():
                if kod in yeni["anahtarlar"] and isinstance(gruplar, list) and all(
                        isinstance(g, list) and g for g in gruplar) and gruplar:
                    yeni["anahtarlar"][kod] = [[metni_temizle(str(x)) for x in g] for g in gruplar]
        if isinstance(gelen.get("kapali"), list):
            yeni["kapali"] = [str(x) for x in gelen["kapali"]]
        if isinstance(gelen.get("ek_olcutler"), list):
            yeni["ek_olcutler"] = [dict(e, kelimeler=[[metni_temizle(str(x)) for x in g] for g in e["kelimeler"]])
                                   for e in gelen["ek_olcutler"]
                                   if isinstance(e, dict) and e.get("no") and e.get("metin")
                                   and isinstance(e.get("kelimeler"), list)
                                   and all(isinstance(g, list) and g for g in e["kelimeler"])]
        if isinstance(gelen.get("hedef_listesi"), list) and len(gelen["hedef_listesi"]) >= 10:
            hedefler = [str(h).strip() for h in gelen["hedef_listesi"] if str(h).strip()]
    OLCUT.clear()
    OLCUT.update(yeni)
    HEDEF_LISTESI = hedefler
    _HEDEF_LISTESI_TEMIZ = [(h, metni_temizle(h)) for h in HEDEF_LISTESI]
    _HEDEF_LISTESI_ANAHTAR = [(h, hedef_anahtari(h)) for h in HEDEF_LISTESI]
    return OLCUT


class PlanOkunamadi(ValueError):
    """Dosya açıldı ama e-Rehberlik plan tablosu bulunamadı."""


def metni_temizle(metin: str) -> str:
    """Küçük harf; Türkçe harfler ve aksanlar sadeleşir (unidecode olmadan)."""
    if not isinstance(metin, str):
        return ""
    t = metin.strip().replace("\u0130", "i").replace("I", "\u0131").lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c")):
        t = t.replace(a, b)
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", t)


def riba_okul_hedefleri(okul_adi, riba_hedefleri=None, ilce=""):
    """Değerlendirme programında RAM'in RİBA sonuç klasörü okunur; burada öğretmenin programda oluşturduğu
    RİBA okul sonucundaki özel hedefler kullanılır (analiz_et'in riba_klasoru parametresiyle gelir)."""
    if riba_hedefleri:
        return list(riba_hedefleri), "OK", "programda oluşturduğunuz RİBA okul sonucu"
    return [], "KLASOR_YOK", ""


HEDEF_LISTESI = [
    "Aile İçi İletişim", "Akran Zorbalığı", "Atılganlık", "Bağımlılıkla Mücadele",
    "Bilinçli Teknoloji Kullanımı", "Bireysel Farklılıklara Saygı", "Cinsel Eğitim",
    "Çatışma Çözme Becerileri", "Değişen yaşam koşullarına uyum", "Duygu Düzenleme",
    "Duygu Farkındalığı", "Eleştiriye Tolerans Gösterme", "Etik Davranış",
    "Gelişim Dönemi Özellikleri", "Girişimcilik", "Hak ve Sorumluluklarını Bilme",
    "Hayat Boyu Öğrenme", "İhmal İstismardan Korunma", "İletişim Becerileri",
    "İş birliği Geliştirme", "Karar Verme Becerisi", "Mükemmeliyetçilik", "Otokontrol",
    "Öfke Yönetimi", "Özfarkındalığı Geliştirme", "Özgüven Geliştirme", "Özsaygı Geliştirme",
    "Problem Çözme Becerileri", "Psikolojik Sağlamlık", "Sağlıklı Yaşam", "Sınır Koyma",
    "Sosyal Beceriler", "Stresle Baş Etme Becerileri", "Şiddeti Önleme",
    "Toplumsal Uyum Becerileri", "Yaratıcılık", "Yardım Arama", "Yaşam Becerileri",
    "Yetersizliği Kabul", "İş ve Meslek Etiği", "İş Yaşamına Yönelik Beceriler",
    "Kalfalık ve Ustalık Sistemleri Hakkında Bilgilendirme", "Kariyer Gelişimi",
    "Kariyer Planlama", "Meslekle İlgi, Değer, Yetenek ve Kişilik Özellikleri İlişkisi",
    "Meslek Sahibi Olmanın Önemi", "Meslek Seçerken Dikkat Edilmesi Gereken Hususlar",
    "Meslek Tanıtımı", "Mesleki Benlik", "Mesleki Hedef Belirleme", "Akademik Özyeterlik",
    "Devamsızlığı Önleme", "Dikkat Geliştirme Çalışmaları", "E-KPSS", "Hedef Belirleme",
    "Motivasyon", "Okul Başarısını Artırma", "Okul Kuralları", "Okul Olgunluğu",
    "Okul ve Çevresindeki Sosyokültürel İmkanlar", "Okula ve Çevreye Uyum",
    "Okulda Seçilecek Alan/Dallar", "Öz Disiplin Geliştirme", "Özdüzenlemeli Öğrenme",
    "Rehberlik ve Psikolojik Danışma Hizmetlerinin Tanıtılması", "Sınav Kaygısı",
    "Üst Öğrenim Kurumlarının Tanıtılması", "Üst Öğrenime Geçiş Sınavları",
    "Verimli Ders Çalışma Teknikleri", "Zaman Yönetimi", "Selamlaşma"
]


SUTUN_SAYISI = 10


AY_ADLARI = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
             "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


AYLAR_MAP = {
    "ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6,
    "temmuz": 7, "agustos": 8, "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12
}


OKUL_YILI_AYLARI = [9, 10, 11, 12, 1, 2, 3, 4, 5, 6]


class _AyHaritasi(dict):
    """Sayfa adında ay adı geçiyorsa da eşleştirir (ör. 'EKİM 2026', '10-Ekim', 'Ekim Planı')."""
    def get(self, anahtar, varsayilan=None):
        d = dict.get(self, anahtar)
        if d is not None:
            return d
        for t in re.split(r"[^a-z]+", str(anahtar)):
            if t and dict.__contains__(self, t):
                return dict.__getitem__(self, t)
        return varsayilan


AYLAR_MAP = _AyHaritasi(AYLAR_MAP)


KADEME_YASAK = {
    "lise": ("ilkokul", "ortaokul", "okul oncesi"),
    "ortaokul": ("ilkokul", "lise", "okul oncesi"),
    "ilkokul": ("lise", "ortaokul", "okul oncesi"),
}


def donem_yillari(donem: str):
    """'2026 - 2027' gibi dönem metninden (ilk_yil, ikinci_yil) çiftini döndürür."""
    yillar = [int(y) for y in re.findall(r"(?:19|20)\d{2}", donem or "")]
    if len(yillar) >= 2:
        return yillar[0], yillar[1]
    if len(yillar) == 1:
        return yillar[0], yillar[0] + 1
    return None, None


def ay_sira(ay: int):
    """Akademik yıl sırası: Eylül..Aralık sonra Ocak..Haziran."""
    return (0, ay) if ay >= 9 else (1, ay)


def ay_etiket(ay: int, donem: str = ""):
    ad = AY_ADLARI[ay] if 0 < ay <= 12 else f"Ay {ay}"
    ilk_yil, _ = donem_yillari(donem)
    if ilk_yil is not None and 1 <= ay <= 12:
        yil = ilk_yil if ay >= 9 else ilk_yil + 1
        return f"{ad} {yil}"
    return ad


def _h(row, i) -> str:
    """Satırdan güvenli hücre okuma."""
    return str(row[i] or "").strip() if row is not None and len(row) > i else ""


def _hedef_tokenleri(metin: str) -> list:
    return [t for t in re.split(r"[^a-z0-9]+", metni_temizle(metin)) if t]


def _hedef_token_uyar(a: str, b: str) -> bool:
    if a == b:
        return True
    kisa, uzun = (a, b) if len(a) <= len(b) else (b, a)
    return len(kisa) >= 5 and uzun.startswith(kisa)


def _hedef_benzerligi(a: str, b: str) -> float:
    ta, tb = _hedef_tokenleri(a), _hedef_tokenleri(b)
    if not ta or not tb:
        return 0.0
    kullanildi = [False] * len(tb)
    eslesen = 0
    for x in ta:
        for j, y in enumerate(tb):
            if not kullanildi[j] and _hedef_token_uyar(x, y):
                kullanildi[j] = True
                eslesen += 1
                break
    return 2 * eslesen / (len(ta) + len(tb))


HEDEF_ESANLAMLARI = {
    "akrannezaketi": "akranzorbaligi",   # Akran Nezaketi = Akran Zorbalığı
}


def hedef_anahtari(metin: str) -> str:
    """Hedef adlarını karşılaştırmak için boşluk/noktalama farkını yok sayan anahtar üretir.

    Örn. "Özdüzenlemeli Öğrenme" ve "Öz Düzenlemeli Öğrenme" aynı anahtarı verir:
    "ozduzenlemeliogrenme". Eş anlamlı hedefler (Akran Nezaketi -> Akran Zorbalığı)
    standart hedefin anahtarına çevrilir.
    """
    k = re.sub(r"[^a-z0-9]", "", metni_temizle(str(metin or "")))
    for es, standart in HEDEF_ESANLAMLARI.items():
        if es in k:
            k = k.replace(es, standart)
    return k


_HEDEF_LISTESI_TEMIZ = [(h, metni_temizle(h)) for h in HEDEF_LISTESI]


_HEDEF_LISTESI_ANAHTAR = [(h, hedef_anahtari(h)) for h in HEDEF_LISTESI]


def hedef_adi_temizle(metin: str) -> str:
    """Birleşik hedef hücresinden hedef adını çıkarır ve listedeki standart adla eşler."""
    if not metin:
        return ""
    m = re.sub(r"\d{2}/\d{2}/\d{4}", " ", metin)
    desenler = [
        r"GENEL\s*HEDEF", r"YEREL\s*HEDEF", r"ÖZEL\s*HEDEF", r"HEDEF\s*DIŞI",
        r"HEDEFYEREL", r"HEDEFGENEL", r"HEDEFÖZEL", r"\bGENEL\b", r"\bYEREL\b", r"\bÖZEL\b", r"\bHEDEF\b"
    ]
    for d in desenler:
        m = re.sub(d, " ", m, flags=re.IGNORECASE)
    m = re.sub(r"[,\-/:\(\)]", " ", m)
    m = re.sub(r"\s+", " ", m).strip()

    m_clean = metni_temizle(m)
    m_anahtar = hedef_anahtari(m)
    # 1) Birebir ya da hedef adının metnin içinde geçmesi (boşluk farkı ve eş anlamlılar yok sayılır)
    for h, h_anahtar in _HEDEF_LISTESI_ANAHTAR:
        if h_anahtar and (h_anahtar == m_anahtar or h_anahtar in m_anahtar):
            return h
    # 2) Metin, listedeki tam hedef adının parçasıysa (ör. "Etik" -> "Etik Davranış")
    if len(m_clean) >= 4:
        adaylar = []
        for h, h_clean in _HEDEF_LISTESI_TEMIZ:
            if h_clean and (re.search(rf"\b{re.escape(m_clean)}\b", h_clean) or h_clean.endswith(m_clean)):
                adaylar.append(h)
        if adaylar:
            adaylar.sort(key=lambda h: len(metni_temizle(h)))
            return adaylar[0]
    # 3) Kelime tabanlı benzerlik
    eslesen, en_iyi_puan = "", 0.0
    if len(m_clean) >= 6:
        for h in HEDEF_LISTESI:
            puan = _hedef_benzerligi(m, h)
            if puan > en_iyi_puan:
                eslesen, en_iyi_puan = h, puan
    if en_iyi_puan >= 0.72:
        return eslesen
    return m if m else "Belirtilmedi"


def satiri_10_sutuna_cevir(row_str: list) -> list:
    if len(row_str) < SUTUN_SAYISI:
        row_str.extend([""] * (SUTUN_SAYISI - len(row_str)))
    return row_str[:SUTUN_SAYISI]


def _excel_ac(dosya: str):
    if openpyxl is None:
        raise ImportError("openpyxl kütüphanesi yüklü değil (pip install openpyxl).")
    return openpyxl.load_workbook(dosya, data_only=True)


def _plan_satirlari(ws):
    """Aylık sayfadaki geçerli faaliyet satırları (A sütunu sayı, B sütunu dolu)."""
    for row in ws.iter_rows(values_only=True):
        if not row or len(row) < 2:
            continue
        if not str(row[0] or "").strip().isdigit():
            continue
        if not str(row[1] or "").strip():
            continue
        yield row


def _hedef_listeleri(wb) -> dict:
    """HEDEFLER sayfasındaki genel/yerel/özel hedef listelerini okur."""
    sonuc = {"GENEL": [], "YEREL": [], "ÖZEL": []}
    sayfa = next((s for s in wb.sheetnames if metni_temizle(s).strip() == "hedefler"), None)
    if not sayfa:
        return sonuc
    ws = wb[sayfa]
    kolonlar, baslik_satir = {}, None
    for r in range(1, min(ws.max_row, 15) + 1):
        for c in range(1, ws.max_column + 1):
            v = ws.cell(r, c).value
            if not isinstance(v, str):
                continue
            t = re.sub(r"\s+", " ", metni_temizle(v)).strip()
            if t == "genel hedef":
                kolonlar["GENEL"], baslik_satir = c, r
            elif t == "yerel hedef":
                kolonlar["YEREL"], baslik_satir = c, r
            elif t.startswith("ozel") and "hedef" in t:
                kolonlar["ÖZEL"], baslik_satir = c, r
    for tip, varsayilan in (("GENEL", 2), ("YEREL", 7), ("ÖZEL", 12)):
        kolonlar.setdefault(tip, varsayilan)
    bas = baslik_satir or 4
    for tip, c in kolonlar.items():
        for r in range(bas + 1, ws.max_row + 1):
            v = ws.cell(r, c).value
            if v is None:
                continue
            s = str(v).strip()
            if not s or s.isdigit():
                continue
            t = metni_temizle(s)
            if "belirlemez" in t or "hedef disi" in t or t == "sira":
                continue
            ad = hedef_adi_temizle(s)
            if ad and ad != "Belirtilmedi" and ad not in sonuc[tip]:
                sonuc[tip].append(ad)
    return sonuc


def _hedef_cozumle(tur: str, hedefler: dict, hedef_setleri: dict):
    """HEDEF TÜRÜ hücresini yorumlar -> (tip, ad, ham_tip, uyumsuz)."""
    tur = str(tur or "").strip()
    if re.search(r"DI[SŞ]I", tur, re.I):
        return "HEDEF DIŞI", "", "HEDEF DIŞI", False
    if re.search(r"ÖZEL", tur, re.I):
        ham = "ÖZEL HEDEF"
    elif re.search(r"GENEL", tur, re.I):
        ham = "GENEL HEDEF"
    elif re.search(r"YEREL", tur, re.I):
        ham = "YEREL HEDEF"
    else:
        return "HEDEF DIŞI", "", "HEDEF DIŞI", False
    tip = ham
    m_ad = re.search(r"HEDEF\s*[-–]?\s*(.+)$", tur, flags=re.I)
    ad_huc = m_ad.group(1).strip() if m_ad else ""
    if re.fullmatch(r"DI[SŞ]I", ad_huc, flags=re.I):
        ad_huc = ""
    ad = hedef_adi_temizle(ad_huc) if ad_huc else ""
    if not ad or ad == "Belirtilmedi":
        ad = next(iter(hedefler.get(ham.split()[0]) or [""]), "")
    uyumsuz = False
    if ad:
        a = hedef_anahtari(ad)
        if a in hedef_setleri.get("ÖZEL", set()):
            tip = "ÖZEL HEDEF"
        elif a in hedef_setleri.get("GENEL", set()):
            tip = "GENEL HEDEF"
        elif a in hedef_setleri.get("YEREL", set()):
            tip = "YEREL HEDEF"
        uyumsuz = tip != ham
    return tip, ad, ham, uyumsuz


def excel_kayitlari(wb) -> list:
    hedefler = _hedef_listeleri(wb)
    hedef_setleri = {k: {hedef_anahtari(h) for h in v} for k, v in hedefler.items()}

    kayitlar, yillar = [], []
    for sh in wb.sheetnames:
        sayfa_ay = AYLAR_MAP.get(metni_temizle(sh), 0)
        if not sayfa_ay:
            continue
        for row in _plan_satirlari(wb[sh]):
            cal = _h(row, 1)
            ay_say = sayfa_ay  # tarih okunamazsa sayfanın ayı geçerli
            tarih = re.sub(r"\s+", " ", _h(row, 5))
            m = re.search(r"/?0?(\d{1,2}?)/?(\d{4})", tarih)
            yil = None
            if m:
                tarih_ay, yil = int(m.group(1)), int(m.group(2))
                if 1 <= tarih_ay <= 12:
                    ay_say = tarih_ay
            if yil:
                yillar.append(yil)

            # "01-31/10/2025" gibi aralıklar dönem boyu planlamadır; yalnızca tek tarih tutulur.
            bs_metin = bt_metin = ""
            m_tek = re.search(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", tarih)
            if m_tek:
                bs_metin = bt_metin = m_tek.group(0)

            tip, ad, _ham, _uyumsuz = _hedef_cozumle(_h(row, 7), hedefler, hedef_setleri)
            hedef_hucresi = f"{tip} {ad}".strip() if ad else tip
            fal = re.sub(r"\s+", " ", _h(row, 9))
            sinif_str = ""
            for i in (13, 14):
                if _h(row, i):
                    sinif_str = _h(row, i)
                    break

            kayit = [""] * SUTUN_SAYISI
            kayit[1], kayit[2], kayit[3] = str(ay_say), cal, fal
            kayit[4], kayit[5], kayit[6], kayit[8] = bs_metin, bt_metin, hedef_hucresi, sinif_str
            kayitlar.append(kayit)

    if not kayitlar:  # Standart düzende değilse etkin sayfayı genel tablo gibi dene
        for row in wb.active.iter_rows(values_only=True):
            if not row or all(v is None for v in row):
                continue
            row_str = [str(v).strip() if v is not None else "" for v in row]
            if re.search(r"\d{4}", row_str[0]):
                kayitlar.append(satiri_10_sutuna_cevir(row_str))

    if yillar:
        ilk = min(yillar)
        donem = f"{ilk} - {ilk + 1}"
        for k in kayitlar:
            k[0] = donem
    return kayitlar


def excel_hedef_uyarilari(wb) -> list:
    """Aylık HEDEF TÜRÜ etiketi ile HEDEFLER sayfasının çeliştiği yerleri bulur."""
    hedefler = _hedef_listeleri(wb)
    hedef_setleri = {k: {hedef_anahtari(h) for h in v} for k, v in hedefler.items()}
    gruplar = {}
    for sh in wb.sheetnames:
        ay = AYLAR_MAP.get(metni_temizle(sh), 0)
        if not ay:
            continue
        for row in _plan_satirlari(wb[sh]):
            tip, ad, ham, uyumsuz = _hedef_cozumle(_h(row, 7), hedefler, hedef_setleri)
            if uyumsuz and ad and ham in ("GENEL HEDEF", "YEREL HEDEF", "ÖZEL HEDEF"):
                gruplar.setdefault((ham, ad, tip), set()).add(ay)
    uyarilar = []
    for (ham, ad, dogru), aylar in sorted(gruplar.items(), key=lambda kv: min(kv[1])):
        ay_adlari = ", ".join(AY_ADLARI[a] for a in sorted(aylar, key=ay_sira))
        uyarilar.append(
            f"{ay_adlari}: \"{ad}\" faaliyetleri \"{ham}\" olarak etiketlenmiştir; "
            f"ancak bu hedef HEDEFLER sayfasında \"{dogru}\" olarak tanımlıdır. "
            f"Değerlendirmede hedefin gerçek türü ({dogru}) esas alınmıştır."
        )
    return uyarilar


def excel_kapsam(wb) -> dict:
    """Hangi sayfaların okunduğunu ve ay bazında faaliyet sayısını raporlamak için."""
    aylik, diger = {}, []
    for sh in wb.sheetnames:
        ay = AYLAR_MAP.get(metni_temizle(sh), 0)
        if ay:
            aylik[ay] = sum(1 for _ in _plan_satirlari(wb[sh]))
        else:
            diger.append(sh)
    eksik = [AY_ADLARI[a] for a in OKUL_YILI_AYLARI if a not in aylik]
    return {"tur": "Excel", "sayfalar": list(wb.sheetnames), "aylik": aylik,
            "diger": diger, "eksik_aylar": eksik}


def hedef_tipi_ve_adi(birlesik_hucresi: str) -> tuple:
    metin = re.sub(r"\s+", " ", birlesik_hucresi).strip()
    if re.search(r"DI\u015eI", metin):
        tip = "HEDEF DI\u015eI"
    elif "GENEL" in metin:
        tip = "GENEL HEDEF"
    elif "YEREL" in metin:
        tip = "YEREL HEDEF"
    elif "\u00d6ZEL" in metin:
        tip = "\u00d6ZEL HEDEF"
    else:
        return ("HEDEF DI\u015eI", "", "")
    return (tip, hedef_adi_temizle(metin), "")


def kod_ve_kitle(yapilacak: str, siniflar: str, fal: str = "") -> tuple:
    kod = yapilacak.split("-")[0].strip() if "-" in yapilacak else yapilacak.strip()
    kitle_m = re.search(r"[kK]itle:?\s*([^|,;\n]+)", fal or "")
    if kitle_m:
        kk = metni_temizle(kitle_m.group(1))
        if "ogren" in kk:
            return kod, "ÖĞRENCİ"
        if "ogretmen" in kk:
            return kod, "ÖĞRETMEN"
        if "veli" in kk:
            return kod, "VELİ"
    k = metni_temizle(kod)
    if k.startswith("dmv"):
        return kod, "VELİ"
    if k.startswith("dm"):
        return kod, "ÖĞRETMEN"
    if k.startswith("o"):
        return kod, "ÖĞRENCİ"
    return kod, None


def duzey_bul(fal: str, yapilacak: str) -> int:
    birlesik = metni_temizle(yapilacak + " " + fal)
    for pos in [m.start() for m in re.finditer(r"duzey", birlesik)]:
        parca = birlesik[max(0, pos - 40): pos + 40]
        m = re.search(r"(\d)", parca)
        if m and m.group(1) in "123":
            return int(m.group(1))
    m = re.search(r"(\d+)\)\s*$", birlesik)
    if m and int(m.group(1)) <= 3:
        return int(m.group(1))
    return 0


def icerir(metin: str, *kelimeler: str) -> bool:
    n = metni_temizle(metin)
    return all(k in n for k in kelimeler)


def hedefleri_duzelt(faaliyetler: list) -> list:
    son_tip, son_ad = None, None
    for m in faaliyetler:
        if m["hedef_tipi"] == "HEDEF DI\u015eI":
            continue
        if m["hedef_adi"]:
            son_tip, son_ad = m["hedef_tipi"], m["hedef_adi"]
        elif son_ad:
            m["hedef_tipi"], m["hedef_adi"] = son_tip, son_ad
    return faaliyetler


def faaliyetleri_modelle(ham_kayitlar: list) -> list:
    model = []
    for h in ham_kayitlar:
        donem, ay_str, cal, fal, bs, bt, hedef, kurum, sinif, onay = satiri_10_sutuna_cevir(list(h))
        ay_temiz = ay_str.strip()
        ay = int(ay_temiz) if ay_temiz.isdigit() else AYLAR_MAP.get(metni_temizle(ay_temiz), 0)

        tip, hedef_adi, _ = hedef_tipi_ve_adi(hedef or "")
        if not tip or tip == "HEDEF DI\u015eI":
            if not (hedef or "").strip() and bt.strip():
                c_tip, c_ad, _ = hedef_tipi_ve_adi(bt)
                if c_tip and c_tip != "HEDEF DI\u015eI":
                    tip, hedef_adi = c_tip, c_ad
        kod, kitle = kod_ve_kitle(cal, sinif, fal)
        model.append({
            "donem": donem.strip(), "ay": ay, "cal": cal.strip(), "fal": fal.strip(),
            "bs": bs.strip(), "bt": bt.strip(), "hedef_tipi": tip, "hedef_adi": hedef_adi,
            "kurum": kurum.strip(), "sinif": sinif.strip(), "onay": onay.strip(),
            "kod": kod, "kitle": kitle, "duzey": duzey_bul(fal, cal),
        })
    return hedefleri_duzelt(model)


def analiz_et(faaliyetler: list, profil: str = "STANDART", okul_turu: str = "",
              okul_adi: str = "", riba_klasoru: str = None, plan_hedefleri: dict = None, ilce: str = ""):
    profil_rehber = profil != "REHBERSIZ"
    hedef_grubu = [f for f in faaliyetler if f["hedef_tipi"] != "HEDEF DI\u015eI"]

    donem = next((f["donem"] for f in faaliyetler if re.search(r"\d{4}", f["donem"])), "")

    def hedefler_tipe_gore(tip):
        return sorted({f["hedef_adi"] for f in hedef_grubu
                       if f["hedef_tipi"] == tip and f["hedef_adi"] and f["hedef_adi"] != "Belirtilmedi"})

    genel = hedefler_tipe_gore("GENEL HEDEF")
    yerel = hedefler_tipe_gore("YEREL HEDEF")
    ozel = hedefler_tipe_gore("\u00d6ZEL HEDEF")

    # HEDEFLER sayfasındaki beyan, faaliyetlerden türetilen listeden önceliklidir.
    if plan_hedefleri:
        if plan_hedefleri.get("GENEL"):
            genel = list(dict.fromkeys(plan_hedefleri["GENEL"]))
        if plan_hedefleri.get("YEREL"):
            yerel = list(dict.fromkeys(plan_hedefleri["YEREL"]))
        if plan_hedefleri.get("ÖZEL"):
            ozel = list(dict.fromkeys(plan_hedefleri["ÖZEL"]))

    kriterler = []

    def ekle(no, grup, metin, sonuc, detay="", paydaslar=None, alt_maddeler=None):
        kriterler.append({"no": no, "grup": grup, "metin": metin, "sonuc": sonuc, "detay": detay,
                          "paydaslar": paydaslar or {}, "alt_maddeler": alt_maddeler or []})

    # ---- A. HEDEFLERİN BELİRLENMESİ VE UYGUNLUĞU ----
    genel_adi = ", ".join(genel) if genel else "Belirtilmedi"
    ekle("K1", "A", "Genel Hedef Belirtilmiş mi?", "EVET" if genel else "HAYIR",
         f"Planda genel hedef olarak \"{genel_adi}\" belirlenmiştir. Bu hedef, HEDEF LİSTESİ içerisinde yer almaktadır."
         if genel else "Planda genel hedef belirtilmemiştir.")

    yerel_adi = ", ".join(yerel) if yerel else "Belirtilmedi"
    ekle("K2", "A", "Yerel Hedef Belirtilmiş mi?", "EVET" if yerel else "HAYIR",
         f"Planda yerel hedef olarak \"{yerel_adi}\" belirlenmiştir. Bu hedef, HEDEF LİSTESİ içerisinde yer almaktadır."
         if yerel else "Planda yerel hedef belirtilmemiştir.")

    riba_uyumlu_ozel = []
    if profil_rehber:
        riba_hedefler, riba_durum, riba_kaynak = riba_okul_hedefleri(okul_adi, riba_klasoru, ilce)
        riba_temiz = {hedef_anahtari(h) for h in riba_hedefler}
        riba_uyumlu_ozel = [h for h in ozel if hedef_anahtari(h) in riba_temiz]
        riba_disi = [h for h in ozel if hedef_anahtari(h) not in riba_temiz]
        ozel_metin = ", ".join(ozel) if ozel else "Tespit edilemedi"

        if riba_durum == "OK" and len(riba_uyumlu_ozel) >= len(ozel) and len(ozel) >= 2:
            k3_sonuc = "EVET"
            k3_detay = (f"Özel hedefler, okulun RİBA sonucunda belirlenen hedeflerle tam uyumlu şekilde belirlenmiştir. "
                        f"Planda yer alan özel hedefler ({', '.join(ozel)}) RİBA sonucundaki hedeflerle örtüşmektedir. "
                        f"Kaynak: {riba_kaynak}.")
        elif riba_durum == "OK":
            k3_sonuc = "HAYIR"
            k3_detay = "ÖZEL HEDEFLER RİBA SONUCUNA GÖRE TAM OLARAK BELİRLENMEMİŞTİR. "
            if len(ozel) < 2:
                k3_detay += f"Planda en az iki özel hedef belirlenmemiştir (belirlenen özel hedefler: {', '.join(ozel) if ozel else 'Yok'}). "
            if riba_uyumlu_ozel:
                k3_detay += (f"RİBA sonucuna uygun yalnızca bir özel hedef belirlenmiştir: {', '.join(riba_uyumlu_ozel)}. "
                             f"Diğer özel hedef ({', '.join(riba_disi) if riba_disi else 'Eksik'}) RİBA sonucunda okul için belirlenen hedeflerle "
                             f"({', '.join(riba_hedefler)}) uyumlu değildir. RİBA sonucuna uygun hedefin öğrenci, öğretmen ve veli "
                             f"çalışmaları ayrıca değerlendirilmiştir.")
            else:
                k3_detay += (f"RİBA sonucunda okul için belirlenen hedefler ({', '.join(riba_hedefler)}) plandaki özel hedeflere "
                             f"yansıtılmamıştır; plandaki özel hedefler: {', '.join(ozel) if ozel else 'Yok'}.")
            k3_detay += f" Kaynak: {riba_kaynak}."
        elif riba_durum == "KLASOR_YOK":
            k3_sonuc = "EVET" if len(ozel) >= 2 else "HAYIR"
            k3_detay = (f"Planda {len(ozel)} adet özel hedef belirlenmiştir ({ozel_metin}). "
                        "RİBA okul sonucu bu programda oluşturulmadığı için plandaki özel hedefler RİBA sonucuyla "
                        "karşılaştırılamamıştır. Özel hedeflerin okulunuzun RİBA sonucunda öne çıkan hedeflerden "
                        "seçildiğini kendiniz kontrol edin.")
        elif riba_durum == "HEDEF_YOK":
            k3_sonuc = "EVET" if len(ozel) >= 2 else "HAYIR"
            k3_detay = (f"Planda {len(ozel)} adet özel hedef belirlenmiştir ({ozel_metin}). "
                        f"Okul RİBA dosyasında ({riba_kaynak}) bulunmasına rağmen satırında hedef işaretlenmemiştir; "
                        "RİBA uygunluk karşılaştırması yapılamamıştır.")
        else:
            k3_sonuc = "EVET" if len(ozel) >= 2 else "HAYIR"
            k3_detay = (f"Planda {len(ozel)} adet özel hedef belirlenmiştir ({ozel_metin}). "
                        f"RİBA sonuç dosyaları okunmuştur ({riba_kaynak}); ancak \"{okul_adi}\" adlı okul bu dosyalarda "
                        "bulunamadığından RİBA uygunluk karşılaştırması yapılamamıştır. Okul RİBA çizelgesinde yer almıyor "
                        "ya da adı çok farklı yazılmış olabilir.")
        ekle("K3", "A", "Özel Hedefler RİBA Sonucuna Göre Belirlenmiş mi?", k3_sonuc, k3_detay)

        cakisan = sorted(set(ozel) & (set(genel) | set(yerel)))
        ekle("K4", "A", "Özel Hedeflerin Genel ve Yerel Hedeflerden Farklı Olması",
             "EVET" if ozel and not cakisan else "HAYIR",
             (f"Belirlenen özel hedefler ({', '.join(ozel)}), genel hedef ({genel_adi}) ve yerel hedeften ({yerel_adi}) farklıdır."
              if ozel and not cakisan else
              (f"Çakışan hedefler tespit edilmiştir: {', '.join(cakisan)}" if cakisan else "Planda özel hedef bulunamadığından karşılaştırma yapılamamıştır.")))

        liste_temiz = {hedef_anahtari(h) for h in HEDEF_LISTESI}
        liste_disinda = [h for h in ozel if hedef_anahtari(h) not in liste_temiz]
        ekle("K5", "A", "Özel Hedeflerin Hedef Listesinden Seçilmesi",
             "EVET" if ozel and not liste_disinda else "HAYIR",
             "Belirlenen tüm özel hedefler Bakanlık HEDEF LİSTESİ içerisinde yer almaktadır."
             if ozel and not liste_disinda else
             (f"Listede bulunmayan özel hedefler var: {', '.join(liste_disinda)}" if liste_disinda else "Planda özel hedef bulunamamıştır."))
    else:
        msg = "Rehber öğretmeni olmayan okullarda özel hedef belirlenmediğinden bu madde değerlendirme dışı bırakılmıştır."
        ekle("K3", "A", "Özel Hedefler RİBA Sonucuna Göre Belirlenmiş mi?", "YOK",
             "Rehber öğretmeni olmayan okullarda RİBA planlaması yapılmadığından bu madde değerlendirme dışı bırakılmıştır.")
        ekle("K4", "A", "Özel Hedeflerin Genel ve Yerel Hedeflerden Farklı Olması", "YOK", msg)
        ekle("K5", "A", "Özel Hedeflerin Hedef Listesinden Seçilmesi", "YOK", msg)

    # ---- B. HEDEFLERE YÖNELİK FAALİYET PLANLAMASI ----
    def paydas_analizi(tip, hd):
        say = {"ÖĞRENCİ": 0, "ÖĞRETMEN": 0, "VELİ": 0}
        target_hd = hedef_anahtari(hd)
        if not target_hd:  # boş hedef adı her metinde "bulunur"; yanlış eşleşmeyi engelle
            return say
        for f in faaliyetler:
            f_hd = hedef_anahtari(f["hedef_adi"])
            f_cal = hedef_anahtari(f["cal"] + " " + f["fal"])
            eslesme = f_hd == target_hd or target_hd in f_cal or (f_hd and f_hd in target_hd)
            if f["hedef_tipi"] == tip and eslesme and f["kitle"] in say:
                if f["duzey"] not in (2, 3):
                    say[f["kitle"]] += 1
        return say

    gerekli_paydas = dict(OLCUT["paydas"] if profil_rehber else OLCUT["paydas_rehbersiz"])

    def paydas_kriteri(no, etiket, hd, tip):
        say = paydas_analizi(tip, hd)
        p_durum = {p: say[p] >= gerekli_paydas[p] for p in ("ÖĞRENCİ", "ÖĞRETMEN", "VELİ")}
        gorunen_ad = hd if hd else "Belirlenemedi"
        parcalar = []
        for p in ("ÖĞRENCİ", "ÖĞRETMEN", "VELİ"):
            st = "Yeterli" if say[p] >= gerekli_paydas[p] else f"EKSİK ({say[p]}/{gerekli_paydas[p]} Planlandı)"
            parcalar.append(f"{p}: {st}")
        detay = f"Planda '{gorunen_ad}' hedefi için paydaş dağılımı: " + ", ".join(parcalar) + "."
        ekle(no, "B", f"{etiket} için Paydaş Çalışmaları (\"{gorunen_ad}\")",
             "EVET" if all(p_durum.values()) else "HAYIR", detay, p_durum)

    paydas_kriteri("K6", "Genel Hedef", genel[0] if genel else "", "GENEL HEDEF")
    paydas_kriteri("K7", "Yerel Hedef", yerel[0] if yerel else "", "YEREL HEDEF")
    if profil_rehber:
        for sira, no in ((0, "K8"), (1, "K9")):
            if len(ozel) > sira:
                is_riba = " (RİBA'ya Uygun)" if ozel[sira] in riba_uyumlu_ozel else ""
                paydas_kriteri(no, f"Özel Hedef {sira + 1}{is_riba}", ozel[sira], "\u00d6ZEL HEDEF")

    # ---- C. İÇERİK, KAPSAM VE MEVZUATA UYGUNLUK ----
    ogr_fal = [f for f in faaliyetler if f["kitle"] == "ÖĞRENCİ"]
    uyumsuz = []
    t_okul = metni_temizle(okul_turu)
    kademe = next((k for k in ("lise", "ortaokul", "ilkokul") if k in t_okul), None)
    if kademe:
        for f in faaliyetler:
            metin = metni_temizle(f["cal"] + " " + f["fal"])
            for y in KADEME_YASAK[kademe]:
                if re.search(rf"\b{re.escape(y)}\b", metin) and "riba" not in metin and "form" not in metin:
                    uyumsuz.append(f["cal"][:60])
                    break

    ekle("K10", "C", "Çalışmaların Okul Kademe ve Türüne Uygun Seçilmesi",
         "EVET" if not uyumsuz else "HAYIR",
         f"Planda yer alan çalışmalar {okul_turu or 'okul'} kademesi için mevzuata ve öğrenci gelişim seviyesine uygundur."
         if not uyumsuz else f"Uyumsuz faaliyetler tespit edilmiştir: {', '.join(uyumsuz[:3])}")

    kapsamli = [f for f in ogr_fal if f["sinif"].strip()]
    k11_ok = bool(ogr_fal and kapsamli)
    ekle("K11", "C", "Çalışmaların Tüm Öğrencilere Ulaşacak Şekilde Planlanması",
         "EVET" if k11_ok else "HAYIR",
         "Sınıf bazlı çalışmaların tüm şubelere dağıtılması ve farklı sınıf düzeylerinin ihtiyaçlarına göre özelleştirilmesi, "
         "planın tüm öğrencilere ulaşma hedefini karşılamaktadır."
         if k11_ok else "Öğrencilere yönelik sınıf bazlı çalışma bulunamadığından tüm öğrencilere ulaşma durumu doğrulanamamıştır.")

    if profil_rehber:
        riba = [f for f in faaliyetler if icerir(f["cal"] + " " + f["fal"], "riba")]
        riba_uygun = bool(riba) and all(f["ay"] in OLCUT["riba_aylari"] for f in riba if f["ay"] > 0)
        riba_ay_adi = " ya da ".join(AY_ADLARI[a] for a in OLCUT["riba_aylari"] if 0 < a <= 12)
        ekle("K12", "C", "RİBA Uygulamalarının Çalışma Takvimine Uygunluğu",
             "EVET" if riba_uygun else "HAYIR",
             "Bir sonraki yılın planlamasına esas teşkil edecek RİBA öğrenci, veli ve öğretmen formlarının uygulanması için %s ayına takvimlendirme yapılmıştır." % riba_ay_adi
             if riba_uygun else "RİBA uygulamaları için çalışma takviminde %s ayı dışında tarihler tespit edilmiştir veya RİBA çalışması bulunamamıştır." % riba_ay_adi)
    else:
        ekle("K12", "C", "RİBA Uygulamalarının Çalışma Takvimine Uygunluğu", "YOK",
             "Rehber öğretmeni olmayan okullarda RİBA planlaması yapılmadığından bu madde değerlendirme dışı bırakılmıştır.")

    # ---- D. TEMEL REHBERLİK HİZMETLERİ VE YASAL YÜKÜMLÜLÜKLER ----
    def iceren_faaliyetler(*kelimeler):
        return [f for f in faaliyetler if icerir(f["cal"] + " " + f["fal"], *kelimeler)]

    def planlanan_aylar(*kelimeler):
        return sorted({f["ay"] for f in iceren_faaliyetler(*kelimeler) if f["ay"] > 0}, key=ay_sira)

    def anahtarla(kod):
        """OLCUT["anahtarlar"][kod]: kelime grupları; bir faaliyet herhangi bir grubun bütün kelimelerini içerirse sayılır."""
        return [f for f in faaliyetler if any(icerir(f["cal"] + " " + f["fal"], *g) for g in OLCUT["anahtarlar"][kod])]

    rpd_ay = sorted({f["ay"] for f in anahtarla("K13") if f["ay"] > 0}, key=ay_sira)
    rpd_ay_metin = ", ".join(ay_etiket(a, donem) for a in rpd_ay)
    rpd_ok = bool(len(rpd_ay) >= OLCUT["rpd_en_az_ay"] or {2, 6, 9} <= set(rpd_ay) or {2, 6, 10} <= set(rpd_ay))
    ekle("K13", "D", "RPD Hizmetleri Yürütme Komisyonu Toplantıları", "EVET" if rpd_ok else "HAYIR",
         f"RPD Yürütme Komisyonu toplantıları için {rpd_ay_metin} aylarında planlama yapılmıştır." if rpd_ay
         else "RPD Hizmetleri Yürütme Komisyonu toplantıları çalışma takviminde bulunamamıştır.")

    bep = anahtarla("K14")
    ekle("K14", "D", "BEP Geliştirme Birimi Toplantıları", "EVET" if bep else "HAYIR",
         "BEP Geliştirme Birimi toplantıları için gerekli dönemlerde takvimlendirme yapılmıştır." if bep
         else "BEP Geliştirme Birimi toplantıları çalışma takviminde bulunamamıştır.")

    risk = anahtarla("K15")
    ekle("K15", "D", "Okul Risk Haritasının Oluşturulması", "EVET" if risk else "HAYIR",
         "Sınıf ve Okul Risk Haritası oluşturmaya yönelik uygulamalar planlanmıştır." if risk
         else "Okul Risk Haritası çalışmaları çalışma takviminde bulunamamıştır.")

    psk = anahtarla("K16")
    ekle("K16", "D", "Okul Psikososyal Destek Hizmetleri Toplantıları", "EVET" if psk else "HAYIR",
         "Okul Psikososyal Destek Hizmetleri toplantıları plana dahil edilmiştir." if psk
         else "Okul Psikososyal Destek Hizmetleri toplantıları çalışma takviminde bulunamamıştır.")

    akad = anahtarla("K17")
    ekle("K17", "D", "Akademik Başarıyı Artırmaya Yönelik Çalışmalar", "EVET" if akad else "HAYIR",
         "Akademik başarıyı artırma ve sınav süreçlerine yönelik çalışmalar planlanmıştır." if akad
         else "Akademik başarıyı artırmaya yönelik çalışmalar plana dahil edilmemiştir.")

    def konu_icerir(f, *kelimeler):
        return icerir(f["cal"] + " " + f["fal"], *kelimeler)

    def bagimlilik_icerir(f):
        n = metni_temizle(f["cal"] + " " + f["fal"])
        anahtarlar = ("bagimli", "uyusturucu", "tutun", "alkol", "yesilay", "tbm", "saglikli yasam",
                      "ekran bagimli", "teknoloji bagimli")
        return any(k in n for k in anahtarlar)

    siddet_f = [f for f in faaliyetler if konu_icerir(f, "siddet") or konu_icerir(f, "zorbalik")]
    bagimli_f = [f for f in faaliyetler if bagimlilik_icerir(f)]

    def alt_ekle(liste, metin, sonuc, detay):
        liste.append({"metin": metin, "sonuc": sonuc, "detay": detay})

    # K18 - Şiddetin Önlenmesi
    siddet_kontrol = []
    alt_ekle(siddet_kontrol,
             "Okul/kurum müdürlüğünce okul rehberlik ve psikolojik danışma programında şiddetin önlenmesine yönelik faaliyetlere yer verilerek çalışmaların e-Rehberlik sistemine işlenmesi",
             "EVET" if siddet_f else "HAYIR",
             (f"Planda şiddetin önlenmesine yönelik {len(siddet_f)} faaliyet yer almaktadır; bu çalışmaların e-Rehberlik sistemine işlenmesi kurum müdürlüğünün sorumluluğundadır."
              if siddet_f else "Planda şiddetin önlenmesine yönelik faaliyet bulunmamaktadır."))

    veli_siddet = [f for f in siddet_f if f["kitle"] == "VELİ" or konu_icerir(f, "veli") or konu_icerir(f, "aile")]
    alt_ekle(siddet_kontrol,
             "Okul-aile iş birliğini güçlendirerek şiddetin önlenmesinde velilerin desteğini sağlamak için gerekli tedbirlerin alınması",
             "EVET" if veli_siddet else "HAYIR",
             (f"Şiddetin önlenmesinde velilerin desteğini sağlamaya yönelik {len(veli_siddet)} veli/aile odaklı çalışma planlanmıştır."
              if veli_siddet else "Şiddetin önlenmesinde velilerin desteğini sağlamaya yönelik veli/aile odaklı çalışma bulunmamaktadır."))

    veli_tema_f = [f for f in faaliyetler if f["kitle"] == "VELİ" or konu_icerir(f, "veli") or konu_icerir(f, "aile")]
    veli_siddet_egitim = [f for f in veli_tema_f if (konu_icerir(f, "siddet") or konu_icerir(f, "kadin")
                          or konu_icerir(f, "ofke") or konu_icerir(f, "aile", "iletisim"))]
    alt_ekle(siddet_kontrol,
             "Velilere yönelik kadına yönelik şiddetle mücadele, aile içi iletişim, öfke kontrolü ve şiddetsiz toplum temalarında bilgilendirme ve farkındalık eğitimlerinin düzenlenmesi",
             "EVET" if veli_siddet_egitim else "HAYIR",
             (f"Velilere yönelik şiddetle mücadele temalarında {len(veli_siddet_egitim)} bilgilendirme ve farkındalık eğitimi planlanmıştır."
              if veli_siddet_egitim else "Velilere yönelik kadına yönelik şiddetle mücadele, aile içi iletişim, öfke kontrolü ve şiddetsiz toplum temalarında bilgilendirme/farkındalık eğitimi planda bulunmamaktadır."))

    k18_gecen = sum(1 for a in siddet_kontrol if a["sonuc"] == "EVET")
    ekle("K18", "D", "Şiddetin Önlenmesi Çalışmaları",
         "EVET" if k18_gecen == len(siddet_kontrol) else "HAYIR",
         f"Şiddetin önlenmesine yönelik kontrol listesindeki {len(siddet_kontrol)} maddenin {k18_gecen} tanesi karşılanmıştır.",
         alt_maddeler=siddet_kontrol)

    # K19 - Bağımlılıkla Mücadele (TBM)
    bagimlilik_kontrol = []

    def madde_bagimlilik_icerir(f):
        n = metni_temizle(f["cal"] + " " + f["fal"])
        if any(k in n for k in ("uyusturucu", "esrar", "eroin", "uyarici")):
            return True
        return "madde" in n and any(k in n for k in ("bagimli", "onlem", "risk", "tbm", "kullanim"))

    tbm_madde = [f for f in bagimli_f if madde_bagimlilik_icerir(f)
                 and (f["kitle"] == "ÖĞRENCİ" or konu_icerir(f, "ogrenci"))]
    tbm_veli = [f for f in bagimli_f if f["kitle"] == "VELİ" or konu_icerir(f, "veli")]
    tbm_ogretmen = [f for f in bagimli_f if f["kitle"] == "ÖĞRETMEN" or konu_icerir(f, "ogretmen") or konu_icerir(f, "personel")]
    lise_mi = kademe == "lise"
    lise_metin = "Lise öğrencilerine uyuşturucu ve madde bağımlılığı önleme modüllerinin uygulanması (TBM)"
    if lise_mi:
        alt_ekle(bagimlilik_kontrol, lise_metin, "EVET" if tbm_madde else "HAYIR",
                 (f"Öğrencilere yönelik uyuşturucu ve madde bağımlılığı önleme konulu {len(tbm_madde)} çalışma planlanmıştır."
                  if tbm_madde else "Öğrencilere yönelik uyuşturucu ve madde bağımlılığı önleme modülü çalışması planda bulunmamaktadır."))
    else:
        alt_ekle(bagimlilik_kontrol, lise_metin, "YOK",
                 f"Bu madde yalnızca lise kademesi için geçerlidir; {okul_turu or 'mevcut okul'} kademesinde uygulanmaz.")
    alt_ekle(bagimlilik_kontrol,
             "Tüm kademelerdeki velilere yönelik bağımlılık, sağlıklı yaşam, tütün/alkol/madde riskleri konulu farkındalık oturumlarının düzenlenmesi (TBM)",
             "EVET" if tbm_veli else "HAYIR",
             (f"Velilere yönelik bağımlılık ve sağlıklı yaşam konulu {len(tbm_veli)} farkındalık oturumu planlanmıştır."
              if tbm_veli else "Velilere yönelik bağımlılık, sağlıklı yaşam ve tütün/alkol/madde riskleri konulu farkındalık oturumu planda bulunmamaktadır."))
    alt_ekle(bagimlilik_kontrol,
             "Okuldaki öğretmen ve diğer personele yönelik yetişkin bağımlılık farkındalık eğitimlerinin verilmesi (TBM)",
             "EVET" if tbm_ogretmen else "HAYIR",
             (f"Öğretmen ve diğer personele yönelik yetişkin bağımlılık farkındalık eğitimine yönelik {len(tbm_ogretmen)} çalışma planlanmıştır."
              if tbm_ogretmen else "Öğretmen ve diğer personele yönelik yetişkin bağımlılık farkındalık eğitimi planda bulunmamaktadır."))

    k19_gecerli = [a for a in bagimlilik_kontrol if a["sonuc"] in ("EVET", "HAYIR")]
    k19_gecen = sum(1 for a in k19_gecerli if a["sonuc"] == "EVET")
    bagimli_durum = ("Planda teknoloji ve tütün bağımlılığı gibi konularda çalışmalar bulunmaktadır." if bagimli_f
                     else "Planda bağımlılıkla mücadeleye yönelik çalışma bulunmamaktadır.")
    k19_not = "" if len(k19_gecerli) == len(bagimlilik_kontrol) else " (Kademeye özel olan maddeler bu okul kademesinde uygulanmaz.)"
    ekle("K19", "D", "Bağımlılıkla Mücadele Çalışmaları",
         "EVET" if k19_gecerli and k19_gecen == len(k19_gecerli) else "HAYIR",
         f"Bağımlılıkla mücadele (TBM) kontrol listesindeki {len(k19_gecerli)} geçerli maddenin {k19_gecen} tanesi karşılanmıştır.{k19_not} {bagimli_durum}",
         alt_maddeler=bagimlilik_kontrol)

    # ---- Genel bakış ----
    okul_turu_duzeltilmis = okul_turu
    kurum = faaliyetler[0].get("kurum", "") if faaliyetler else ""
    if mesleki_egitim_merkezi_mi(okul_adi) or mesleki_egitim_merkezi_mi(kurum):
        okul_turu_duzeltilmis = "Lise / Ortaöğretim"
    elif "ortaokul" in metni_temizle(okul_turu) or "ortaokul" in metni_temizle(kurum):
        okul_turu_duzeltilmis = "Ortaokul"
    elif "lise" in metni_temizle(okul_turu) or "anadolu" in metni_temizle(okul_turu):
        okul_turu_duzeltilmis = "Lise / Ortaöğretim"

    # ---- RAM'in veri güncellemesiyle eklediği ölçütler ve kapattıkları ----
    for ek in OLCUT["ek_olcutler"]:
        try:
            bulunan = [f for f in faaliyetler
                       if any(icerir(f["cal"] + " " + f["fal"], *g) for g in ek["kelimeler"])
                       and (not ek.get("kitle") or f["kitle"] == ek["kitle"])]
            grup = ek.get("grup") if ek.get("grup") in ("A", "B", "C", "D") else "D"
            kademeler = ek.get("kademeler")
            if kademeler and not any(k in metni_temizle(okul_turu) for k in kademeler):
                ekle(ek["no"], grup, ek["metin"], "YOK",
                     "Bu madde %s kademesinde uygulanmaz." % (okul_turu or "bu okulun"))
                continue
            tamam = len(bulunan) >= int(ek.get("en_az", 1))
            ekle(ek["no"], grup, ek["metin"], "EVET" if tamam else "HAYIR",
                 (ek.get("var") or "Planda bu konuda {n} çalışma vardır.").replace("{n}", str(len(bulunan)))
                 if tamam else (ek.get("yok") or "Planda bu konuda yeterli çalışma bulunamamıştır."))
        except (KeyError, TypeError, ValueError):
            continue  # hatalı tanımlanmış ek ölçüt atlanır
    kriterler[:] = [k for k in kriterler if k["no"] not in OLCUT["kapali"]]

    return {
        "genel": genel, "yerel": yerel, "ozel": ozel, "olcut_surumu": OLCUT["surum"],
        "kriterler": kriterler, "profil": profil, "okul_turu": okul_turu_duzeltilmis,
        "donem": donem, "toplam_faaliyet": len(faaliyetler),
    }


def ozet_say(sonuc: dict) -> dict:
    evet = sum(1 for k in sonuc["kriterler"] if k["sonuc"] == "EVET")
    hayir = sum(1 for k in sonuc["kriterler"] if k["sonuc"] == "HAYIR")
    yok = sum(1 for k in sonuc["kriterler"] if k["sonuc"] == "YOK")
    toplam = evet + hayir
    return {"evet": evet, "hayir": hayir, "yok": yok, "toplam": toplam,
            "yuzde": round(evet / toplam * 100) if toplam else 0}


def txt_raporu_olustur(sonuc, okul_adi, cikti_yolu):
    s = []
    s.append("Bu rapor Rehberlik İş Takip programının plan kontrolüyle hazırlanmıştır; Çubuk Rehberlik ve Araştırma "
             "Merkezinin plan değerlendirme ölçütleri esas alınmıştır.")
    s.append("=" * 60)
    s.append(f"Okul: {okul_adi}")
    s.append(f"Okul Türü: {sonuc.get('okul_turu') or '-'}")
    if sonuc.get("donem"):
        s.append(f"Plan Dönemi: {sonuc['donem']}")
    if sonuc.get("dosya"):
        s.append(f"Plan Dosyası: {os.path.basename(sonuc['dosya'])}")
    s.append(f"Rapor Tarihi: {datetime.now():%d.%m.%Y %H:%M}")
    if sonuc.get("olcut_surumu"):
        s.append(f"Değerlendirme Ölçütleri: {sonuc['olcut_surumu']}")
    s.append(sonuc.get("rehber_bilgi") or ("Rehber Öğretmen: VAR" if sonuc.get("profil") != "REHBERSIZ" else "Rehber Öğretmen: YOK"))
    s.append("=" * 60)
    s.append("")

    kap = sonuc.get("kapsam") or {}
    s.append("KAPSAM BİLGİSİ (puanlamaya dahil değildir)")
    s.append("-" * 60)
    if kap.get("tur") == "Excel":
        s.append(f"İncelenen sayfalar ({len(kap['sayfalar'])}): {', '.join(kap['sayfalar'])}")
        aylik = ", ".join(f"{AY_ADLARI[a]}: {n}" for a, n in sorted(kap["aylik"].items(), key=lambda kv: ay_sira(kv[0])))
        s.append(f"Aylık plan sayfaları (faaliyet sayısı): {aylik or 'Bulunamadı'}")
        if kap["eksik_aylar"]:
            s.append(f"Aylık sayfası bulunamayan okul yılı ayları: {', '.join(kap['eksik_aylar'])}")
    elif kap.get("tur") == "PDF":
        s.append(f"Dosya türü: PDF, sayfa sayısı: {kap.get('sayfa', '?')}")
    elif kap.get("tur"):
        s.append(f"Dosya türü: {kap['tur']}")
    s.append(f"Toplam okunan faaliyet sayısı: {sonuc.get('toplam_faaliyet', 0)}")
    s.append("")

    gruplar = {
        "A": "A. Hedeflerin Belirlenmesi ve Uygunluğu\nBu bölüm, MEB tarafından belirlenen genel, yerel ve okulun kendi belirlediği özel hedeflerin plana doğru yansıtılmasını denetler.",
        "B": "B. Hedeflere Yönelik Faaliyet Planlaması\nBu bölüm, belirlenen her bir hedefe yönelik İŞ AKIŞ YÖNERGESİ uyarınca yeterli ve çeşitli faaliyetlerin planlanıp planlanmadığını denetler.",
        "C": "C. İçerik, Kapsam ve Mevzuata Uygunluk Kontrolleri\nBu bölüm, planlanan faaliyetlerin okulun yapısına, hedef kitleye ve rehberlik mevzuatının genel kurallarına uygunluğunu denetler.",
        "D": "D. Temel Rehberlik Hizmetleri ve Yasal Yükümlülükler\nBu bölüm, yönetmelik gereği planda bulunması gereken temel faaliyetleri denetler.",
    }
    grup_kriterleri = {g: [] for g in gruplar}
    for k in sonuc["kriterler"]:
        grup_kriterleri[k["grup"]].append(k)

    index = 1
    for g_kod, g_baslik in gruplar.items():
        s.append(g_baslik)
        s.append("-" * 60)
        for k in grup_kriterleri[g_kod]:
            isaret = "[x]" if k["sonuc"] == "EVET" else ("[-]" if k["sonuc"] == "YOK" else "[ ]")
            s.append(f"{isaret} {index}. {k['metin']}")
            for p, p_durum in (k["paydaslar"] or {}).items():
                p_ad = {"ÖĞRENCİ": "Öğrenci", "ÖĞRETMEN": "Öğretmen", "VELİ": "Veli"}.get(p, p)
                s.append(f"    {'[x]' if p_durum else '[ ]'} {p_ad} Çalışmaları")
            s.append(f"Değerlendirme: {k['detay']}")
            for j, a in enumerate(k.get("alt_maddeler", []), start=1):
                a_isaret = {"EVET": "[x]", "HAYIR": "[ ]"}.get(a["sonuc"], "[-]")
                s.append(f"    {a_isaret} {index}.{j} {a['metin']}")
                s.append(f"    Değerlendirme: {a['detay']}")
            s.append("")
            index += 1

    uyarilar = sonuc.get("uyarilar") or []
    if uyarilar:
        s += ["", "-" * 60, "UYARILAR / PLAN İÇİ TUTARSIZLIKLAR", "-" * 60,
              "Aylık plan sayfalarındaki \"HEDEF TÜRÜ\" etiketi ile HEDEFLER sayfasındaki tanımlar arasında uyuşmazlık tespit edilmiştir:"]
        s += [f"  - {u}" for u in uyarilar]
        s += ["", "Bu tutarsızlıklar puanlamayı etkilemez; ancak planın ilgili aylarındaki \"HEDEF TÜRÜ\" alanlarının düzeltilmesi önerilir."]

    s += ["", "-" * 60, "ÖZET ve ÖNERİLER", "-" * 60]
    oz = ozet_say(sonuc)
    if oz["toplam"]:
        s.append(f"Sonuç: {oz['evet']}/{oz['toplam']} kriter (%{oz['yuzde']}) karşılanmıştır.")
    if oz["yok"]:
        s.append(f"({oz['yok']} kriter bu okul için uygulanmadığından ([-]) puanlamaya dahil edilmemiştir.)")
    if oz["hayir"]:
        s += ["", "Geliştirilmesi Gereken Alanlar:"]
        for k in sonuc["kriterler"]:
            if k["sonuc"] == "HAYIR":
                s.append(f"  - {k['metin']}")
                s.append(f"      {k['detay']}")
                for a in k.get("alt_maddeler", []):
                    if a["sonuc"] == "HAYIR":
                        s.append(f"      - {a['metin']}")
                        s.append(f"          {a['detay']}")
    s += ["", "-" * 60,
          "NOT: Bu kontrol otomatik yapılır. Planınızı göndermeden önce eksik görünen maddeleri gözden geçirin. Değerlendirmede "
          "hatalı bir yer görürseniz programın Yardım menüsündeki 'Hata ya da eksik bildir' ile iletebilirsiniz."]

    metin_icerik = "\n".join(s)
    if cikti_yolu:
        with open(cikti_yolu, "w", encoding="utf-8-sig") as f:
            f.write(metin_icerik)
    return cikti_yolu, metin_icerik


def mesleki_egitim_merkezi_mi(metin: str) -> bool:
    """Mesleki Eğitim Merkezi (MEM) lise kademesindedir.
    'Mesleki Eğitim Merkezi', 'Mesleki Egitim Mrk.', 'MEM', 'Meslek Eğitim Merkezi' yazımlarını tanır."""
    t = metni_temizle(metin)
    if re.search(r"\bmeslek\w*\s+egitim\s+merk", t):
        return True
    return bool(re.search(r"\bmem\b", t))


def okul_turu_tespit(okul_adi: str, dosya: str = ""):
    okul_metni = metni_temizle(okul_adi + " " + dosya)
    if mesleki_egitim_merkezi_mi(okul_adi) or mesleki_egitim_merkezi_mi(os.path.basename(dosya or "")):
        return "Lise / Ortaöğretim"
    if "ortaokul" in okul_metni:
        return "Ortaokul"
    if "lise" in okul_metni or "anadolu" in okul_metni or "imam hatip" in okul_metni:
        return "Lise / Ortaöğretim"
    if "ilkokul" in okul_metni:
        return "İlkokul"
    if "anaokul" in okul_metni or "anasinifi" in okul_metni or "okul oncesi" in okul_metni:
        return "Okul Öncesi"
    return "Ortaokul"  # dosya adından anlaşılamazsa varsayılan




# ---------------------------------------------------------------- Rehberlik İş Takip için giriş noktası
def denetle(dosya, okul_adi="", riba_hedefleri=None, veri_dosyasi=None):
    """Planı kontrol eder. veri_dosyasi: RAM'in güncel ölçütlerini içeren guncel_veri.json.
    Dönüş: sonuç sözlüğü (kriterler, uyarilar, kapsam, ozet...)."""
    olcutleri_uygula(veri_dosyasi)
    wb = _excel_ac(dosya)
    ham = excel_kayitlari(wb)
    if not ham:
        raise PlanOkunamadi("Planda e-Rehberlik aylık plan sayfaları bulunamadı; kontrol yapılamadı.")
    plan_hedefleri, uyarilar, kapsam = _hedef_listeleri(wb), excel_hedef_uyarilari(wb), excel_kapsam(wb)
    faaliyetler = faaliyetleri_modelle(ham)
    if not okul_adi:
        okul_adi = next((f["kurum"] for f in faaliyetler if f.get("kurum")), "") or os.path.basename(dosya)
    okul_turu = okul_turu_tespit(okul_adi, os.path.basename(dosya))
    sonuc = analiz_et(faaliyetler, "STANDART", okul_turu, okul_adi, riba_hedefleri, plan_hedefleri, "")
    sonuc.update({"uyarilar": uyarilar, "kapsam": kapsam, "dosya": dosya, "okul": okul_adi,
                  "rehber_bilgi": "Rehber Öğretmen: VAR", "ozet": ozet_say(sonuc)})
    return sonuc


def eksikler_metni(sonuc):
    """Öğretmene gösterilecek kısa metin: önce sonuç, sonra eksikler ve hatalar."""
    oz = sonuc["ozet"]
    s = ["Planınızda %d ölçütten %d tanesi karşılanıyor (%%%d)." % (oz["toplam"], oz["evet"], oz["yuzde"])]
    eksik = [k for k in sonuc["kriterler"] if k["sonuc"] == "HAYIR"]
    kap = sonuc.get("kapsam") or {}
    if not eksik and not sonuc.get("uyarilar") and not (kap.get("eksik_aylar") and kap.get("aylik")):
        s.append("Eksik ya da hatalı bir madde bulunmadı.")
        return "\n".join(s)
    if eksik:
        s += ["", "EKSİKLER (%d):" % len(eksik)]
        for i, k in enumerate(eksik, 1):
            s.append("%d. %s" % (i, k["metin"]))
            s.append("   " + k["detay"])
            for a in k.get("alt_maddeler", []):
                if a["sonuc"] == "HAYIR":
                    s.append("   - " + a["detay"])
    if kap.get("eksik_aylar") and kap.get("aylik"):  # tek sayfalık planlarda ay sayfası yoktur
        s += ["", "Planda sayfası olmayan aylar: " + ", ".join(kap["eksik_aylar"])]
    if sonuc.get("uyarilar"):
        s += ["", "HEDEF TÜRÜ HATALARI (aylık sayfalarla HEDEFLER sayfası uyuşmuyor):"]
        s += ["- " + u for u in sonuc["uyarilar"]]
    s += ["", "Ayrıntılı rapor için 'Ayrıntılı raporu aç' düğmesine basın."]
    return "\n".join(s)


def riba_hedeflerini_kaydet(veri, ozel_hedefler):
    """RİBA okul sonucu oluşturulurken seçilen özel hedefleri saklar (plan kontrolünde kullanılır)."""
    temiz = [h.strip() for h in ozel_hedefler if h and h.strip()]
    if temiz:
        eski = riba_hedeflerini_al(veri)
        veri.ayar_yaz("riba_ozel_hedefler", json.dumps(list(dict.fromkeys(eski + temiz)) if
                                                       veri.ayar("riba_ozel_tarih")[:7] == datetime.now().strftime("%Y-%m")
                                                       else temiz, ensure_ascii=False))
        veri.ayar_yaz("riba_ozel_tarih", datetime.now().strftime("%Y-%m-%d"))


def riba_hedeflerini_al(veri):
    try:
        return [h for h in json.loads(veri.ayar("riba_ozel_hedefler", "[]")) if h]
    except ValueError:
        return []


_VARSAYILAN_HEDEF_LISTESI = list(HEDEF_LISTESI)
