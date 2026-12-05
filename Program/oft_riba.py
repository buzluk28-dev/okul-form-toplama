# -*- coding: utf-8 -*-
"""RİBA (Rehberlik İhtiyacı Belirleme Anketi) sonuç çizelgeleri.

ÖRGM'nin resmi çizelgeleriyle çalışır (S.Ç.13.a Sınıf Sonuç Çizelgesi, S.Ç.14.a Okul Sonuç Çizelgesi).
Yönergeye göre:
  * Öğrenci yanıtlarını sınıf rehber öğretmeni, veli ve öğretmen yanıtlarını okulun rehber öğretmeni girer
    (okul öncesinde hepsini rehber öğretmen girer). Her madde için yalnızca bir seçeneğe 1 verilir.
  * Okul rehber öğretmeni her sınıf çizelgesinin "Sonuç" sayfasındaki ASP sütununu, okul sonuç çizelgesinin
    "Sonuç" sayfasında SINIFLAR başlığının altına sırayla (yalnızca değer olarak) yapıştırır.
  * Okulun özel hedeflerini belirleyip Yönerge sayfasındaki tabloya yazar ve dosyayı RAM'e elektronik ortamda gönderir.

ASP değerleri dosyadaki formüller okunarak burada hesaplanır (Excel'in kaydettiği eski değerlere güvenilmez).
Dosyanın kendisi (resimler, formüller, biçimler) bozulmasın diye okul çizelgesi XML düzeyinde doldurulur.
"""
import os
import re
import statistics
import zipfile

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

KADEMELER = ("Okul Öncesi", "İlkokul", "Ortaokul", "Lise")
GRUP_ADLARI = {"ogrenci": "öğrenci", "veli": "veli", "ogretmen": "öğretmen"}


def _katla(metin):
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosucgiosuaiu")
    return re.sub(r"[^a-z0-9]", "", str(metin or "").replace("İ", "i").replace("I", "ı").lower().translate(tablo))


# ======================================================================
# Küçük Excel formül hesaplayıcı (çizelgelerde geçen formüller için yeterli)
# ======================================================================
class HesapHatasi(Exception):
    pass


_TOKEN = re.compile(r"""
    (?P<sayi>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?) |
    (?P<metin>"(?:[^"]|"")*") |
    (?P<ref>(?:(?:'[^']+'|[A-Za-zÇĞİÖŞÜçğıöşü_][\wÇĞİÖŞÜçğıöşü.]*)!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?) |
    (?P<fonk>[A-Za-z_][\w.]*)\( |
    (?P<op><=|>=|<>|[-+*/^&=<>(),:]) |
    (?P<bos>\s+)
""", re.X)


class Hesaplayici:
    def __init__(self, wb):
        self.wb = wb
        self.bellek = {}

    def _sayfa(self, ad):
        for ws in self.wb.worksheets:
            if ws.title.lower() == ad.lower():
                return ws
        raise HesapHatasi("sayfa yok: %s" % ad)

    def deger(self, sayfa, adres):
        anahtar = (sayfa.lower(), adres.replace("$", "").upper())
        if anahtar in self.bellek:
            v = self.bellek[anahtar]
            if isinstance(v, HesapHatasi):
                raise v
            return v
        self.bellek[anahtar] = HesapHatasi("döngüsel başvuru")
        try:
            hucre = self._sayfa(sayfa)[anahtar[1]]
            v = hucre.value
            if isinstance(v, str) and v.startswith("="):
                v = self.formul(v[1:], sayfa)
                if v is None:  # Excel'de boş hücreye başvuran formül 0 verir
                    v = 0.0
            self.bellek[anahtar] = v
            return v
        except HesapHatasi as e:
            self.bellek[anahtar] = e
            raise

    # --- ayrıştırma
    def formul(self, metin, sayfa):
        eski = (getattr(self, "tokenler", None), getattr(self, "i", 0), getattr(self, "sayfa", None))
        tokenler = []
        konum = 0
        while konum < len(metin):
            m = _TOKEN.match(metin, konum)
            if not m:
                raise HesapHatasi("formül anlaşılamadı: %s" % metin)
            konum = m.end()
            if m.lastgroup != "bos":
                tokenler.append((m.lastgroup, m.group(m.lastgroup)))
        self.tokenler, self.i, self.sayfa = tokenler, 0, sayfa
        try:
            return self._karsilastirma()
        finally:
            self.tokenler, self.i, self.sayfa = eski

    def _bak(self):
        return self.tokenler[self.i] if self.i < len(self.tokenler) else (None, None)

    def _al(self):
        t = self._bak()
        self.i += 1
        return t

    def _karsilastirma(self):
        sol = self._toplama()
        while self._bak()[1] in ("=", "<>", "<", ">", "<=", ">="):
            op = self._al()[1]
            sag = self._toplama()
            a, b = _karsilastirilabilir(sol), _karsilastirilabilir(sag)
            sol = {"=": a == b, "<>": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
        return sol

    def _toplama(self):
        sol = self._carpma()
        while self._bak()[1] in ("+", "-", "&"):
            op = self._al()[1]
            sag = self._carpma()
            if op == "&":
                sol = _metin(sol) + _metin(sag)
            else:
                sol = _sayi(sol) + _sayi(sag) if op == "+" else _sayi(sol) - _sayi(sag)
        return sol

    def _carpma(self):
        sol = self._us()
        while self._bak()[1] in ("*", "/"):
            op = self._al()[1]
            sag = self._us()
            if op == "*":
                sol = _sayi(sol) * _sayi(sag)
            else:
                if _sayi(sag) == 0:
                    raise HesapHatasi("#SAYI/0!")
                sol = _sayi(sol) / _sayi(sag)
        return sol

    def _us(self):
        sol = self._tekli()
        while self._bak()[1] == "^":
            self._al()
            sol = _sayi(sol) ** _sayi(self._tekli())
        return sol

    def _tekli(self):
        if self._bak()[1] in ("+", "-"):
            op = self._al()[1]
            v = self._tekli()
            return v if op == "+" else -_sayi(v)  # Excel'de tekli + metni de olduğu gibi bırakır
        return self._oge()

    def _oge(self):
        tur, deger = self._al()
        if tur == "sayi":
            return float(deger)
        if tur == "metin":
            return deger[1:-1].replace('""', '"')
        if tur == "ref":
            hedef = self._ref(deger)
            if isinstance(hedef, list):
                return hedef
            return hedef()
        if tur == "fonk":
            ad = deger.upper().replace("_XLFN.", "")
            argumanlar = []
            if self._bak()[1] != ")":
                while True:
                    argumanlar.append(self._arguman())
                    if self._bak()[1] == ",":
                        self._al()
                        continue
                    break
            if self._al()[1] != ")":
                raise HesapHatasi("parantez kapanmadı")
            return self._fonksiyon(ad, argumanlar)
        if deger == "(":
            v = self._karsilastirma()
            if self._al()[1] != ")":
                raise HesapHatasi("parantez kapanmadı")
            return v
        raise HesapHatasi("beklenmeyen: %s" % deger)

    def _arguman(self):
        # Aralık (A1:B5) ya da ifade; parantezli aralık ((C3:AA3)) de olur
        tur, deger = self._bak()
        if tur == "ref" and ":" in deger and self.tokenler[self.i + 1][1] in (",", ")"):
            self._al()
            return self._ref(deger)
        if deger == "(" and self.i + 2 < len(self.tokenler) and self.tokenler[self.i + 1][0] == "ref" \
                and ":" in self.tokenler[self.i + 1][1] and self.tokenler[self.i + 2][1] == ")":
            self._al()
            aralik = self._ref(self._al()[1])
            self._al()
            return aralik
        return self._karsilastirma()

    def _ref(self, metin):
        if "!" in metin:
            sayfa, adres = metin.rsplit("!", 1)
            sayfa = sayfa.strip("'")
        else:
            sayfa, adres = self.sayfa, metin
        adres = adres.replace("$", "")
        if ":" in adres:
            a, b = adres.split(":")
            ka, ra = re.match(r"([A-Z]+)(\d+)", a).groups()
            kb, rb = re.match(r"([A-Z]+)(\d+)", b).groups()
            k1, k2 = sorted((column_index_from_string(ka), column_index_from_string(kb)))
            r1, r2 = sorted((int(ra), int(rb)))
            degerler = []
            for r in range(r1, r2 + 1):
                for k in range(k1, k2 + 1):
                    degerler.append(self._guvenli(sayfa, "%s%d" % (get_column_letter(k), r)))
            return degerler
        return lambda: self.deger(sayfa, adres)

    def _guvenli(self, sayfa, adres):
        try:
            return self.deger(sayfa, adres)
        except HesapHatasi as e:
            return e

    def _fonksiyon(self, ad, arg):
        def sayilar(liste):
            sonuc = []
            for a in liste:
                ogeler = a if isinstance(a, list) else [a]
                for o in ogeler:
                    if isinstance(o, HesapHatasi):
                        raise o
                    if isinstance(o, bool):
                        if not isinstance(a, list):
                            sonuc.append(float(o))
                    elif isinstance(o, (int, float)):
                        sonuc.append(float(o))
                    elif o is None or isinstance(o, str):
                        if not isinstance(a, list) and o is not None:
                            sonuc.append(_sayi(o))
            return sonuc
        if ad == "SUM":
            return sum(sayilar(arg))
        if ad == "AVERAGE":
            s = sayilar(arg)
            if not s:
                raise HesapHatasi("#SAYI/0!")
            return sum(s) / len(s)
        if ad in ("STDEV", "STDEV.S"):
            s = sayilar(arg)
            if len(s) < 2:
                raise HesapHatasi("#SAYI/0!")
            return statistics.stdev(s)
        if ad == "COUNT":
            return float(len(sayilar(arg)))
        if ad == "MAX":
            return max(sayilar(arg) or [0.0])
        if ad == "MIN":
            return min(sayilar(arg) or [0.0])
        if ad == "IF":
            kosul = arg[0]
            if isinstance(kosul, list):
                raise HesapHatasi("IF içinde aralık")
            dogru = bool(kosul) if not isinstance(kosul, str) else bool(kosul)
            if dogru:
                return arg[1] if len(arg) > 1 else True
            return arg[2] if len(arg) > 2 else False
        if ad == "AND":
            return all(bool(x) for x in arg)
        if ad == "OR":
            return any(bool(x) for x in arg)
        if ad == "ROUND":
            return round(_sayi(arg[0]), int(_sayi(arg[1])))
        if ad == "ABS":
            return abs(_sayi(arg[0]))
        if ad == "SQRT":
            return _sayi(arg[0]) ** 0.5
        raise HesapHatasi("desteklenmeyen işlev: %s" % ad)


def _sayi(v):
    if isinstance(v, HesapHatasi):
        raise v
    if v is None or v == "":
        return 0.0
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, list):
        raise HesapHatasi("#DEĞER!")
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        raise HesapHatasi("#DEĞER!")


def _metin(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _karsilastirilabilir(v):
    if isinstance(v, HesapHatasi):
        raise v
    if v is None:
        return 0.0
    if isinstance(v, (int, float, bool)):
        return float(v)
    return str(v).lower()


# ======================================================================
# Sınıf sonuç çizelgesini okuma
# ======================================================================
def _sayfa_bul(wb, ad):
    for ws in wb.worksheets:
        if _katla(ws.title) == _katla(ad):
            return ws
    return None


def _grup_incele(ws):
    """Veri girilen bir sayfadaki (öğrenci/veli/öğretmen) yanıtlayıcı sayısını ve hatalı satırları bulur."""
    sutunlar = [c.column for c in ws[2] if isinstance(c.value, str) and c.value.strip().upper() in ("A", "B")]
    if len(sutunlar) < 2:
        return {"kisi": 0, "madde": 0, "hatali": [], "gecersiz": []}
    madde = len(sutunlar) // 2
    kisi, hatali, gecersiz = 0, [], []
    for r in range(3, 72):
        dolu = False
        for m in range(madde):
            a = ws.cell(r, sutunlar[2 * m]).value
            b = ws.cell(r, sutunlar[2 * m + 1]).value
            for v in (a, b):
                if v not in (None, "", 0, 1, "0", "1") and not (isinstance(v, float) and v in (0.0, 1.0)):
                    gecersiz.append("%d. satır M%d" % (r - 2, m + 1))
            try:
                ta, tb = _sayi(a), _sayi(b)
            except HesapHatasi:
                continue
            if ta or tb:
                dolu = True
            if ta >= 1 and tb >= 1:
                hatali.append("%d. kişi, M%d" % (r - 2, m + 1))
        if dolu:
            kisi += 1
    return {"kisi": kisi, "madde": madde, "hatali": hatali, "gecersiz": gecersiz[:10]}


def kademe_bul(hedef_sayisi, gruplar, dosya_adi=""):
    a = _katla(dosya_adi)
    for k in KADEMELER:
        if _katla(k) in a:
            return k
    if "ogrenci" not in gruplar:
        return "Okul Öncesi"
    return {38: "İlkokul", 39: "Ortaokul", 40: "Lise", 27: "Okul Öncesi"}.get(hedef_sayisi, "")


def sinif_cizelgesi_oku(yol):
    """Bir RİBA sınıf sonuç çizelgesini okur.
    Dönüş: {'kademe', 'hedefler': [(hedef adı, ASP ya da None)], 'gruplar': {grup: bilgi}, 'sorunlar': [..],
            'hesaplanamadi': bool}"""
    wb = openpyxl.load_workbook(yol)
    sonuc_ws = _sayfa_bul(wb, "sonuc") or _sayfa_bul(wb, "sonuç")
    if sonuc_ws is None:
        raise ValueError("Bu dosya RİBA sınıf sonuç çizelgesine benzemiyor (\"sonuç\" sayfası yok).")
    asp = hedef = None
    for row in sonuc_ws.iter_rows(min_row=1, max_row=4):
        for c in row:
            if isinstance(c.value, str):
                if c.value.strip().upper() == "ASP":
                    asp = c
                elif c.value.strip().upper() == "HEDEFLER":
                    hedef = c
    if asp is None or hedef is None:
        raise ValueError("Bu dosyada ASP sütunu bulunamadı; RİBA sınıf sonuç çizelgesi olduğundan emin olun.")
    gruplar = {}
    for g in ("ogrenci", "veli", "ogretmen"):
        ws = _sayfa_bul(wb, g)
        if ws is not None:
            gruplar[g] = _grup_incele(ws)
    h = Hesaplayici(wb)
    hedefler, hatalar = [], set()
    r = asp.row + 1
    while r <= sonuc_ws.max_row:
        no = sonuc_ws.cell(r, 1).value
        if no is None or (isinstance(no, str) and not no.strip().isdigit()):
            break
        try:
            ad = h.deger(sonuc_ws.title, "%s%d" % (get_column_letter(hedef.column), r))
        except HesapHatasi:
            ad = ""
        try:
            puan = _sayi(h.deger(sonuc_ws.title, "%s%d" % (get_column_letter(asp.column), r)))
        except HesapHatasi as e:
            puan = None
            hatalar.add(str(e))
        hedefler.append((str(ad or "").strip(), puan))
        r += 1
    sorunlar = []
    for g, b in gruplar.items():
        if b["kisi"] == 0:
            if g == "ogrenci":
                sorunlar.append("Öğrenci sayfasına hiç veri girilmemiş (ilkokulda öğrenci anketi yalnız 3. ve 4. "
                                "sınıflara uygulanır).")
            else:
                sorunlar.append("%s sayfasına hiç veri girilmemiş (bu yanıtları okulun rehber öğretmeni girer)."
                                % GRUP_ADLARI[g].capitalize())
        if b["hatali"]:
            sorunlar.append("%s sayfasında A ve B'nin ikisine birden 1 verilmiş (hatalı giriş): %s%s" % (
                GRUP_ADLARI[g].capitalize(), ", ".join(b["hatali"][:6]), " ..." if len(b["hatali"]) > 6 else ""))
        if b["gecersiz"]:
            sorunlar.append("%s sayfasında 0 ve 1 dışında değer var: %s" % (
                GRUP_ADLARI[g].capitalize(), ", ".join(b["gecersiz"][:6])))
    hesaplanamadi = any(p is None for _, p in hedefler) or not hedefler
    if hesaplanamadi:
        sorunlar.append("Çizelge ASP puanlarını hesaplayamıyor (%s). Genellikle bir grubun (öğrenci, veli ya da "
                        "öğretmen) sayfası boş olduğunda olur." % ", ".join(sorted(hatalar)) if hatalar else
                        "Çizelge ASP puanlarını hesaplayamıyor.")
    return {"kademe": kademe_bul(len(hedefler), gruplar, os.path.basename(yol)), "hedefler": hedefler,
            "gruplar": gruplar, "sorunlar": sorunlar, "hesaplanamadi": hesaplanamadi, "yol": yol}


def sube_tahmin(dosya_adi):
    """Dosya adından şube tahmini: '4-A', '10/C', 'Anasınıfı-A', '5 B' gibi."""
    ad = os.path.splitext(os.path.basename(dosya_adi))[0]
    m = re.search(r"(?<!\d)(1[0-2]|[1-9])\s*[-/ .]?\s*([A-ZÇĞİÖŞÜ])(?![a-zçğıöşü])", ad)
    if m:
        return "%s-%s" % (m.group(1), m.group(2))
    m = re.search(r"(Anas[ıi]n[ıi]f[ıi]|Ana\s*s[ıi]n[ıi]f[ıi]|Kre[şs])\s*[-/ ]?\s*([A-ZÇĞİÖŞÜ])?", ad, re.I)
    if m:
        return ("Anasınıfı-%s" % m.group(2)) if m.group(2) else "Anasınıfı"
    return ad


# ======================================================================
# Okul sonuç çizelgesini doldurma
# ======================================================================
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_N = "{%s}" % NS


def okul_sablonu_incele(yol):
    """Okul sonuç çizelgesindeki hedef satırlarını ve sınıf sütunlarını bulur."""
    wb = openpyxl.load_workbook(yol)
    ws = _sayfa_bul(wb, "sonuç") or _sayfa_bul(wb, "sonuc")
    if ws is None:
        raise ValueError("Okul sonuç çizelgesinde \"Sonuç\" sayfası bulunamadı.")
    ort = sira = None
    for row in ws.iter_rows(min_row=1, max_row=4):
        for c in row:
            if isinstance(c.value, str) and _katla(c.value) == "ortalama":
                ort = c
            if isinstance(c.value, str) and _katla(c.value) == "sirasi":
                sira = c
    if ort is None:
        raise ValueError("Okul sonuç çizelgesinde ORTALAMA sütunu bulunamadı.")
    satirlar = []
    r = ort.row + 1
    while r <= ws.max_row and isinstance(ws.cell(r, 1).value, (int, float)):
        satirlar.append((r, str(ws.cell(r, 2).value or "").strip()))
        r += 1
    sinif_sutunlari = list(range(3, ort.column))
    yonerge = wb.worksheets[0]
    ozel = []
    for row in yonerge.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.strip() in ("1.", "2.", "3.", "4.", "5."):
                ozel.append(c.coordinate)
    return {"sayfa": ws.title, "baslik_satiri": ort.row, "satirlar": satirlar, "sinif_sutunlari": sinif_sutunlari,
            "ortalama_sutunu": ort.column, "sira_sutunu": sira.column if sira else None,
            "yonerge": yonerge.title, "ozel_hucreler": ozel}


def hedefler_uyumlu_mu(sinif_hedefleri, okul_satirlari):
    """Sınıf çizelgesindeki hedef sırası okul çizelgesindekiyle aynı mı? (Yalnız sayı ve adlar kabaca karşılaştırılır)"""
    if len(sinif_hedefleri) != len(okul_satirlari):
        return False, "Sınıf çizelgesinde %d, okul çizelgesinde %d hedef var." % (len(sinif_hedefleri), len(okul_satirlari))
    farkli = [i + 1 for i, ((a, _), (_, b)) in enumerate(zip(sinif_hedefleri, okul_satirlari))
              if a and b and _katla(a)[:12] != _katla(b)[:12]]
    if len(farkli) > len(okul_satirlari) // 3:
        return False, "Hedef adları sırayla uyuşmuyor (ör. %s. satır)." % farkli[0]
    return True, ""


def okul_sonucu_hesapla(siniflar, satir_sayisi):
    """siniflar: [(şube, [asp,...])]. Dönüş: [(ortalama, sıra)] her hedef satırı için."""
    ortalamalar = []
    for i in range(satir_sayisi):
        degerler = [p[i] for _, p in siniflar if i < len(p) and p[i] is not None]
        ortalamalar.append(sum(degerler) / len(degerler) if degerler else None)
    gecerli = sorted([o for o in ortalamalar if o is not None], reverse=True)
    return [(o, (gecerli.index(o) + 1) if o is not None else None) for o in ortalamalar]


def _sayfa_xml_yolu(z, sayfa_adi):
    import xml.etree.ElementTree as ET
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    hedef = {r.get("Id"): r.get("Target") for r in rels}
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    for s in wb.find(_N + "sheets"):
        if s.get("name") == sayfa_adi:
            t = hedef[s.get(rid)]
            return t.lstrip("/") if t.startswith("/") else "xl/" + t
    raise ValueError("sayfa bulunamadı: %s" % sayfa_adi)


# Sayfa XML'i metin olarak düzenlenir (ek kütüphane gerekmez; dosyadaki diğer her şey olduğu gibi kalır)
_HUCRE_RE = re.compile(r'<c\b[^>]*?(?:/>|>.*?</c>)', re.S)


def _xml_kacis(metin):
    return metin.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _kol(ref):
    return column_index_from_string(re.match(r"[A-Z]+", ref).group(0))


def _hucre_xml(eski, ref, deger, formul_kalsin):
    nitelik = ""
    formul = ""
    if eski:
        m = re.match(r'<c\b([^>]*?)(/?)>', eski)
        nitelik = re.sub(r'\s(r|t)="[^"]*"', "", m.group(1))
        if formul_kalsin:
            f = re.search(r'<f\b[^>]*?(?:/>|>.*?</f>)', eski, re.S)
            formul = f.group(0) if f else ""
    if deger is None:
        return '<c r="%s"%s>%s</c>' % (ref, nitelik, formul) if formul else '<c r="%s"%s/>' % (ref, nitelik)
    if isinstance(deger, str):
        if formul:
            return '<c r="%s"%s t="str">%s<v>%s</v></c>' % (ref, nitelik, formul, _xml_kacis(deger))
        return '<c r="%s"%s t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, nitelik, _xml_kacis(deger))
    d = float(deger)
    v = str(int(d)) if d.is_integer() else repr(d)
    return '<c r="%s"%s>%s<v>%s</v></c>' % (ref, nitelik, formul, v)


def _hucre_yaz(xml, ref, deger, formul_kalsin=False):
    rno = int(re.search(r"\d+", ref).group(0))
    kol = _kol(ref)
    satir_re = re.compile(r'<row\b[^>]*?\br="%d"[^>]*?(?:/>|>.*?</row>)' % rno, re.S)
    m = satir_re.search(xml)
    if not m:
        yeni_satir = '<row r="%d">%s</row>' % (rno, _hucre_xml("", ref, deger, formul_kalsin))
        for r in re.finditer(r'<row\b[^>]*?\br="(\d+)"', xml):
            if int(r.group(1)) > rno:
                return xml[:r.start()] + yeni_satir + xml[r.start():]
        if "<sheetData/>" in xml:
            return xml.replace("<sheetData/>", "<sheetData>%s</sheetData>" % yeni_satir, 1)
        i = xml.index("</sheetData>")
        return xml[:i] + yeni_satir + xml[i:]
    satir = m.group(0)
    if satir.endswith("/>"):
        satir = satir[:-2] + "></row>"
    acilis = re.match(r'<row\b[^>]*>', satir).group(0)
    govde = satir[len(acilis):-len("</row>")]
    hucreler = list(_HUCRE_RE.finditer(govde))
    yeni = None
    for h in hucreler:
        hr = re.search(r'\br="([A-Z]+\d+)"', h.group(0)).group(1)
        if _kol(hr) == kol:
            yeni = govde[:h.start()] + _hucre_xml(h.group(0), ref, deger, formul_kalsin) + govde[h.end():]
            break
        if _kol(hr) > kol:
            yeni = govde[:h.start()] + _hucre_xml("", ref, deger, formul_kalsin) + govde[h.start():]
            break
    if yeni is None:
        yeni = govde + _hucre_xml("", ref, deger, formul_kalsin)
    # Satırın 'spans' bilgisi yeni sütunu kapsamayabilir; Excel spans'ı yalnız ipucu sayar, kaldırmak güvenli
    acilis = re.sub(r'\sspans="[^"]*"', "", acilis)
    return xml[:m.start()] + acilis + yeni + "</row>" + xml[m.end():]


def _tam_hesaplama_ac(wb_xml):
    if "<calcPr" in wb_xml:
        if "fullCalcOnLoad" in wb_xml:
            return re.sub(r'fullCalcOnLoad="[^"]*"', 'fullCalcOnLoad="1"', wb_xml)
        return wb_xml.replace("<calcPr", '<calcPr fullCalcOnLoad="1"', 1)
    for etiket in ("</definedNames>", "</sheets>"):
        if etiket in wb_xml:
            return wb_xml.replace(etiket, etiket + '<calcPr fullCalcOnLoad="1"/>', 1)
    return wb_xml


def okul_cizelgesi_yaz(sablon, hedef, siniflar, ozel_hedefler=()):
    """Resmi okul sonuç çizelgesini doldurur.
    siniflar: [(şube adı, [ASP, ...])] (hedef sırasıyla). En fazla şablondaki sınıf sütunu kadar.
    ozel_hedefler: Yönerge sayfasındaki 'OKULUN ÖZEL HEDEFLERİ' tablosuna yazılacak metinler."""
    bilgi = okul_sablonu_incele(sablon)
    if len(siniflar) > len(bilgi["sinif_sutunlari"]):
        raise ValueError("Okul çizelgesinde en fazla %d sınıf için yer var; %d sınıf seçildi."
                         % (len(bilgi["sinif_sutunlari"]), len(siniflar)))
    sonuclar = okul_sonucu_hesapla(siniflar, len(bilgi["satirlar"]))
    degisen = {}
    with zipfile.ZipFile(sablon) as z:
        yol = _sayfa_xml_yolu(z, bilgi["sayfa"])
        xml = z.read(yol).decode("utf-8")
        bas = bilgi["baslik_satiri"]
        for k, (sube, puanlar) in enumerate(siniflar):
            sutun = get_column_letter(bilgi["sinif_sutunlari"][k])
            xml = _hucre_yaz(xml, "%s%d" % (sutun, bas), str(sube))
            for i, (r, _) in enumerate(bilgi["satirlar"]):
                p = puanlar[i] if i < len(puanlar) else None
                xml = _hucre_yaz(xml, "%s%d" % (sutun, r), round(p, 4) if p is not None else None)
        # Ortalama ve sıra formülleri kalır; Excel dışı programlar da doğru görsün diye değerleri de yazılır
        for i, (r, _) in enumerate(bilgi["satirlar"]):
            o, s = sonuclar[i]
            xml = _hucre_yaz(xml, "%s%d" % (get_column_letter(bilgi["ortalama_sutunu"]), r),
                             round(o, 4) if o is not None else None, formul_kalsin=True)
            if bilgi["sira_sutunu"]:
                xml = _hucre_yaz(xml, "%s%d" % (get_column_letter(bilgi["sira_sutunu"]), r), s, formul_kalsin=True)
        degisen[yol] = xml.encode("utf-8")
        # Özel hedefler (Yönerge sayfası)
        ozel = [o.strip() for o in ozel_hedefler if o and o.strip()]
        if ozel and bilgi["ozel_hucreler"]:
            yyol = _sayfa_xml_yolu(z, bilgi["yonerge"])
            yxml = z.read(yyol).decode("utf-8")
            for n, metin in enumerate(ozel[:len(bilgi["ozel_hucreler"])]):
                yxml = _hucre_yaz(yxml, bilgi["ozel_hucreler"][n], "%d. %s" % (n + 1, metin))
            degisen[yyol] = yxml.encode("utf-8")
        degisen["xl/workbook.xml"] = _tam_hesaplama_ac(z.read("xl/workbook.xml").decode("utf-8")).encode("utf-8")
        gecici = hedef + ".yaziliyor"
        with zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as yeni:
            for it in z.infolist():
                if it.filename == "xl/calcChain.xml":
                    continue
                veri = degisen.get(it.filename) or z.read(it.filename)
                if it.filename == "[Content_Types].xml":
                    veri = re.sub(rb'<Override PartName="/xl/calcChain.xml"[^>]*/>', b"", veri)
                if it.filename == "xl/_rels/workbook.xml.rels":
                    veri = re.sub(rb'<Relationship [^>]*calcChain[^>]*/>', b"", veri)
                yeni.writestr(it, veri)
    os.replace(gecici, hedef)
    sirali = sorted([(s, o, bilgi["satirlar"][i][1]) for i, (o, s) in enumerate(sonuclar) if s],
                    key=lambda x: x[0])
    return {"siralama": [(ad, o) for _, o, ad in sirali], "bilgi": bilgi}


# ======================================================================
# Google Forms yanıtlarını okuma ve sınıf çizelgelerini doldurma
# ======================================================================
GRUP_SAYFA = {"Öğrenci": "ogrenci", "Veli": "veli", "Öğretmen": "ogretmen"}


def _tr_buyuk(metin):
    return str(metin or "").replace("i", "İ").replace("ı", "I").upper()


def sube_normalize(deger):
    """Formda yazılan şubeyi tek biçime getirir: '9a', '9 / A', '9.sınıf A şubesi' -> '9-A'."""
    ham = re.sub(r"\s+", " ", str(deger or "")).strip()
    if not ham:
        return ""
    b = _tr_buyuk(ham)
    b = re.sub(r"\.?\s*SINIF(I)?", " ", b)
    b = re.sub(r"ŞUBE(Sİ)?", " ", b)
    m = re.search(r"(?<!\d)(1[0-2]|[1-9])\s*[-/ .]*\s*([A-ZÇĞİÖŞÜ])(?![A-ZÇĞİÖŞÜ])", b)
    if m:
        return "%s-%s" % (m.group(1), m.group(2))
    m = re.search(r"ANA\s*S[Iİ]N[Iİ]F[Iİ]\s*[-/ .]*\s*([A-ZÇĞİÖŞÜ])?(?![A-ZÇĞİÖŞÜ])", b)
    if m:
        return "Anasınıfı-%s" % m.group(1) if m.group(1) else "Anasınıfı"
    return ham


def _secenek_temizle(metin):
    return re.sub(r"^\s*[ABab]\s*[\)\.\-:]\s*", "", str(metin or "")).strip()


def _tablo_oku(yol):
    """CSV ya da Excel yanıt dosyasını satır listesi olarak okur (ilk satır başlık)."""
    if yol.lower().endswith((".xlsx", ".xlsm")):
        wb = openpyxl.load_workbook(yol, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        satirlar = [["" if v is None else v for v in r] for r in ws.iter_rows(values_only=True)]
        wb.close()
        return satirlar
    import csv
    ham = open(yol, "rb").read()
    for kod in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            metin = ham.decode(kod)
            break
        except UnicodeDecodeError:
            continue
    try:
        lehce = csv.Sniffer().sniff(metin[:4000], delimiters=",;\t")
    except csv.Error:
        lehce = csv.excel
    import io
    return [r for r in csv.reader(io.StringIO(metin), lehce)]


def _madde_dizini():
    from oft_riba_maddeler import RIBA_MADDELER
    dizin = {}
    for anahtar, f in RIBA_MADDELER.items():
        for i, (a, b) in enumerate(f["maddeler"]):
            dizin.setdefault(_katla(a), []).append((anahtar, i, "A"))
            dizin.setdefault(_katla(b), []).append((anahtar, i, "B"))
    return dizin


def google_yanitlari_oku(yol):
    """Google Forms'tan indirilen yanıt dosyasını (CSV ya da Excel) okur.
    Hangi kademe ve grubun formu olduğunu seçenek metinlerinden kendisi bulur.
    Dönüş: {'anahtar': 'Lise|Öğrenci', 'kademe', 'grup', 'madde_sayisi',
            'yanitlar': [{'sube', 'ham_sube', 'secim': {madde_no: 'A'/'B'}, 'eksik': [..], 'satir'}],
            'uyarilar': [..]}"""
    from oft_riba_maddeler import RIBA_MADDELER
    satirlar = [r for r in _tablo_oku(yol) if any(str(v).strip() for v in r)]
    if len(satirlar) < 2:
        raise ValueError("Dosyada yanıt yok.")
    baslik = [str(v).strip() for v in satirlar[0]]
    veri = satirlar[1:]
    dizin = _madde_dizini()
    # Hangi form? Her sütundaki yanıtları madde metinleriyle eşleştir
    oy = {}
    sutun_eslesme = {}
    for k in range(len(baslik)):
        bulunan = {}
        for r in veri[:200]:
            if k >= len(r):
                continue
            for e in dizin.get(_katla(_secenek_temizle(r[k])), []):
                bulunan[e] = bulunan.get(e, 0) + 1
        if bulunan:
            sutun_eslesme[k] = bulunan
            for (anahtar, i, _), n in bulunan.items():
                oy[anahtar] = oy.get(anahtar, 0) + n
    if not oy:
        raise ValueError("Bu dosyadaki yanıtlar resmi RİBA maddeleriyle eşleşmedi. RİBA Google Form şablonundan "
                         "oluşturulmuş bir formun yanıt dosyası olduğundan emin olun.")
    anahtar = max(oy, key=oy.get)
    kademe, grup = anahtar.split("|")
    maddeler = RIBA_MADDELER[anahtar]["maddeler"]
    # Sütun -> madde no
    madde_sutunu = {}
    for k, bulunan in sutun_eslesme.items():
        adaylar = {}
        for (a, i, _), n in bulunan.items():
            if a == anahtar:
                adaylar[i] = adaylar.get(i, 0) + n
        if adaylar:
            i = max(adaylar, key=adaylar.get)
            if i not in madde_sutunu.values():
                madde_sutunu[k] = i
    uyarilar = []
    eksik_madde = [i + 1 for i in range(len(maddeler)) if i not in madde_sutunu.values()]
    if eksik_madde:
        uyarilar.append("Formda bulunamayan maddeler: %s. Bu maddeler boş kalacak." % ", ".join(map(str, eksik_madde)))
    # Şube sütunu
    sube_k = None
    for k, b in enumerate(baslik):
        a = _katla(b)
        if k not in madde_sutunu and ("sube" in a or "sinif" in a):
            sube_k = k
            break
    if sube_k is None:
        uyarilar.append("Formda sınıf/şube sorusu bulunamadı; bütün yanıtlar tek sınıf sayılacak.")
    zaman_k = 0 if baslik and ("zaman" in _katla(baslik[0]) or "timestamp" in _katla(baslik[0])) else None
    yanitlar, gorulen = [], {}
    for n, r in enumerate(veri, start=2):
        secim, eksik = {}, []
        for k, i in madde_sutunu.items():
            v = r[k] if k < len(r) else ""
            metin = _katla(_secenek_temizle(v))
            if metin == _katla(maddeler[i][0]):
                secim[i + 1] = "A"
            elif metin == _katla(maddeler[i][1]):
                secim[i + 1] = "B"
            else:
                ham = str(v).strip()[:1].upper()
                if ham in ("A", "B") and re.match(r"^\s*[ABab]\s*[\)\.\-:]", str(v)):
                    secim[i + 1] = ham
                else:
                    eksik.append(i + 1)
        ham_sube = str(r[sube_k]).strip() if sube_k is not None and sube_k < len(r) else ""
        y = {"sube": sube_normalize(ham_sube) if sube_k is not None else "Sınıf", "ham_sube": ham_sube,
             "secim": secim, "eksik": eksik, "satir": n}
        # Aynı şubeden, aynı yanıtlarla, 2 dakika içinde gelen ikinci gönderim büyük olasılıkla çift tıklamadır
        imza = (y["sube"], tuple(sorted(secim.items())))
        zaman = str(r[zaman_k]) if zaman_k is not None and zaman_k < len(r) else ""
        if imza in gorulen and _zaman_yakin(gorulen[imza], zaman):
            uyarilar.append("%d. satır, %d. satırın aynısı ve hemen ardından gönderilmiş; çift gönderim sayılıp alınmadı."
                            % (n, gorulen[imza][1]))
            continue
        gorulen[imza] = (zaman, n)
        if not secim:
            uyarilar.append("%d. satırda hiç seçim yok; alınmadı." % n)
            continue
        yanitlar.append(y)
    return {"anahtar": anahtar, "kademe": kademe, "grup": grup, "madde_sayisi": len(maddeler),
            "yanitlar": yanitlar, "uyarilar": uyarilar, "yol": yol}


def _zaman_yakin(onceki, zaman):
    from datetime import datetime
    a, b = onceki[0], zaman
    if not a or not b:
        return False
    for bicim in ("%d.%m.%Y %H:%M:%S", "%Y/%m/%d %I:%M:%S %p", "%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S",
                  "%d/%m/%Y %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            ta, tb = datetime.strptime(a.split(" GMT")[0].strip(), bicim), datetime.strptime(b.split(" GMT")[0].strip(), bicim)
            return abs((tb - ta).total_seconds()) <= 120
        except ValueError:
            continue
    return False


def sinif_cizelgesi_doldur(sablon, hedef, gruplar, etiket="Form yanıtı"):
    """Resmi boş RİBA sınıf sonuç çizelgesini doldurur.
    gruplar: {'Öğrenci'|'Veli'|'Öğretmen': [ {madde_no: 'A'/'B'}, ... ]}
    Her yanıt bir satıra; seçilen seçeneğe 1, diğerine 0 yazılır (yanıtsız madde boş kalır).
    Dönüş: {grup: yazılan satır sayısı} ve sığmayanlar için 'tasan'."""
    wb = openpyxl.load_workbook(sablon)
    bilgi = {}
    for grup, liste in gruplar.items():
        ws = _sayfa_bul(wb, GRUP_SAYFA[grup])
        if ws is None:
            raise ValueError("Bu çizelgede %s sayfası yok." % grup.lower())
        sutunlar = [c.column for c in ws[2] if isinstance(c.value, str) and c.value.strip().upper() in ("A", "B")]
        bilgi[grup] = (ws.title, sutunlar)
    yazilan, tasan = {}, {}
    with zipfile.ZipFile(sablon) as z:
        degisen = {}
        for grup, liste in gruplar.items():
            sayfa, sutunlar = bilgi[grup]
            yol = _sayfa_xml_yolu(z, sayfa)
            xml = (degisen[yol] if yol in degisen else z.read(yol)).decode("utf-8")
            sigan = liste[:69]
            for n, secim in enumerate(sigan):
                r = 3 + n
                xml = _hucre_yaz(xml, "B%d" % r, "%s %d" % (etiket, n + 1))
                for m in range(len(sutunlar) // 2):
                    s = secim.get(m + 1)
                    a, b = get_column_letter(sutunlar[2 * m]), get_column_letter(sutunlar[2 * m + 1])
                    xml = _hucre_yaz(xml, "%s%d" % (a, r), None if s is None else (1 if s == "A" else 0))
                    xml = _hucre_yaz(xml, "%s%d" % (b, r), None if s is None else (1 if s == "B" else 0))
            degisen[yol] = xml.encode("utf-8")
            yazilan[grup] = len(sigan)
            if len(liste) > 69:
                tasan[grup] = len(liste) - 69
        degisen["xl/workbook.xml"] = _tam_hesaplama_ac(z.read("xl/workbook.xml").decode("utf-8")).encode("utf-8")
        gecici = hedef + ".yaziliyor"
        with zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as yeni:
            for it in z.infolist():
                if it.filename == "xl/calcChain.xml":
                    continue
                v = degisen.get(it.filename) or z.read(it.filename)
                if it.filename == "[Content_Types].xml":
                    v = re.sub(rb'<Override PartName="/xl/calcChain.xml"[^>]*/>', b"", v)
                if it.filename == "xl/_rels/workbook.xml.rels":
                    v = re.sub(rb'<Relationship [^>]*calcChain[^>]*/>', b"", v)
                yeni.writestr(it, v)
    os.replace(gecici, hedef)
    return {"yazilan": yazilan, "tasan": tasan}
