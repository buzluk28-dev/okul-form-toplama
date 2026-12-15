# -*- coding: utf-8 -*-
"""
Rehberlik İş Takip (1.4.0 öncesi adı: Okul Form Toplama)
Okul rehber öğretmenlerinin sınıf öğretmenlerinden form, plan ve rapor toplamasını, etkinlik uygulamalarını
izlemesini ve yıl içindeki işleri takvimle takip etmesini kolaylaştırır: form kütüphanesi (ÖRGM form haritası),
teslim takibi, WhatsApp hatırlatması, risk haritası veri girişi, gönderim raporu ve otomatik yedekleme.
Geliştiren: Mustafa Buzluk (kişisel olarak geliştirilmektedir)
"""
import os
import sys
import threading
import datetime
import traceback
import re
import shutil

import wx
import wx.adv

import oft_cekirdek as C
import oft_plan as PL
import oft_plan_denetim as PD
import oft_hatirlatma as H
import oft_ozel as OZ
import oft_toplanti as TP
import oft_randevu as RD
import oft_ziyaret as ZY
import oft_riba as R
import oft_guncelle as GN
import oft_yayimla as YA
from oft_kilavuz import KILAVUZ

RENK_TESLIM = wx.Colour(226, 239, 218)
RENK_BEKLIYOR = wx.Colour(255, 242, 204)
RENK_GECIKTI = wx.Colour(248, 203, 173)


# ================================================================
# YARDIMCILAR
# ================================================================
def mesaj(parent, metin, baslik="Bilgi", stil=wx.OK | wx.ICON_INFORMATION):
    return wx.MessageBox(metin, baslik, stil, parent)


def hata(parent, metin):
    return wx.MessageBox(metin, "Uyarı", wx.OK | wx.ICON_WARNING, parent)


def evet_mi(parent, metin, baslik="Onay"):
    return wx.MessageBox(metin, baslik, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent) == wx.YES


def etiketli(parent, sizer, etiket, kontrol_fonk, oran=1, genislik=-1):
    """Etiket kontrolden önce oluşturulur; ekran okuyucu alanı doğru adıyla okur."""
    satir = wx.BoxSizer(wx.HORIZONTAL)
    st = wx.StaticText(parent, label=etiket)
    satir.Add(st, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
    k = kontrol_fonk()
    if genislik > 0:
        k.SetMinSize((genislik, -1))
    satir.Add(k, oran, wx.EXPAND)
    sizer.Add(satir, 0, wx.EXPAND | wx.ALL, 4)
    return k


def liste_olustur(parent, sutunlar, tekli=False):
    stil = wx.LC_REPORT | wx.BORDER_SUNKEN | (wx.LC_SINGLE_SEL if tekli else 0)
    lc = wx.ListCtrl(parent, style=stil)
    for i, (ad, gen) in enumerate(sutunlar):
        lc.InsertColumn(i, ad, width=gen)
    return lc


def secili_indeksler(lc):
    sonuc, i = [], lc.GetFirstSelected()
    while i != -1:
        sonuc.append(i)
        i = lc.GetNextSelected(i)
    return sonuc


def dugme(parent, sizer, etiket, olay, ipucu=""):
    b = wx.Button(parent, label=etiket)
    b.Bind(wx.EVT_BUTTON, olay)
    if ipucu:
        b.SetToolTip(ipucu)
    sizer.Add(b, 0, wx.ALL, 3)
    return b


def modal(d):
    """Pencereyi gösterir ve kapanınca yok eder."""
    try:
        return d.ShowModal()
    finally:
        d.Destroy()


def satir_doldur(lc, satirlar):
    lc.DeleteAllItems()
    for i, s in enumerate(satirlar):
        lc.InsertItem(i, str(s[0]))
        for j, v in enumerate(s[1:], 1):
            lc.SetItem(i, j, "" if v is None else str(v))


class MetinDialog(wx.Dialog):
    """Satır satır okunabilen salt okunur metin penceresi."""

    def __init__(self, parent, baslik, metin, ek_dugmeler=()):
        super().__init__(parent, title=baslik, size=(720, 520), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        self.metin = wx.TextCtrl(self, value=metin, style=wx.TE_MULTILINE | wx.TE_READONLY)
        s.Add(self.metin, 1, wx.EXPAND | wx.ALL, 8)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        for etiket, olay in ek_dugmeler:
            dugme(self, alt, etiket, olay)
        kapat = wx.Button(self, wx.ID_CANCEL, "Kapat")
        alt.Add(kapat, 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizer(s)
        self.metin.SetFocus()
        self.metin.SetInsertionPoint(0)


class ArkaPlanIsi:
    """Uzun işleri (indirme vb.) donmadan yapar, ilerleme penceresi gösterir."""

    def __init__(self, parent, baslik, ogeler, isle, ad_fonk, bitince):
        self.iptal = False
        self.sonuclar = []
        # Windows'un yerel ilerleme penceresi yerine wx'in kendi penceresi (kapanma sorunlarını önler)
        self.pd = wx.GenericProgressDialog(baslik, "Hazırlanıyor...", maximum=max(1, len(ogeler)), parent=parent,
                                           style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT | wx.PD_ELAPSED_TIME)
        self.bitince = bitince

        def calis():
            for i, o in enumerate(ogeler):
                if self.iptal:
                    break
                wx.CallAfter(self._guncelle, i, "%d / %d: %s" % (i + 1, len(ogeler), ad_fonk(o)))
                try:
                    self.sonuclar.append((o, isle(o), None))
                except Exception as e:
                    C.log_yaz("Arka plan işi hatası: %s" % e, "HATA")
                    self.sonuclar.append((o, None, e))
            wx.CallAfter(self._bitir)
        threading.Thread(target=calis, daemon=True).start()

    def _guncelle(self, i, metin):
        try:
            devam, _ = self.pd.Update(i, metin)
            if not devam:
                self.iptal = True
        except Exception:
            pass

    def _bitir(self):
        try:
            self.pd.Destroy()
        except Exception:
            pass
        self.bitince(self.sonuclar, self.iptal)


# ================================================================
# OKUL BİLGİLERİ SAYFASI
# ================================================================
class OgretmenDialog(wx.Dialog):
    def __init__(self, parent, kayit=None):
        super().__init__(parent, title="Öğretmen" + (" düzenle" if kayit else " ekle"))
        s = wx.BoxSizer(wx.VERTICAL)
        self.ad = etiketli(self, s, "Ad soyad:", lambda: wx.TextCtrl(self), genislik=260)
        self.tel = etiketli(self, s, "Cep telefonu:", lambda: wx.TextCtrl(self), genislik=260)
        self.gorev = etiketli(self, s, "Branş / görev (isteğe bağlı):", lambda: wx.TextCtrl(self), genislik=260)
        if kayit:
            self.ad.SetValue(kayit["ad_soyad"])
            self.tel.SetValue(C.numara_goster(kayit["telefon"]) if kayit["telefon"] else "")
            self.gorev.SetValue(kayit.get("gorev") or "")
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.ad.SetFocus()

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            hata(self, "Ad soyad yazılmalıdır.")
            self.ad.SetFocus()
            return
        t = self.tel.GetValue().strip()
        if t and not C.numara_temizle(t):
            hata(self, "Telefon numarası hatalı görünüyor (%s). Örnek: 0505 123 45 67" % t)
            self.tel.SetFocus()
            return
        e.Skip()

    def degerler(self):
        t = self.tel.GetValue().strip()
        return self.ad.GetValue().strip(), (C.numara_temizle(t) or ""), self.gorev.GetValue().strip()


class SubeDialog(wx.Dialog):
    def __init__(self, parent, ogretmenler, kayit=None):
        super().__init__(parent, title="Şube" + (" düzenle" if kayit else " ekle"))
        self.ogretmenler = ogretmenler
        s = wx.BoxSizer(wx.VERTICAL)
        self.ad = etiketli(self, s, "Şube adı (ör. 5/A):", lambda: wx.TextCtrl(self), genislik=200)
        self.mevcut = etiketli(self, s, "Mevcut (öğrenci sayısı):", lambda: wx.SpinCtrl(self, min=0, max=200))
        self.ogr = etiketli(self, s, "Sınıf öğretmeni:",
                            lambda: wx.Choice(self, choices=["(Seçilmedi)"] + [o["ad_soyad"] for o in ogretmenler]))
        self.ogr.SetSelection(0)
        if kayit:
            self.ad.SetValue(kayit["ad"])
            self.mevcut.SetValue(kayit["mevcut"] or 0)
            for i, o in enumerate(ogretmenler, 1):
                if o["id"] == kayit.get("ogretmen_id"):
                    self.ogr.SetSelection(i)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.ad.SetFocus()

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            hata(self, "Şube adı yazılmalıdır.")
            return
        e.Skip()

    def degerler(self):
        i = self.ogr.GetSelection()
        oid = self.ogretmenler[i - 1]["id"] if i > 0 else None
        return self.ad.GetValue().strip(), (self.mevcut.GetValue() or None), oid


class OkulSayfasi(wx.Panel):
    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        ana_s = wx.BoxSizer(wx.VERTICAL)

        kutu = wx.StaticBoxSizer(wx.VERTICAL, self, "Okul bilgileri")
        k = self  # kontroller panelin çocuğu (grup kutusunun değil): ekran okuyucu fazladan öğe okumasın
        ust = wx.FlexGridSizer(cols=4, hgap=8, vgap=4)
        self.alanlar = {}
        for anahtar, etiket, gen in (("okul_adi", "Okulun adı:", 320), ("ilce", "İlçe:", 140),
                                     ("rehber_adi", "Rehber öğretmenin adı soyadı:", 220),
                                     ("toplam_ogrenci", "Toplam öğrenci:", 80),
                                     ("toplam_ogretmen", "Toplam öğretmen:", 80),
                                     ("ram_eposta", "RAM'in e-posta adresi (hazır gelir):", 260)):
            ust.Add(wx.StaticText(k, label=etiket), 0, wx.ALIGN_CENTER_VERTICAL)
            t = wx.TextCtrl(k, size=(gen, -1))
            ust.Add(t, 0)
            self.alanlar[anahtar] = t
        kutu.Add(ust, 0, wx.ALL, 4)
        dugme(k, kutu, "Okul bilgilerini kaydet", self.okul_kaydet)
        dugme(k, kutu, "RAM okul ziyaret formu", lambda e: ziyaret_formu_ac(self, self.ana),
              "RAM'ın rehberlik servisi ziyaretinde kullanılan form (S.İ.6.b); program doldurmanıza yardım eder")
        ana_s.Add(kutu, 0, wx.EXPAND | wx.ALL, 6)

        alt = wx.BoxSizer(wx.HORIZONTAL)
        # Öğretmenler
        ok = wx.StaticBoxSizer(wx.VERTICAL, self, "Öğretmenler (WhatsApp için ad soyad ve telefon)")
        okb = self
        self.ogr_liste = liste_olustur(okb, [("Ad soyad", 180), ("Telefon", 120), ("Görev", 110), ("Şubesi", 90)])
        self.ogr_liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.ogr_duzenle)
        ok.Add(self.ogr_liste, 1, wx.EXPAND | wx.ALL, 4)
        d = wx.WrapSizer()
        dugme(okb, d, "Ekle", self.ogr_ekle)
        dugme(okb, d, "Düzenle", self.ogr_duzenle)
        dugme(okb, d, "Sil", self.ogr_sil)
        dugme(okb, d, "Excel'den al", self.ogr_excel, "İlk satırda 'Ad Soyad' ve 'Telefon' başlıkları olmalı")
        dugme(okb, d, "Örnek Excel", lambda e: self.ornek("ogretmen"))
        ok.Add(d, 0)
        alt.Add(ok, 1, wx.EXPAND | wx.ALL, 6)
        # Şubeler
        sk = wx.StaticBoxSizer(wx.VERTICAL, self, "Şubeler")
        skb = self
        self.sube_liste = liste_olustur(skb, [("Şube", 80), ("Mevcut", 70), ("Sınıf öğretmeni", 200)])
        self.sube_liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.sube_duzenle)
        sk.Add(self.sube_liste, 1, wx.EXPAND | wx.ALL, 4)
        d2 = wx.WrapSizer()
        dugme(skb, d2, "Ekle", self.sube_ekle)
        dugme(skb, d2, "Düzenle", self.sube_duzenle)
        dugme(skb, d2, "Sil", self.sube_sil)
        dugme(skb, d2, "Excel'den al", self.sube_excel, "İlk satırda 'Şube', 'Mevcut', 'Sınıf Öğretmeni' başlıkları olmalı")
        dugme(skb, d2, "Örnek Excel", lambda e: self.ornek("sube"))
        sk.Add(d2, 0)
        alt.Add(sk, 1, wx.EXPAND | wx.ALL, 6)
        ana_s.Add(alt, 1, wx.EXPAND)
        self.SetSizer(ana_s)
        self.yenile()

    def yenile(self):
        for a, t in self.alanlar.items():
            t.SetValue(C.ram_eposta(self.veri) if a == "ram_eposta" else self.veri.ayar(a))
        self.ogretmenler = self.veri.ogretmenler()
        subeleri = {}
        for s in self.veri.subeler():
            if s["ogretmen_id"]:
                subeleri.setdefault(s["ogretmen_id"], []).append(s["ad"])
        satir_doldur(self.ogr_liste, [(o["ad_soyad"], C.numara_goster(o["telefon"]) if o["telefon"] else "(telefon yok)",
                                       o["gorev"], ", ".join(subeleri.get(o["id"], []))) for o in self.ogretmenler])
        self.subeler = self.veri.subeler_sirali()
        satir_doldur(self.sube_liste, [(s["ad"], s["mevcut"] or "", s["ogretmen"] or "(seçilmedi)")
                                       for s in self.subeler])

    def okul_kaydet(self, e):
        ep = self.alanlar["ram_eposta"].GetValue().strip()
        if ep and not C.eposta_gecerli_mi(ep):
            hata(self, "RAM'in e-posta adresi hatalı görünüyor: %s" % ep)
            self.alanlar["ram_eposta"].SetFocus()
            return
        for a, t in self.alanlar.items():
            deger = t.GetValue().strip()
            if a == "ram_eposta" and deger.lower() == C.RAM_EPOSTA.lower():
                deger = ""  # gömülü adres: ileride güncellenirse kendiliğinden yenisi kullanılır
            self.veri.ayar_yaz(a, deger)
        self.ana.baslik_guncelle()
        self.ana.durum("Okul bilgileri kaydedildi.")

    def ornek(self, tur):
        ad = "Örnek Öğretmen Listesi.xlsx" if tur == "ogretmen" else "Örnek Şube Listesi.xlsx"
        with wx.FileDialog(self, "Örnek Excel'i kaydet", defaultFile=ad, wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            C.ornek_liste_excel(fd.GetPath(), tur)
            C.dosyayi_ac(fd.GetPath())

    # --- öğretmen
    def _secili_ogr(self):
        i = self.ogr_liste.GetFirstSelected()
        return self.ogretmenler[i] if i >= 0 else None

    def ogr_ekle(self, e):
        with OgretmenDialog(self) as d:
            if d.ShowModal() == wx.ID_OK:
                self.veri.ogretmen_kaydet(*d.degerler())
                self.yenile()

    def ogr_duzenle(self, e):
        o = self._secili_ogr()
        if not o:
            return hata(self, "Önce listeden bir öğretmen seçin.")
        with OgretmenDialog(self, o) as d:
            if d.ShowModal() == wx.ID_OK:
                self.veri.ogretmen_kaydet(*d.degerler(), oid=o["id"])
                self.yenile()

    def ogr_sil(self, e):
        secili = [self.ogretmenler[i] for i in secili_indeksler(self.ogr_liste)]
        if not secili:
            return hata(self, "Önce listeden öğretmen seçin.")
        if evet_mi(self, "%d öğretmen silinsin mi?\n%s" % (len(secili), ", ".join(o["ad_soyad"] for o in secili))):
            for o in secili:
                self.veri.ogretmen_sil(o["id"])
            self.yenile()

    def ogr_excel(self, e):
        with wx.FileDialog(self, "Öğretmen listesi Excel dosyası", wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            try:
                liste = C.ogretmen_listesi_oku(fd.GetPath())
            except Exception as ex:
                return hata(self, str(ex))
        var = {C.katla(o["ad_soyad"]): o for o in self.veri.ogretmenler()}
        subeler = {C.katla(s["ad"]): s for s in self.veri.subeler()}
        eklenen = guncellenen = hatali_tel = 0
        for k in liste:
            tel = C.numara_temizle(k["telefon"]) or ""
            if k["telefon"] and not tel:
                hatali_tel += 1
            eski = var.get(C.katla(k["ad"]))
            if eski:
                oid = self.veri.ogretmen_kaydet(k["ad"], tel or eski["telefon"], k["gorev"] or eski["gorev"], eski["id"])
                guncellenen += 1
            else:
                oid = self.veri.ogretmen_kaydet(k["ad"], tel, k["gorev"])
                eklenen += 1
            for parca in [p.strip() for p in k["sube"].replace(";", ",").split(",") if p.strip()]:
                s = subeler.get(C.katla(parca))
                if s:
                    self.veri.sube_kaydet(s["ad"], s["mevcut"], oid, s["id"])
        self.yenile()
        m = "%d öğretmen eklendi, %d öğretmen güncellendi." % (eklenen, guncellenen)
        if hatali_tel:
            m += "\n%d öğretmenin telefon numarası hatalı olduğu için boş bırakıldı; listede '(telefon yok)' yazar." % hatali_tel
        mesaj(self, m)

    # --- şube
    def _secili_sube(self):
        i = self.sube_liste.GetFirstSelected()
        return self.subeler[i] if i >= 0 else None

    def sube_ekle(self, e):
        with SubeDialog(self, self.veri.ogretmenler()) as d:
            if d.ShowModal() == wx.ID_OK:
                self.veri.sube_kaydet(*d.degerler())
                self.yenile()

    def sube_duzenle(self, e):
        s = self._secili_sube()
        if not s:
            return hata(self, "Önce listeden bir şube seçin.")
        with SubeDialog(self, self.veri.ogretmenler(), s) as d:
            if d.ShowModal() == wx.ID_OK:
                self.veri.sube_kaydet(*d.degerler(), sid=s["id"])
                self.yenile()

    def sube_sil(self, e):
        secili = [self.subeler[i] for i in secili_indeksler(self.sube_liste)]
        if not secili:
            return hata(self, "Önce listeden şube seçin.")
        if evet_mi(self, "%d şube silinsin mi? Bu şubelerin teslim kayıtları ve risk verileri de silinir.\n%s"
                   % (len(secili), ", ".join(s["ad"] for s in secili))):
            for s in secili:
                self.veri.sube_sil(s["id"])
            self.yenile()

    def sube_excel(self, e):
        with wx.FileDialog(self, "Şube listesi Excel dosyası", wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            try:
                liste = C.sube_listesi_oku(fd.GetPath())
            except Exception as ex:
                return hata(self, str(ex))
        ogr = {C.katla(o["ad_soyad"]): o for o in self.veri.ogretmenler()}
        var = {C.katla(s["ad"]): s for s in self.veri.subeler()}
        eklenen = guncellenen = 0
        bulunamayan = []
        for k in liste:
            oid = None
            if k["ogretmen"]:
                o = ogr.get(C.katla(k["ogretmen"]))
                if o:
                    oid = o["id"]
                else:
                    oid = self.veri.ogretmen_kaydet(k["ogretmen"], "")
                    ogr[C.katla(k["ogretmen"])] = {"id": oid}
                    bulunamayan.append(k["ogretmen"])
            eski = var.get(C.katla(k["ad"]))
            if eski:
                self.veri.sube_kaydet(k["ad"], k["mevcut"] or eski["mevcut"], oid or eski["ogretmen_id"], eski["id"])
                guncellenen += 1
            else:
                self.veri.sube_kaydet(k["ad"], k["mevcut"], oid)
                eklenen += 1
        self.yenile()
        m = "%d şube eklendi, %d şube güncellendi." % (eklenen, guncellenen)
        if bulunamayan:
            m += ("\n\nŞu sınıf öğretmenleri öğretmen listesinde yoktu; telefonsuz olarak eklendiler. "
                  "WhatsApp için telefonlarını girin:\n" + "\n".join(bulunamayan))
        mesaj(self, m)


# ================================================================
# FORM KÜTÜPHANESİ SAYFASI
# ================================================================
class KatalogDialog(wx.Dialog):
    """Form haritasındaki formlardan indirilecekleri seçtirir."""

    def __init__(self, parent, farklar):
        super().__init__(parent, title="ÖRGM formları", size=(760, 560),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.farklar = farklar
        s = wx.BoxSizer(wx.VERTICAL)
        yeni = sum(1 for f in farklar if f["durum"] == "yeni")
        deg = sum(1 for f in farklar if f["durum"] == "degismis")
        s.Add(wx.StaticText(self, label="Form haritasında %d okul formu var: %d tanesi kütüphanede yok, "
                                        "%d tanesi değişmiş. İndirilecekleri işaretleyin (internet gerekir)."
                                        % (len(farklar), yeni, deg)), 0, wx.ALL, 8)
        durum_adi = {"yeni": "kütüphanede yok", "degismis": "değişmiş", "ayni": "güncel"}
        self.liste = wx.CheckListBox(self, choices=["%s %s (%s, %s)" % (f["kod"], f["ad"], f["tur"].upper(),
                                                                         durum_adi[f["durum"]]) for f in farklar])
        for i, f in enumerate(farklar):
            if f["durum"] != "ayni":
                self.liste.Check(i)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        dugme(self, d, "Tümünü işaretle", lambda e: [self.liste.Check(i, True) for i in range(len(farklar))])
        dugme(self, d, "Hiçbirini işaretleme", lambda e: [self.liste.Check(i, False) for i in range(len(farklar))])
        d.AddStretchSpacer()
        b = wx.Button(self, wx.ID_OK, "İndir")
        d.Add(b, 0, wx.ALL, 3)
        d.Add(wx.Button(self, wx.ID_CANCEL, "Vazgeç"), 0, wx.ALL, 3)
        s.Add(d, 0, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(s)
        self.liste.SetFocus()

    def secilenler(self):
        return [self.farklar[i] for i in self.liste.GetCheckedItems()]


class YazdirDialog(wx.Dialog):
    def __init__(self, parent, form_adi, pdf_mi, subeler, varsayilan_subeli=False):
        super().__init__(parent, title="Yazdır: %s" % form_adi, size=(520, 520),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.subeler = subeler
        s = wx.BoxSizer(wx.VERTICAL)
        self.kopya = etiketli(self, s, "Kopya sayısı:", lambda: wx.SpinCtrl(self, min=1, max=200, initial=1))
        self.subeli = wx.CheckBox(self, label="Her şube için ayrı çıktı al (sağ üste şube ve sınıf öğretmeni yazılır)")
        s.Add(self.subeli, 0, wx.ALL, 6)
        if subeler:
            s.Add(wx.StaticText(self, label="Şubeler:"), 0, wx.LEFT, 8)
            self.liste = wx.CheckListBox(self, choices=["%s - %s" % (x["ad"], x.get("ogretmen") or "öğretmen seçilmedi")
                                                        for x in subeler])
            for i in range(len(subeler)):
                self.liste.Check(i)
            s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        else:
            self.liste = None
            s.Add(wx.StaticText(self, label="Şube eklenmediği için şubeye göre çıktı alınamaz. Şubeleri Okul "
                                            "Bilgileri sayfasından ekleyebilirsiniz."), 0, wx.ALL, 8)
        if not pdf_mi:
            s.Add(wx.StaticText(self, label="Not: Şube adı yalnızca PDF formlara basılabilir. Bu formda her şube "
                                            "için bir kopya çıkar."), 0, wx.ALL, 8)
        self.subeli.SetValue(varsayilan_subeli and bool(subeler))
        self.subeli.Enable(bool(subeler))
        if self.liste:
            self.subeli.Bind(wx.EVT_CHECKBOX, lambda e: self.liste.Enable(self.subeli.GetValue()))
            self.liste.Enable(self.subeli.GetValue())
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        wx.Window.FindWindowById(wx.ID_OK, self).SetLabel("Yazdır")
        self.SetSizer(s)

    def secim(self):
        subeler = ([self.subeler[i] for i in self.liste.GetCheckedItems()]
                   if self.liste and self.subeli.GetValue() else [])
        return self.kopya.GetValue(), subeler


class FormSayfasi(wx.Panel):
    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        s = wx.BoxSizer(wx.VERTICAL)
        ust = wx.BoxSizer(wx.HORIZONTAL)
        ust.Add(wx.StaticText(self, label="Ara:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.ara = wx.TextCtrl(self, size=(260, -1))
        self.ara.Bind(wx.EVT_TEXT, lambda e: self.yenile())
        ust.Add(self.ara, 0, wx.ALL, 4)
        ust.Add(wx.StaticText(self, label="Göster:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 16)
        self.goster = wx.Choice(self, choices=["Kütüphanedeki formlar", "Silinen formlar"])
        self.goster.SetSelection(0)
        self.goster.Bind(wx.EVT_CHOICE, lambda e: self.yenile())
        ust.Add(self.goster, 0, wx.ALL, 4)
        s.Add(ust, 0, wx.EXPAND | wx.ALL, 4)
        self.liste = liste_olustur(self, [("Kod", 90), ("Form adı", 380), ("Tür", 55), ("Kaynak", 80),
                                          ("Eklenme / güncellenme", 200)])
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.ac)
        self.liste.Bind(wx.EVT_KEY_DOWN, self.tus)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        self.dugmeler = wx.WrapSizer()
        self.normal_dugmeler = [
            dugme(self, self.dugmeler, "Aç / Düzenle", self.ac),
            dugme(self, self.dugmeler, "Yazdır", self.yazdir),
            dugme(self, self.dugmeler, "WhatsApp'tan gönder", self.gonder),
            dugme(self, self.dugmeler, "E-postayla gönder", self.eposta,
                  "Formu bir kişiye ya da kuruma (RAM, İlçe MEM, başka okul...) dosya ekli e-postayla gönderir"),
            dugme(self, self.dugmeler, "Dosyasını değiştir", self.degistir,
                  "Formun yeni sürümünü yükler; eski dosya Silinen Formlar'da saklanır"),
            dugme(self, self.dugmeler, "Sil", self.sil),
            dugme(self, self.dugmeler, "Yeni form yükle", self.yukle),
            dugme(self, self.dugmeler, "ÖRGM formlarını indir", self.orgm_indir),
            dugme(self, self.dugmeler, "Formlar güncel mi?", lambda e: self.ana.form_denetle(sessiz=False),
                  "ÖRGM'de değişen ya da yeni eklenen form var mı denetler"),
            dugme(self, self.dugmeler, "Form haritasından güncelle", self.harita_guncelle,
                  "ÖRGM'nin yeni form haritası PDF'ini seçin"),
        ]
        self.silinen_dugmeler = [
            dugme(self, self.dugmeler, "Geri al", self.geri_al),
            dugme(self, self.dugmeler, "Kalıcı olarak sil", self.kalici_sil),
        ]
        s.Add(self.dugmeler, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.yenile()

    def silinenler_mi(self):
        return self.goster.GetSelection() == 1

    def yenile(self):
        sil = self.silinenler_mi()
        for b in self.normal_dugmeler:
            b.Show(not sil)
        for b in self.silinen_dugmeler:
            b.Show(sil)
        self.Layout()
        aranan = C.katla(self.ara.GetValue())
        self.formlar = [f for f in self.veri.formlar(silinmis=sil)
                        if f["veri_turu"] != "risk_program" and (not aranan or aranan in C.katla(f["ad"] + f["kod"]))]
        satir_doldur(self.liste, [(f["kod"] or "-", f["ad"], (f["tur"] or "").upper(), f["kaynak"],
                                   C.okunur_tarih(f["silinme"] if sil else (f["guncellenme"] or f["eklenme"]) or "")
                                   ) for f in self.formlar])

    def tus(self, e):
        if e.GetKeyCode() == wx.WXK_DELETE:
            self.kalici_sil(None) if self.silinenler_mi() else self.sil(None)
        else:
            e.Skip()

    def _secili(self, coklu=False):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden bir form seçin.")
            return [] if coklu else None
        return [self.formlar[i] for i in idx] if coklu else self.formlar[idx[0]]

    def _yol(self, f):
        yol = self.veri.form_dosya_yolu(f)
        if not yol or not os.path.exists(yol):
            hata(self, "Bu formun dosyası bulunamadı. 'ÖRGM formlarını indir' ya da 'Dosyasını değiştir' ile "
                       "dosyayı yeniden ekleyin.")
            return None
        return yol

    def ac(self, e):
        f = self._secili()
        yol = f and self._yol(f)
        if yol:
            try:
                C.dosyayi_ac(yol)
                if f["tur"] == "pdf":
                    self.ana.durum("PDF formlar düzenlenemez; değiştirmek için Word sürümünü 'Dosyasını değiştir' ile yükleyin.")
            except Exception as ex:
                hata(self, "Dosya açılamadı: %s" % ex)

    def yazdir(self, e):
        f = self._secili()
        yol = f and self._yol(f)
        if not yol:
            return
        subeler = self.veri.subeler_sirali()
        with YazdirDialog(self, f["ad"], yol.lower().endswith(".pdf"), subeler) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            kopya, secilen = d.secim()
        self.ana.yazdir(yol, kopya, secilen)

    def gonder(self, e):
        f = self._secili()
        yol = f and self._yol(f)
        if not yol:
            return
        alicilar = self.ana.alici_listesi(None)
        if not alici_yok_uyarisi(self, alicilar):
            return
        modal(GonderDialog(self, "Form gönder: %s" % f["ad"], alicilar, C.VARSAYILAN_FORM_MESAJI,
                     {"form": f["ad"], "son_tarih": ""}, [yol], "Form gönderimi", None, self.ana))
        self.ana.tum_yenile()

    def eposta(self, e):
        f = self._secili()
        yol = f and self._yol(f)
        if not yol:
            return
        okul = self.veri.ayar("okul_adi") or ""
        govde = ("Merhaba,\n\n%s ektedir.\n\nİyi çalışmalar dilerim.\n\n%s\nRehber Öğretmen\n%s"
                 % (f["ad"], self.veri.ayar("rehber_adi"), okul))
        eposta_ile_gonder(self, self.ana, [yol], f["ad"], govde)
        self.ana.tum_yenile()

    def degistir(self, e):
        f = self._secili()
        if not f:
            return
        with wx.FileDialog(self, "Formun yeni dosyasını seçin", defaultDir=C.indirilenler_klasoru(),
                           wildcard="Formlar|*.pdf;*.docx;*.doc;*.xlsx;*.xls;*.odt;*.ods;*.rtf",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            C.form_dosyasini_degistir(self.veri, f["id"], fd.GetPath())
        self.yenile()
        self.ana.durum("Formun dosyası değiştirildi. Eski dosya Silinen Formlar klasöründe saklandı.")

    def sil(self, e):
        secili = self._secili(coklu=True)
        if not secili:
            return
        if evet_mi(self, "%d form kütüphaneden kaldırılsın mı?\n%s\n\nFormlar hemen yok edilmez; 'Silinen formlar' "
                         "listesinden geri alınabilir." % (len(secili), "\n".join(f["ad"] for f in secili))):
            for f in secili:
                C.form_sil(self.veri, f["id"])
            self.yenile()

    def geri_al(self, e):
        for f in self._secili(coklu=True):
            C.form_geri_al(self.veri, f["id"])
        self.yenile()

    def kalici_sil(self, e):
        secili = self._secili(coklu=True)
        if secili and evet_mi(self, "%d form KALICI olarak silinsin mi? Bu işlem geri alınamaz." % len(secili)):
            for f in secili:
                C.form_kalici_sil(self.veri, f["id"])
            self.yenile()

    def yukle(self, e):
        with wx.FileDialog(self, "Kütüphaneye eklenecek formları seçin", defaultDir=C.indirilenler_klasoru(),
                           wildcard="Formlar|*.pdf;*.docx;*.doc;*.xlsx;*.xls;*.odt;*.ods;*.rtf",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            yollar = fd.GetPaths()
        for y in yollar:
            varsayilan = os.path.splitext(os.path.basename(y))[0]
            with wx.TextEntryDialog(self, "Formun kütüphanede görünecek adı:", "Form adı", varsayilan) as td:
                ad = td.GetValue().strip() if td.ShowModal() == wx.ID_OK else varsayilan
            C.form_yukle(self.veri, y, ad or varsayilan)
        self.yenile()
        self.ana.durum("%d form kütüphaneye eklendi." % len(yollar))

    def orgm_indir(self, e, katalog=None):
        katalog = C.okul_katalogu(katalog or C.kayitli_katalog(self.veri.yollar)["katalog"])
        farklar = C.katalog_farklari(katalog, self.veri.formlar() + self.veri.formlar(silinmis=True))
        with KatalogDialog(self, farklar) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            secilen = d.secilenler()
        if not secilen:
            return

        def bitince(sonuclar, iptal):
            basarili = [o for o, r, h in sonuclar if h is None]
            hatali = [(o, h) for o, r, h in sonuclar if h is not None]
            self.yenile()
            self.ana.tum_yenile()
            m = "%d form indirildi%s." % (len(basarili), ", %d form indirilemedi" % len(hatali) if hatali else "")
            if iptal:
                m += " İşlem yarıda kesildi."
            if hatali:
                m += "\n\nİndirilemeyen %d form:\n" % len(hatali) + "\n".join(
                    "- %s %s: %s" % (o["kod"], o["ad"], C.indirme_hatasi_aciklamasi(h)) for o, h in hatali)
                m += ("\n\nİnternet bağlantısını kontrol edip yeniden deneyin. Sorun sürerse formu tarayıcıyla "
                      "ÖRGM sitesinden indirip 'Yeni form yükle' ile ekleyebilirsiniz.")
            modal(MetinDialog(self, "İndirme sonucu", m))

        ArkaPlanIsi(self, "Formlar indiriliyor", secilen, lambda o: C.katalogdan_indir(self.veri, o),
                    lambda o: o["ad"], bitince)

    def harita_guncelle(self, e):
        with wx.FileDialog(self, "ÖRGM form haritası PDF dosyasını seçin", defaultDir=C.indirilenler_klasoru(),
                           wildcard="PDF (*.pdf)|*.pdf", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            yol = fd.GetPath()
        try:
            katalog = C.form_haritasi_oku(yol)
        except Exception as ex:
            return hata(self, "Form haritası okunamadı: %s" % ex)
        if not katalog:
            return hata(self, "Bu PDF'te form bağlantısı bulunamadı. ÖRGM'nin form haritası dosyasını seçtiğinizden emin olun.")
        self.orgm_indir(None, katalog)


# ================================================================
# GÖNDERİM PENCERESİ (WhatsApp)
# ================================================================
def alici_yok_uyarisi(parent, alicilar, toplama_mi=False):
    """Gönderim penceresi açılmadan önce: alıcı yoksa ya da kimsenin telefonu yoksa açıklar. Dönüş: devam edilsin mi."""
    if not alicilar:
        if toplama_mi:
            hata(parent, "Gönderilecek öğretmen yok. Bu işteki şubelere Okul Bilgileri sayfasında sınıf "
                         "öğretmeni atayın ya da bütün şubeler formu zaten teslim etmiş olabilir.")
        else:
            hata(parent, "Henüz öğretmen eklenmedi. Önce Okul Bilgileri sayfasında öğretmenlerin ad soyad ve cep "
                         "telefonlarını girin (Excel'den toplu da alabilirsiniz).")
        return False
    if not any(C.numara_temizle(a.get("telefon")) for a in alicilar):
        hata(parent, "Listedeki öğretmenlerin hiçbirinin cep telefonu girilmemiş. Okul Bilgileri sayfasında "
                     "telefonları girdikten sonra yeniden deneyin.")
        return False
    return True


class GonderDialog(wx.Dialog):
    def __init__(self, parent, baslik, alicilar, sablon, alanlar, dosyalar, tur, toplama_id, ana):
        super().__init__(parent, title=baslik, size=(780, 680), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ana = ana
        self.veri = ana.veri
        self.alicilar = alicilar
        self.alanlar = dict(alanlar)
        self.alanlar.setdefault("okul", self.veri.ayar("okul_adi"))
        self.alanlar.setdefault("rehber", self.veri.ayar("rehber_adi"))
        self.dosyalar = dosyalar
        self.tur = tur
        self.toplama_id = toplama_id
        self.iptal = False
        self.calisiyor = False
        s = wx.BoxSizer(wx.VERTICAL)
        bilgi = ("WhatsApp masaüstü uygulaması açık ve oturumu açık olmalıdır. Gönderim sırasında fareye ve klavyeye "
                 "dokunmayın. Durdurmak için 'Durdur' düğmesine basın ya da fareyi ekranın sol üst köşesine götürün.")
        st = wx.StaticText(self, label=bilgi)
        st.Wrap(740)
        s.Add(st, 0, wx.ALL, 8)
        if dosyalar:
            s.Add(wx.StaticText(self, label="Gönderilecek dosya: " + ", ".join(os.path.basename(d) for d in dosyalar)),
                  0, wx.LEFT | wx.BOTTOM, 8)
        s.Add(wx.StaticText(self, label="Alıcılar:"), 0, wx.LEFT, 8)
        self.liste = wx.CheckListBox(self, choices=[self._alici_metni(a) for a in alicilar], size=(-1, 170))
        for i, a in enumerate(alicilar):
            if a.get("secili", True):
                self.liste.Check(i)
        s.Add(self.liste, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        dugme(self, d, "Tümünü işaretle", lambda e: [self.liste.Check(i, True) for i in range(len(alicilar))])
        dugme(self, d, "Hiçbirini işaretleme", lambda e: [self.liste.Check(i, False) for i in range(len(alicilar))])
        s.Add(d, 0, wx.LEFT, 4)
        if "son_tarih" in self.alanlar:
            self.son_tarih = etiketli(self, s, "Son teslim tarihi ({son_tarih}):", lambda: wx.TextCtrl(self),
                                      genislik=220)
            self.son_tarih.SetValue(self.alanlar.get("son_tarih") or "")
        else:
            self.son_tarih = None
        if any(a.get("mesaj") for a in alicilar):
            s.Add(wx.StaticText(self, label="Her kişiye kendisi için hazırlanmış mesaj gider (aşağıda ilki görünüyor). "
                                            "Diğerlerini 'Önizleme' ile görebilirsiniz."), 0, wx.ALL, 8)
        else:
            s.Add(wx.StaticText(self, label="Mesaj metni. Kendiliğinden doldurulanlar: " +
                                ", ".join("%s %s" % (k, v.lower()) for k, v in C.SABLON_ANAHTARLARI.items())), 0,
                  wx.ALL, 8)
        self.metin = wx.TextCtrl(self, value=sablon, style=wx.TE_MULTILINE | (
            wx.TE_READONLY if any(a.get("mesaj") for a in alicilar) else 0), size=(-1, 120))
        self.sonuclar = []  # (alıcı, gönderim kaydı)
        s.Add(self.metin, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self.bekleme = etiketli(self, s, "Mesajlar arası bekleme (saniye):",
                                lambda: wx.SpinCtrl(self, min=3, max=120, initial=8))
        self.durum = wx.StaticText(self, label="")
        s.Add(self.durum, 0, wx.ALL, 8)
        self.gauge = wx.Gauge(self, range=max(1, len(alicilar)))
        s.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        dugme(self, alt, "Önizleme", self.onizle)
        alt.AddStretchSpacer()
        self.gonder_b = dugme(self, alt, "Gönder", self.gonder)
        self.durdur_b = dugme(self, alt, "Durdur", self.durdur)
        self.durdur_b.Disable()
        self.kapat_b = wx.Button(self, wx.ID_CANCEL, "Kapat")
        alt.Add(self.kapat_b, 0, wx.ALL, 3)
        s.Add(alt, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_CLOSE, self.kapat)
        self.liste.SetFocus()

    @staticmethod
    def _alici_metni(a):
        tel = C.numara_goster(a["telefon"]) if C.numara_temizle(a.get("telefon")) else "telefon yok"
        return "%s - %s - %s" % (a["ad"] or "(öğretmen seçilmedi)", a.get("sube") or "-", tel)

    def _mesaj(self, a):
        if a.get("mesaj"):  # kişiye özel hazırlanmış mesaj (ör. randevu bildirimi)
            return a["mesaj"]
        alanlar = dict(self.alanlar, ad=a["ad"], sube=a.get("sube", ""))
        if self.son_tarih is not None:
            alanlar["son_tarih"] = self.son_tarih.GetValue().strip()
        return C.mesaj_olustur(self.metin.GetValue(), alanlar)

    def onizle(self, e):
        secili = list(self.liste.GetCheckedItems())
        if any(a.get("mesaj") for a in self.alicilar):
            secilenler = [self.alicilar[i] for i in secili] or self.alicilar
            return modal(MetinDialog(self, "Önizleme", "\n\n".join(
                "%s (%s):\n%s" % (a["ad"], a.get("sube", ""), self._mesaj(a)) for a in secilenler)))
        a = self.alicilar[secili[0]] if secili else (self.alicilar[0] if self.alicilar else {"ad": "Örnek Öğretmen"})
        modal(MetinDialog(self, "Önizleme", self._mesaj(a)))

    def gonder(self, e):
        secili = [self.alicilar[i] for i in self.liste.GetCheckedItems()]
        if not secili:
            return hata(self, "Gönderilecek kimse işaretlenmedi.")
        if not C.whatsapp_kurulu_mu():
            return hata(self, "Bu bilgisayarda WhatsApp masaüstü uygulaması bulunamadı. Microsoft Store'dan "
                              "'WhatsApp' uygulamasını kurup oturum açtıktan sonra yeniden deneyin.")
        telsiz = [a for a in secili if not C.numara_temizle(a.get("telefon"))]
        m = "%d kişiye WhatsApp mesajı gönderilecek." % len(secili)
        if telsiz:
            m += "\n%d kişinin telefonu olmadığı için atlanacak." % len(telsiz)
        m += "\n\nWhatsApp açık mı? Gönderim boyunca fareye ve klavyeye dokunmayın. Başlatılsın mı?"
        if not evet_mi(self, m):
            return
        self.calisiyor = True
        self.iptal = False
        self.gonder_b.Disable()
        self.kapat_b.Disable()
        self.durdur_b.Enable()
        self.gauge.SetRange(len(secili))
        self.gauge.SetValue(0)
        isler = [(a, self._mesaj(a)) for a in secili]
        bekleme = self.bekleme.GetValue()
        threading.Thread(target=self._dongu, args=(isler, bekleme), daemon=True).start()

    def _dongu(self, isler, bekleme):
        import random
        import time
        kayitlar = []
        try:
            for i, (a, metin) in enumerate(isler):
                if self.iptal:
                    break
                wx.CallAfter(self.durum.SetLabel, "(%d/%d) %s gönderiliyor..." % (i + 1, len(isler), a["ad"]))
                kayit = C.gonderim_kaydi(a, self.tur, self.alanlar.get("form", ""), metin, self.dosyalar,
                                         self.toplama_id)
                try:
                    C.tek_gonderim(kayit, C.numara_temizle(a.get("telefon")), metin, self.dosyalar)
                except Exception:
                    # Güvenlik durdurması (fare köşede)
                    self.iptal = True
                kayitlar.append(kayit)
                self.sonuclar.append((a, kayit))
                wx.CallAfter(self.gauge.SetValue, i + 1)
                if i < len(isler) - 1 and not self.iptal and kayit["sonuc"] != "ATLANDI":
                    bitis = time.time() + random.uniform(bekleme, bekleme + 1)
                    while time.time() < bitis and not self.iptal:
                        time.sleep(0.2)
        finally:
            wx.CallAfter(self._bitir, kayitlar)

    def _bitir(self, kayitlar):
        self.calisiyor = False
        self.durdur_b.Disable()
        self.kapat_b.Enable()
        self.gonder_b.Enable()
        yol, hata_metni = C.rapor_yaz(self.veri, kayitlar) if kayitlar else (None, "")
        ozet = C.gonderim_ozeti(kayitlar, self.iptal)
        if hata_metni:
            ozet += "\n\nRapor yazılamadı: " + hata_metni
        elif yol:
            ozet += "\n\nAyrıntılar gönderim raporuna yazıldı: %s" % yol
        self.durum.SetLabel("Gönderim bitti.")
        self.Raise()
        ekler = [("Raporu Excel'de aç", lambda e: C.dosyayi_ac(yol))] if yol else []
        modal(MetinDialog(self, "Gönderim sonucu", ozet, ekler))
        self.ana.tum_yenile()

    def durdur(self, e):
        self.iptal = True
        self.durum.SetLabel("Durduruluyor, sıradaki mesajdan önce duracak...")

    def kapat(self, e):
        if self.calisiyor:
            hata(self, "Gönderim sürüyor. Önce 'Durdur' düğmesine basın.")
            return
        e.Skip()


# ================================================================
# ÖZEL EĞİTİM ÖĞRENCİLERİ (Eğitsel Değerlendirme İsteği Formu hatırlatması)
# ================================================================
def tarih_ya_da_tire(iso):
    return C.okunur_tarih(iso, saatli=False) if iso else "-"


def _tarih_ctrl(parent, iso=None):
    """Boş bırakılabilen tarih seçici."""
    c = wx.adv.DatePickerCtrl(parent, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY | wx.adv.DP_ALLOWNONE)
    if iso:
        t = datetime.date.fromisoformat(iso)
        c.SetValue(wx.DateTime.FromDMY(t.day, t.month - 1, t.year))
    else:
        c.SetValue(wx.InvalidDateTime)
    return c


def _tarih_deger(c):
    if isinstance(c, GunSecimi):
        return c.iso()
    t = c.GetValue()
    if not t.IsValid():
        return None
    return datetime.date(t.GetYear(), t.GetMonth() + 1, t.GetDay()).isoformat()


class GunSecimi(wx.Choice):
    """Randevu günü: açılır listeden seçilir (bugün, yarın, sonraki hafta içi günler; dolu günlerde randevu sayısı)."""

    def __init__(self, parent, veri, iso=None, haric=None):
        super().__init__(parent)
        self.veri, self.haric = veri, haric
        self.doldur(iso)

    def doldur(self, iso=None):
        self.secenekler = RD.gun_secenekleri(self.veri, iso, haric=self.haric)
        self.Set([e for _, e in self.secenekler])
        isolar = [t for t, _ in self.secenekler]
        self.SetSelection(isolar.index(iso) if iso in isolar else 0)

    def iso(self):
        i = self.GetSelection()
        return self.secenekler[i][0] if 0 <= i < len(self.secenekler) else None


class SaatSecimi(wx.ComboBox):
    """Randevu saati: listeden seçilir ya da yazılır; dolu saatlerde kiminle olduğu yazar."""

    def __init__(self, parent, veri, saat="", haric=None):
        super().__init__(parent, value=saat or "", style=wx.CB_DROPDOWN)
        self.veri, self.haric = veri, haric

    def doldur(self, tarih):
        deger = self.saat()
        secenekler = RD.saat_secenekleri(self.veri, tarih, haric=self.haric)
        self.Set([e for _, e in secenekler])
        self.ChangeValue(deger or "")

    def saat(self):
        return OZ.saat_coz(self.GetValue().split(" - ")[0].strip()) or ""


class OgrenciDialog(wx.Dialog):
    def __init__(self, parent, o=None):
        super().__init__(parent, title="Öğrenciyi düzenle" if o else "Öğrenci ekle", size=(600, 820),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        o = o or {}
        s = wx.BoxSizer(wx.VERTICAL)
        self.ad = etiketli(self, s, "Adı soyadı:", lambda: wx.TextCtrl(self, value=o.get("ad", "")), genislik=320)
        self.no = etiketli(self, s, "Okul numarası:", lambda: wx.TextCtrl(self, value=o.get("ogrenci_no", "")),
                           genislik=120)
        self.sinif = etiketli(self, s, "Sınıfı / şubesi (ör. 2/A):", lambda: wx.TextCtrl(self, value=o.get("sinif", "")),
                              genislik=120)
        self.randevu = etiketli(self, s, "RAM randevu tarihi (yoksa boş bırakın):",
                                lambda: _tarih_ctrl(self, o.get("randevu")))
        self.saat = etiketli(self, s, "Randevu saati (ör. 14:30):",
                             lambda: wx.TextCtrl(self, value=o.get("randevu_saati", "")), genislik=80)
        self.destek = etiketli(self, s, "Destek eğitim raporu bitiş tarihi:", lambda: _tarih_ctrl(self, o.get("destek_bitis")))
        self.hastane = etiketli(self, s, "Hastane (sağlık kurulu) raporu bitiş tarihi:",
                                lambda: _tarih_ctrl(self, o.get("hastane_bitis")))
        self.tani = etiketli(self, s, "Eğitsel tanı:", lambda: wx.TextCtrl(self, value=o.get("egitsel_tani", "")),
                             genislik=320)
        self.onerilen = etiketli(self, s, "Önerilen özel eğitim:",
                                 lambda: wx.TextCtrl(self, value=o.get("onerilen_egitim", "")), genislik=320)
        self.karar_t = etiketli(self, s, "İlçe karar tarihi:", lambda: _tarih_ctrl(self, o.get("ilce_karar_tarihi")))
        self.karar_no = etiketli(self, s, "İlçe karar no:", lambda: wx.TextCtrl(self, value=o.get("ilce_karar_no", "")),
                                 genislik=120)
        self.son_inc = etiketli(self, s, "Son inceleme tarihi:", lambda: _tarih_ctrl(self, o.get("son_inceleme")))
        self.tibbi = etiketli(self, s, "Tıbbi tanılama:", lambda: wx.TextCtrl(self, value=o.get("tibbi_tanilama", "")),
                              genislik=320)
        self.notlar = etiketli(self, s, "Not (isteğe bağlı):",
                               lambda: wx.TextCtrl(self, value=o.get("notlar", ""), style=wx.TE_MULTILINE, size=(-1, 60)),
                               genislik=320)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.ad.SetFocus()

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            return hata(self, "Öğrencinin adını soyadını yazın.")
        e.Skip()

    def degerler(self):
        return {"ad": re.sub(r"\s+", " ", self.ad.GetValue()).strip(), "ogrenci_no": self.no.GetValue().strip(),
                "sinif": self.sinif.GetValue().strip(), "randevu": _tarih_deger(self.randevu),
                "randevu_saati": OZ.saat_coz(self.saat.GetValue()), "destek_bitis": _tarih_deger(self.destek),
                "hastane_bitis": _tarih_deger(self.hastane), "notlar": self.notlar.GetValue().strip(),
                "son_inceleme": _tarih_deger(self.son_inc), "egitsel_tani": self.tani.GetValue().strip(),
                "onerilen_egitim": self.onerilen.GetValue().strip(), "ilce_karar_tarihi": _tarih_deger(self.karar_t),
                "ilce_karar_no": self.karar_no.GetValue().strip(), "tibbi_tanilama": self.tibbi.GetValue().strip()}


class OzelEgitimSayfasi(wx.Panel):
    """Özel eğitim öğrencileri ve RAM randevuları; her randevu için Eğitsel Değerlendirme İsteği Formu takibi."""

    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.satirlar = []
        OZ.hazirla(self.veri)
        s = wx.BoxSizer(wx.VERTICAL)
        self.ozet = wx.StaticText(self, label="")
        f = self.ozet.GetFont()
        f.SetWeight(wx.FONTWEIGHT_BOLD)
        self.ozet.SetFont(f)
        s.Add(self.ozet, 0, wx.ALL, 8)
        ay = OZ.ayarlar(self.veri)
        ust = wx.BoxSizer(wx.HORIZONTAL)
        ust.Add(wx.StaticText(self, label="Form RAM'e randevudan kaç gün önce ulaşmalı:"), 0,
                wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.ram_gun = wx.SpinCtrl(self, min=0, max=30, initial=ay["ram_suresi"], size=(70, -1))
        ust.Add(self.ram_gun, 0, wx.ALL, 4)
        ust.Add(wx.StaticText(self, label="Formu hazırlama süresi (gün):"), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.hazirlik = wx.SpinCtrl(self, min=1, max=30, initial=ay["hazirlik"], size=(70, -1))
        ust.Add(self.hazirlik, 0, wx.ALL, 4)
        s.Add(ust, 0, wx.LEFT, 4)
        ust2 = wx.BoxSizer(wx.HORIZONTAL)
        ust2.Add(wx.StaticText(self, label="Hastane raporu: bitişten kaç gün önce uyarılsın:"), 0,
                 wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.hastane = wx.SpinCtrl(self, min=30, max=120, initial=ay["hastane"], size=(70, -1))
        ust2.Add(self.hastane, 0, wx.ALL, 4)
        ust2.Add(wx.StaticText(self, label="Destek eğitimi raporu: form bitişten kaç gün önce RAM'de olmalı:"), 0,
                 wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.destek = wx.SpinCtrl(self, min=0, max=120, initial=ay["destek"], size=(70, -1))
        ust2.Add(self.destek, 0, wx.ALL, 4)
        s.Add(ust2, 0, wx.LEFT, 4)
        ust3 = wx.BoxSizer(wx.HORIZONTAL)
        ust3.Add(wx.StaticText(self, label="Kademe geçişi formu son günü (anasınıfı, 4. ve 8. sınıflar; uyarılar "
                                           "bu ayın başından itibaren):"), 0,
                 wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        ey = OZ.egitim_yili()
        self.kademe = wx.adv.DatePickerCtrl(self, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY)
        try:
            self.kademe.SetValue(wx.DateTime.FromDMY(int(ay["kademe"][3:]), int(ay["kademe"][:2]) - 1, ey[1]))
        except Exception:
            self.kademe.SetValue(wx.DateTime.FromDMY(31, 4, ey[1]))
        ust3.Add(self.kademe, 0, wx.ALL, 4)
        s.Add(ust3, 0, wx.LEFT, 4)
        for c in (self.ram_gun, self.hazirlik, self.hastane, self.destek):
            c.Bind(wx.EVT_SPINCTRL, self.ayar_degisti)
        self.kademe.Bind(wx.adv.EVT_DATE_CHANGED, self.ayar_degisti)
        self.liste = liste_olustur(self, [("Öğrenci", 200), ("No", 55), ("Sınıf", 60), ("RAM kaydı", 230),
                                          ("RAM randevusu", 180),
                                          ("Form durumu", 250), ("Diğer takipler", 330), ("Eğitsel tanı", 200), ("Önerilen özel eğitim", 200),
                                          ("İlçe karar tarihi", 120), ("Karar no", 70), ("Son inceleme", 120),
                                          ("Tıbbi tanılama", 200), ("Hastane rapor bitiş", 130),
                                          ("Destek eğt. rapor bitiş", 140)])
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.duzenle)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "RAM listesini yükle (Excel)", self.yukle,
              "RAM'in gönderdiği öğrenci listesi; randevular kendiliğinden takvime ve hatırlatmalara girer")
        dugme(self, d, "Okul listesini yükle ve RAM listesiyle karşılaştır", self.okul_listesi,
              "e-Okul'dan aldığınız özel gereksinimli öğrenci listesi; RAM listesinde olmayanları (nakil) bulur")
        dugme(self, d, "RAM'e bildirim listesi", self.bildirim,
              "RAM listesinde olmayan öğrencilerin listesini Excel olarak hazırlar ve RAM'e e-postayla gönderir")
        dugme(self, d, "Öğrenci ekle", self.ekle)
        dugme(self, d, "Düzenle", self.duzenle, "Enter")
        dugme(self, d, "Sil", self.sil)
        dugme(self, d, "Form gönderildi / takip tamamlandı", lambda e: self.isaretle(True),
              "Seçili öğrencinin randevu formu, destek eğitimi ya da kademe geçişi formu, hastane raporu takibi")
        dugme(self, d, "Tamamlandı işaretini kaldır", lambda e: self.isaretle(False))
        dugme(self, d, "Formu aç (yeniden inceleme)", lambda e: self.formu_ac("Yeniden İnceleme"))
        dugme(self, d, "Formu aç (ilk inceleme)", lambda e: self.formu_ac("İlk İnceleme"))
        s.Add(d, 0, wx.ALL, 4)
        bilgi = wx.StaticText(self, label="Form e-Rehberlik üzerinden gönderilir. Program, randevudan önce formu "
                                          "hazırlamanız için hatırlatır; gönderince 'Form gönderildi' işaretleyin.\n"
                                          "Kişisel veriler: " + OZ.KVKK_BILGI)
        bilgi.Wrap(1000)
        s.Add(bilgi, 0, wx.ALL, 8)
        self.SetSizer(s)
        self.yenile()

    def ayar_degisti(self, e):
        self.veri.ayar_yaz("edif_ram_suresi", str(self.ram_gun.GetValue()))
        self.veri.ayar_yaz("edif_hazirlik", str(self.hazirlik.GetValue()))
        self.veri.ayar_yaz("edif_hastane", str(self.hastane.GetValue()))
        self.veri.ayar_yaz("edif_destek", str(self.destek.GetValue()))
        t = self.kademe.GetValue()
        self.veri.ayar_yaz("edif_kademe", "%02d-%02d" % (t.GetMonth() + 1, t.GetDay()))
        OZ.takvimi_esitle(self.veri)
        self.yenile()
        self.ana.yaklasan.yenile()

    def yenile(self):
        OZ.takvimi_esitle(self.veri)
        self.satirlar = OZ.ogrenciler(self.veri)
        durumlar = [OZ.form_durumu(self.veri, o)[0] for o in self.satirlar]
        takipler = [OZ.takip_ozeti(self.veri, o) for o in self.satirlar]
        satir_doldur(self.liste, [(o["ad"], o["ogrenci_no"], o["sinif"], OZ.ram_durumu(o),
                                   (C.okunur_tarih(o["randevu"], saatli=False) +
                                    ((" saat " + o["randevu_saati"]) if o["randevu_saati"] else "")) if o["randevu"]
                                   else "-", d, t or "-", o["egitsel_tani"] or "-", o["onerilen_egitim"] or "-",
                                   tarih_ya_da_tire(o["ilce_karar_tarihi"]), o["ilce_karar_no"] or "-",
                                   tarih_ya_da_tire(o["son_inceleme"]), o["tibbi_tanilama"] or "-",
                                   tarih_ya_da_tire(o["hastane_bitis"]), tarih_ya_da_tire(o["destek_bitis"]))
                                  for o, d, t in zip(self.satirlar, durumlar, takipler)])
        bekleyen = 0
        for i, (d, t) in enumerate(zip(durumlar, takipler)):
            if "son gün geçti" in t or "bugün son gün" in t:
                d = "Form gecikti" if not d.startswith("Form gecikti") else d
            if d.startswith("Form gönderildi"):
                self.liste.SetItemBackgroundColour(i, RENK_TESLIM)
            elif d.startswith("Form gecikti") or d.startswith("Form bugün"):
                self.liste.SetItemBackgroundColour(i, RENK_GECIKTI)
                bekleyen += 1
            elif d.startswith("Form bekleniyor"):
                self.liste.SetItemBackgroundColour(i, RENK_BEKLIYOR)
                bekleyen += 1
        randevulu = sum(1 for o in self.satirlar if o["randevu"] and o["randevu"] >= datetime.date.today().isoformat())
        diger = sum(1 for t in takipler if t)
        bildirilecek = sum(1 for o in self.satirlar if o["kaynak"] == "Okul listesi" and not o.get("ram_bildirim"))
        self.ozet.SetLabel(("%d öğrenci; %d öğrencinin yaklaşan RAM randevusu var, %d randevu formu bekleniyor; "
                            "%d öğrencinin rapor ya da kademe geçişi takibi var." % (len(self.satirlar), randevulu,
                                                                                     bekleyen, diger)
                            + (" RAM listesinde olmayan %d öğrenci RAM'e bildirilmeli." % bildirilecek
                               if bildirilecek else "")) if self.satirlar else
                           "Henüz öğrenci yok. RAM'in gönderdiği öğrenci listesini yükleyin ya da öğrenci ekleyin.")

    def secili_yap(self, oid):
        for i, o in enumerate(self.satirlar):
            if o["id"] == oid:
                self.liste.Select(i)
                self.liste.Focus(i)
                self.liste.EnsureVisible(i)
        self.liste.SetFocus()

    def _secili(self):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden öğrenci seçin.")
        return [self.satirlar[i] for i in idx]

    def _sonra(self):
        self.yenile()
        self.ana.yaklasan.yenile()
        self.ana.hatirlatma_durumu()

    def okul_listesi(self, e):
        if not any(o["kaynak"] == "RAM listesi" for o in OZ.ogrenciler(self.veri)):
            return hata(self, "Karşılaştırma için önce RAM'in gönderdiği öğrenci listesini 'RAM listesini yükle' "
                              "düğmesiyle yükleyin.")
        with wx.FileDialog(self, "e-Okul'dan aldığınız özel gereksinimli öğrenci listesini seçin",
                           wildcard="Excel (*.xlsx;*.xls)|*.xlsx;*.xls|Bütün dosyalar (*.*)|*.*",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            yol = fd.GetPath()
        try:
            gelenler = OZ.okul_listesini_oku(yol)
        except OZ.ListeOkunamadi as ex:
            return hata(self, str(ex))
        except Exception as ex:
            C.log_yaz("Okul listesi okunamadı: %s\n%s" % (yol, traceback.format_exc()), "HATA")
            return hata(self, "Liste okunurken sorun çıktı: %s" % ex)
        if not evet_mi(self, "Okul listesinde %d öğrenci var. Programdaki listeyle karşılaştırılsın mı? RAM listesinde "
                             "olmayanlar programa eklenir ve 'RAM'e bildirilmeli' olarak işaretlenir.\n\n"
                             "Kişisel veriler: %s" % (len(gelenler), OZ.KVKK_BILGI)):
            return
        self.ana.yedekleyici.yedek_al("okul listesi karşılaştırması öncesi")
        sonuc = OZ.okul_listesiyle_karsilastir(self.veri, gelenler)
        self._sonra()
        ram_var = sum(1 for x in sonuc["eslesen"] if x["kaynak"] == "RAM listesi")
        m = ["Okul listesindeki %d öğrenciden %d tanesi RAM'in listesinde var." % (len(gelenler), ram_var)]
        if sonuc["ram_disi"]:
            m += ["", "RAM'İN LİSTESİNDE OLMAYANLAR (%d) - nakil gelmiş ya da başka RAM'de değerlendirilmiş olabilir; "
                      "RAM'e bildirilmeli:" % len(sonuc["ram_disi"])]
            m += ["- %s%s%s" % (o["ad"], (" (%s)" % o["sinif"]) if o["sinif"] else "",
                                (", no %s" % o["ogrenci_no"]) if o["ogrenci_no"] else "") for o in sonuc["ram_disi"]]
        else:
            m += ["", "Okul listesindeki bütün öğrenciler RAM'in listesinde var."]
        if sonuc["okul_disi"]:
            m += ["", "PROGRAMDA OLUP OKUL LİSTESİNDE OLMAYANLAR (%d) - okuldan ayrılmış ya da e-Okul'a işlenmemiş "
                      "olabilir; kontrol edin, ayrılanları listeden silin:" % len(sonuc["okul_disi"])]
            m += ["- %s%s" % (o["ad"], (" (%s)" % o["sinif"]) if o["sinif"] else "") for o in sonuc["okul_disi"]]
        ekler = [("RAM'e bildirim listesini hazırla", lambda ev: self.bildirim(None))] if sonuc["ram_disi"] else []
        modal(MetinDialog(self, "Okul listesi karşılaştırması", "\n".join(m), ekler))

    def bildirim(self, e):
        liste = OZ.ram_kaydi_yok(self.veri, yalniz_bildirilmeyen=True)
        if not liste:
            tumu = OZ.ram_kaydi_yok(self.veri)
            if not tumu:
                return mesaj(self, "RAM listesinde olmayan öğrenci yok. Okulunuzun e-Okul listesini 'Okul listesini "
                                   "yükle ve RAM listesiyle karşılaştır' düğmesiyle yükleyerek kontrol edebilirsiniz.")
            if not evet_mi(self, "RAM listesinde olmayan öğrencilerin hepsi daha önce RAM'e bildirildi. Liste yine de "
                                 "hazırlansın mı?"):
                return
            liste = tumu
        with wx.MultiChoiceDialog(self, "RAM'e bildirilecek öğrencileri işaretleyin:", "RAM'e bildirim listesi",
                                  ["%s%s" % (o["ad"], (" (%s)" % o["sinif"]) if o["sinif"] else "") for o in liste]) as d:
            d.SetSelections(list(range(len(liste))))
            if d.ShowModal() != wx.ID_OK or not d.GetSelections():
                return
            secilen = [liste[i] for i in d.GetSelections()]
        okul = self.veri.ayar("okul_adi") or "Okul"
        yol = os.path.join(self.veri.yollar.ciktilar, C.dosya_adi_temizle(
            "%s - RAM listesinde olmayan özel gereksinimli öğrenciler %s.xlsx" % (okul, datetime.date.today().strftime("%d.%m.%Y"))))
        try:
            OZ.bildirim_excel(self.veri, secilen, yol)
        except PermissionError:
            return hata(self, "Dosya Excel'de açık. Kapatıp yeniden deneyin.")
        govde = ("Merhaba,\n\nOkulumuzda bulunan ve RAM'in gönderdiği özel eğitim öğrenci listesinde yer almayan %d "
                 "özel gereksinimli öğrencinin listesi ektedir. Öğrenciler nakil gelmiş ya da başka bir RAM'de "
                 "değerlendirilmiş olabilir. Bilgilerinize sunarım.\n\n%s\n%s Rehber Öğretmeni"
                 % (len(secilen), self.veri.ayar("rehber_adi") or "", okul))
        eposta_ile_gonder(self, self.ana, yol, "%s - RAM listesinde olmayan özel gereksinimli öğrenciler" % okul, govde,
                          ram_secili=True)
        if evet_mi(self, "Liste hazırlandı:\n%s\n\nBu %d öğrenci RAM'e bildirildi olarak işaretlensin mi? (Gönderemediyseniz "
                         "'Hayır' deyin; daha sonra yine bu düğmeyle gönderebilirsiniz.)" % (yol, len(secilen))):
            OZ.bildirildi_isaretle(self.veri, [o["id"] for o in secilen])
        self._sonra()

    def yukle(self, e):
        with wx.FileDialog(self, "RAM'in gönderdiği öğrenci listesini seçin", wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            yol = fd.GetPath()
        try:
            gelenler, okul = OZ.ram_listesini_oku(yol)
        except OZ.ListeOkunamadi as ex:
            return hata(self, str(ex))
        except Exception as ex:
            C.log_yaz("Öğrenci listesi okunamadı: %s\n%s" % (yol, traceback.format_exc()), "HATA")
            return hata(self, "Liste okunurken sorun çıktı: %s" % ex)
        okulum = self.veri.ayar("okul_adi")
        if okul and okulum and C.katla(okul)[:12] != C.katla(okulum)[:12] and not evet_mi(
                self, "Bu liste '%s' okuluna ait görünüyor; programdaki okulunuz '%s'. Yine de yüklensin mi?"
                      % (okul, okulum)):
            return
        randevulu = sum(1 for o in gelenler if o["randevu"])
        if not evet_mi(self, "Listede %d öğrenci var, %d tanesinin RAM randevusu yazılı.\n\nKİŞİSEL VERİLERİN "
                             "KORUNMASI HAKKINDA BİLGİLENDİRME\n%s\n\nBu bilgileri okuyup anladım; liste yüklensin mi?"
                             % (len(gelenler), randevulu, OZ.KVKK_BILGI)):
            return
        self.ana.yedekleyici.yedek_al("öğrenci listesi yükleme öncesi")
        eklenen, guncellenen, degisen = OZ.listeyi_aktar(self.veri, gelenler)
        self._sonra()
        mesaj(self, "Liste yüklendi: %d öğrenci eklendi, %d öğrencinin bilgisi güncellendi%s. Yaklaşan randevular "
                    "Yaklaşan İşler'e ve hatırlatmalara eklendi."
              % (eklenen, guncellenen, (", %d öğrencinin randevusu değişti" % degisen) if degisen else ""))

    def ekle(self, e):
        with OgrenciDialog(self) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            OZ.kaydet(self.veri, d.degerler())
        self._sonra()

    def duzenle(self, e):
        secili = self._secili()
        if not secili:
            return
        o = dict(secili[0])
        with OgrenciDialog(self, o) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            yeni = d.degerler()
        OZ.kaydet(self.veri, yeni, oid=o["id"], kaynak=o.get("kaynak") or "Elle")
        self._sonra()

    def sil(self, e):
        secili = self._secili()
        if secili and evet_mi(self, "%d öğrenci listeden silinsin mi? (Takvimdeki form hatırlatmaları da silinir.)"
                                    % len(secili)):
            for o in secili:
                OZ.sil(self.veri, o["id"])
            self._sonra()

    def isaretle(self, gonderildi):
        secili = self._secili()
        if not secili:
            return
        OZ.takvimi_esitle(self.veri)
        adaylar = []
        for o in secili:
            for ad, k in OZ.tum_takipler(self.veri, o):
                if bool(k["tamam"]) != gonderildi:
                    adaylar.append((o, ad, k))
        if not adaylar:
            return mesaj(self, "Seçili öğrenciler için %s takip yok." % ("bekleyen" if gonderildi else "tamamlanmış"))
        if len(adaylar) == 1:
            secilenler = adaylar
        else:
            metinler = ["%s - %s (son gün %s)" % (o["ad"], ad, C.okunur_tarih(k["tarih"], saatli=False))
                        for o, ad, k in adaylar]
            with wx.MultiChoiceDialog(self, "Hangi takipler %s?" % ("tamamlandı" if gonderildi else
                                                                    "tamamlanmadı olarak işaretlensin"),
                                      "Takipler", metinler) as d:
                if d.ShowModal() != wx.ID_OK:
                    return
                secilenler = [adaylar[i] for i in d.GetSelections()]
        for _, _, k in secilenler:
            self.veri.takvim_tamam(k["id"], gonderildi)
        self._sonra()

    def formu_ac(self, tur):
        aday = [f for f in self.veri.formlar() if "egitsel degerlendirme" in C.katla(f["ad"])
                and C.katla(tur) in C.katla(f["ad"])]
        for f in aday:
            yol = self.veri.form_dosya_yolu(f)
            if yol and os.path.exists(yol):
                return C.dosyayi_ac(yol)
        mesaj(self, "Eğitsel Değerlendirme İsteği Formu (%s) form kütüphanesinde bulunamadı. Form Kütüphanesi "
                    "sayfasında 'ÖRGM formlarını indir' düğmesiyle indirebilirsiniz. Formu e-Rehberlik üzerinden "
                    "doldurup gönderiyorsanız bu adıma gerek yoktur." % tur)


# ================================================================
# YAKLAŞAN İŞLER (takvim)
# ================================================================
class TakvimDialog(wx.Dialog):
    def __init__(self, parent, kayit=None):
        super().__init__(parent, title="Takvim kaydını düzenle" if kayit else "Takvime iş ekle", size=(520, 340))
        s = wx.BoxSizer(wx.VERTICAL)
        self.ad = etiketli(self, s, "İşin adı:", lambda: wx.TextCtrl(self), genislik=340)
        self.tarih = etiketli(self, s, "Tarih:", lambda: wx.adv.DatePickerCtrl(
            self, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY))
        self.aciklama = etiketli(self, s, "Açıklama (isteğe bağlı):",
                                 lambda: wx.TextCtrl(self, style=wx.TE_MULTILINE, size=(-1, 70)), genislik=340)
        self.kaynaga_don = False
        if kayit:
            self.ad.SetValue(kayit["ad"])
            t = datetime.date.fromisoformat(kayit["tarih"])
            self.tarih.SetValue(wx.DateTime.FromDMY(t.day, t.month - 1, t.year))
            self.aciklama.SetValue(kayit.get("aciklama") or "")
            if kayit.get("kaynak") == "RAM" and kayit.get("ram_tarihi"):
                self.ram_tarihi = datetime.date.fromisoformat(kayit["ram_tarihi"])
                st = wx.StaticText(self, label="RAM'in belirlediği tarih: %s. Tarihi değiştirirseniz RAM takvimi "
                                               "güncellense de sizin tarihiniz korunur."
                                               % C.okunur_tarih(kayit["ram_tarihi"], saatli=False))
                st.Wrap(480)
                s.Add(st, 0, wx.ALL, 8)
                dugme(self, s, "RAM'in tarihine dön", self.ram_tarihine_don,
                      "Kayıt yeniden RAM takvimini izler")
        else:
            self.tarih.SetValue(wx.DateTime.Now().Add(wx.DateSpan(days=7)))
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.ad.SetFocus()

    def ram_tarihine_don(self, e):
        t = self.ram_tarihi
        self.tarih.SetValue(wx.DateTime.FromDMY(t.day, t.month - 1, t.year))
        self.kaynaga_don = True
        self.tarih.SetFocus()

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            return hata(self, "İşin adını yazın.")
        e.Skip()

    def degerler(self):
        t = self.tarih.GetValue()
        return (self.ad.GetValue().strip(), datetime.date(t.GetYear(), t.GetMonth() + 1, t.GetDay()).isoformat(),
                self.aciklama.GetValue().strip())


class PlanTarihDialog(wx.Dialog):
    def __init__(self, parent, ad, tarih):
        super().__init__(parent, title="Tarihi değiştir", size=(480, 200))
        s = wx.BoxSizer(wx.VERTICAL)
        st = wx.StaticText(self, label=ad)
        st.Wrap(440)
        s.Add(st, 0, wx.ALL, 8)
        self.tarih = etiketli(self, s, "Son tarih:", lambda: wx.adv.DatePickerCtrl(
            self, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY))
        self.tarih.SetValue(wx.DateTime.FromDMY(tarih.day, tarih.month - 1, tarih.year))
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.tarih.SetFocus()

    def deger(self):
        t = self.tarih.GetValue()
        return datetime.date(t.GetYear(), t.GetMonth() + 1, t.GetDay())


class PlanOnizlemeDialog(wx.Dialog):
    """Plandan okunan çalışmaları gösterir; öğretmen işaretlediklerini takvime aktarır."""

    def __init__(self, parent, sonuc, dosya_adi):
        super().__init__(parent, title="Yıllık planı takvime aktar", size=(1060, 700),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
        self.sonuc = sonuc
        self.kayitlar = sonuc["kayitlar"]
        bugun = datetime.date.today()
        s = wx.BoxSizer(wx.VERTICAL)
        yeni = sum(1 for k in self.kayitlar if k["durum"] == "Yeni")
        degisen = sum(1 for k in self.kayitlar if k["durum"] == "Tarihi değişti")
        oneri = sum(1 for k in self.kayitlar if k["oneri"])
        bilgi = ("%s: %s%s, %d - %d eğitim yılı. %d çalışma okundu: %d yeni, %d tanesinin tarihi değişmiş, "
                 "%d tanesi takviminizde zaten var. %d çalışma sınıf öğretmenlerinden istenebilecek işlere benziyor."
                 % (dosya_adi, sonuc["bicim"], (" (%s)" % sonuc["okul"]) if sonuc["okul"] else "",
                    sonuc["donem"][0], sonuc["donem"][1], len(self.kayitlar), yeni, degisen,
                    len(self.kayitlar) - yeni - degisen, oneri))
        st = wx.StaticText(self, label=bilgi)
        st.Wrap(1000)
        s.Add(st, 0, wx.ALL, 8)
        st2 = wx.StaticText(self, label="Takvime aktarılacak çalışmaları işaretleyin (Boşluk tuşu). Tarihi geçmiş "
                                        "çalışmalar işaretsiz gelir. Takvimde tarih olarak çalışmanın son günü yazılır.")
        st2.Wrap(1000)
        s.Add(st2, 0, wx.LEFT | wx.RIGHT, 8)
        self.liste = wx.ListCtrl(self, style=wx.LC_REPORT | wx.BORDER_SUNKEN)
        self.liste.EnableCheckBoxes(True)
        for i, (ad, gen) in enumerate((("Çalışma", 380), ("Son tarih", 150), ("Şubelerden istenebilir mi?", 190),
                                       ("Sınıflar", 170), ("Durum", 130))):
            self.liste.InsertColumn(i, ad, width=gen)
        for i, k in enumerate(self.kayitlar):
            self.liste.InsertItem(i, k["calisma"])
            self._satir_yaz(i)
            self.liste.CheckItem(i, k["durum"] in ("Yeni", "Tarihi değişti") and k["bitis"] >= bugun)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        d = wx.WrapSizer()
        dugme(self, d, "Tümünü işaretle", lambda e: self._isaretle(lambda k: True))
        dugme(self, d, "Hiçbirini işaretleme", lambda e: self._isaretle(lambda k: False))
        dugme(self, d, "Yalnız yeni ve değişenler", lambda e: self._isaretle(lambda k: k["durum"] in ("Yeni", "Tarihi değişti")))
        dugme(self, d, "Tarihi geçmişleri de işaretle",
              lambda e: [self.liste.CheckItem(i, True) for i, k in enumerate(self.kayitlar) if k["bitis"] < bugun])
        dugme(self, d, "Seçilinin tarihini değiştir", self.tarih_degistir)
        if sonuc["uyarilar"]:
            dugme(self, d, "Uyarıları göster (%d)" % len(sonuc["uyarilar"]),
                  lambda e: modal(MetinDialog(self, "Plan okunurken görülenler", "\n".join(sonuc["uyarilar"]))))
        s.Add(d, 0, wx.LEFT | wx.RIGHT, 4)
        alt = wx.StdDialogButtonSizer()
        tamam = wx.Button(self, wx.ID_OK, "İşaretlileri takvime aktar")
        alt.AddButton(tamam)
        alt.AddButton(wx.Button(self, wx.ID_CANCEL, "Vazgeç"))
        alt.Realize()
        s.Add(alt, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.tarih_degistir)
        if self.kayitlar:
            self.liste.Select(0)
            self.liste.Focus(0)
        self.liste.SetFocus()

    def _satir_yaz(self, i):
        k = self.kayitlar[i]
        durum = k["durum"]
        if durum in ("Tarihi değişti", "Siz değiştirmiştiniz") and k.get("eski_tarih"):
            durum += " (takviminizde %s)" % C.okunur_tarih(k["eski_tarih"], saatli=False)
        if k.get("tahmini"):
            durum += ", tarih tahmini"
        for j, v in enumerate((C.okunur_tarih(k["bitis"].isoformat(), saatli=False),
                               k["oneri"] or "Hayır, kendi işiniz", k["siniflar"] or "-", durum), start=1):
            self.liste.SetItem(i, j, v)

    def _isaretle(self, kosul):
        for i, k in enumerate(self.kayitlar):
            self.liste.CheckItem(i, bool(kosul(k)))

    def tarih_degistir(self, e):
        i = self.liste.GetFirstSelected()
        if i < 0:
            return hata(self, "Önce listeden bir çalışma seçin.")
        k = self.kayitlar[i]
        with PlanTarihDialog(self, k["calisma"], k["bitis"]) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            k["bitis"] = d.deger()
        if k.get("baslangic") and k["baslangic"] > k["bitis"]:
            k["baslangic"] = k["bitis"]
        k["tahmini"] = False
        if k["durum"] == "Takvimde var":
            k["durum"] = "Tarihi değişti"
            k["eski_tarih"] = k.get("eski_tarih") or ""
        self._satir_yaz(i)
        self.liste.CheckItem(i, True)

    def secilenler(self):
        return [k for i, k in enumerate(self.kayitlar) if self.liste.IsItemChecked(i)]


def plan_denetle(parent, ana, yol, devam_dugmesi=True):
    """Planı Çubuk RAM'in değerlendirme ölçütlerine göre kontrol eder, eksikleri ve hataları gösterir.
    Dönüş: True (devam), False (vazgeç)."""
    veri = ana.veri
    try:
        wx.BeginBusyCursor()
        try:
            sonuc = PD.denetle(yol, veri.ayar("okul_adi"), PD.riba_hedeflerini_al(veri),
                               GN.veri_dosyasi(veri.yollar))
        finally:
            wx.EndBusyCursor()
    except PD.PlanOkunamadi:
        if devam_dugmesi:
            return True  # e-Rehberlik biçiminde olmayan planlar (ör. elle hazırlanan çerçeve plan) kontrol edilemez
        hata(parent, "Bu plan e-Rehberlik'ten indirilen biçimde değil; kontrol yalnızca e-Rehberlik Excel "
                     "planlarında yapılabilir.")
        return False
    except Exception:
        C.log_yaz("Plan kontrolü yapılamadı: %s\n%s" % (yol, traceback.format_exc()), "HATA")
        if devam_dugmesi:
            return True
        hata(parent, "Plan kontrol edilirken bir sorun çıktı.")
        return False
    okul = veri.ayar("okul_adi") or sonuc["okul"]
    rapor = os.path.join(veri.yollar.ciktilar, C.dosya_adi_temizle("Plan Kontrol Raporu - %s - %s.txt"
                                                                  % (okul, datetime.date.today().strftime("%d.%m.%Y"))))
    try:
        PD.txt_raporu_olustur(sonuc, okul, rapor)
    except OSError:
        rapor = None
    metin = PD.eksikler_metni(sonuc)
    oz = sonuc["ozet"]
    with PlanKontrolDialog(parent, metin, rapor, devam_dugmesi, eksik=oz["hayir"]) as d:
        return d.ShowModal() == wx.ID_OK


class PlanKontrolDialog(wx.Dialog):
    def __init__(self, parent, metin, rapor, devam_dugmesi, eksik=0):
        super().__init__(parent, title="Yıllık plan kontrolü", size=(820, 620),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        self.metin = wx.TextCtrl(self, value=metin, style=wx.TE_MULTILINE | wx.TE_READONLY)
        s.Add(self.metin, 1, wx.EXPAND | wx.ALL, 8)
        if devam_dugmesi and eksik:
            st = wx.StaticText(self, label="Planı e-Rehberlik'te düzeltip yeniden indirebilir ya da bu haliyle "
                                           "takvime aktarmaya devam edebilirsiniz.")
            s.Add(st, 0, wx.LEFT | wx.RIGHT, 8)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        if devam_dugmesi:
            b = wx.Button(self, wx.ID_OK, "Takvime aktarmaya devam et")
            alt.Add(b, 0, wx.ALL, 3)
        if rapor:
            dugme(self, alt, "Ayrıntılı raporu aç", lambda e: C.dosyayi_ac(rapor),
                  "Bütün ölçütler; rapor Çıktılar klasörüne kaydedildi")
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Vazgeç" if devam_dugmesi else "Kapat"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizer(s)
        self.metin.SetFocus()
        self.metin.SetInsertionPoint(0)


def plan_sec(parent):
    with wx.FileDialog(parent, "Yıllık rehberlik planını seçin (e-Rehberlik'ten indirilen Excel)",
                       wildcard="Excel dosyaları (*.xlsx;*.xlsm)|*.xlsx;*.xlsm|Bütün dosyalar (*.*)|*.*",
                       style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
        return fd.GetPath() if fd.ShowModal() == wx.ID_OK else None


def plan_kontrol_et(parent, ana):
    """Yalnızca kontrol (takvime aktarmadan)."""
    yol = plan_sec(parent)
    if yol:
        plan_denetle(parent, ana, yol, devam_dugmesi=False)


def plan_yukle(parent, ana):
    """Yıllık planı seçtirir, okur, kontrol eder, önizlemede gösterir ve onaylananları takvime aktarır."""
    yol = plan_sec(parent)
    if not yol:
        return
    try:
        wx.BeginBusyCursor()
        try:
            sonuc = PL.plani_oku(yol)
        finally:
            wx.EndBusyCursor()
    except PL.PlanOkunamadi as e:
        return hata(parent, "Plan okunamadı.\n\n%s" % e)
    except Exception as e:
        C.log_yaz("Plan okunamadı: %s\n%s" % (yol, traceback.format_exc()), "HATA")
        return hata(parent, "Plan okunurken beklenmedik bir sorun çıktı: %s" % e)
    veri = ana.veri
    okul = veri.ayar("okul_adi")
    if sonuc["okul"] and okul and C.katla(sonuc["okul"])[:12] != C.katla(okul)[:12] and not evet_mi(
            parent, "Bu plan '%s' okuluna ait görünüyor; programdaki okulunuz '%s'.\n\nYine de devam edilsin mi?"
                    % (sonuc["okul"], okul)):
        return
    if not plan_denetle(parent, ana, yol):
        return
    cikanlar = C.plan_karsilastir(veri, sonuc["kayitlar"])
    with PlanOnizlemeDialog(parent, sonuc, os.path.basename(yol)) as d:
        if d.ShowModal() != wx.ID_OK:
            return
        secilen = d.secilenler()
    kaldir = []
    if cikanlar and evet_mi(parent, "Daha önce yüklediğiniz plandaki %d çalışma yeni planda yok:\n\n%s%s\n\n"
                                    "Bunlar takvimden kaldırılsın mı? (Tamamlandı işaretlediğiniz ve takibini "
                                    "başlattığınız işler etkilenmez.)"
                                    % (len(cikanlar), "\n".join("- " + m["ad"] for m in cikanlar[:12]),
                                       "\n- ..." if len(cikanlar) > 12 else ""), "Plandan çıkan çalışmalar"):
        kaldir = [m for m in cikanlar if not m["toplama_id"]]
    if not secilen and not kaldir:
        return mesaj(parent, "Takvimde bir değişiklik yapılmadı.")
    ana.yedekleyici.yedek_al("plan yükleme öncesi")
    eklenen, guncellenen, kaldirilan = C.plan_aktar(veri, secilen, kaldir)
    ana.yaklasan.yenile()
    ana.nb.SetSelection(ana.nb.FindPage(ana.yaklasan))
    m = "Yıllık plan takvime aktarıldı: %d çalışma eklendi, %d çalışmanın bilgisi güncellendi" % (eklenen, guncellenen)
    if kaldirilan:
        m += ", %d çalışma kaldırıldı" % kaldirilan
    m += (".\n\nYaklaşan İşler sayfasında 'Göster' kutusundan 'Şubelerden istenebilecek işler'i seçerek sınıf "
          "öğretmenlerinden isteyeceğiniz çalışmaları görebilir, Enter ile takibini başlatabilirsiniz.")
    mesaj(parent, m)


# ================================================================
# KURUL TOPLANTILARI VE TUTANAKLAR
# ================================================================
class UyeDialog(wx.Dialog):
    def __init__(self, parent, kurul, u=None):
        super().__init__(parent, title="Üyeyi düzenle" if u else "Üye ekle")
        u = u or {}
        s = wx.BoxSizer(wx.VERTICAL)
        ogretmen = bool(u.get("ogretmen_id"))
        if ogretmen:
            s.Add(wx.StaticText(self, label="Bu üye öğretmen listesinden seçildi; adı ve telefonu Okul Bilgileri "
                                            "sayfasından değişir."), 0, wx.ALL, 8)
        self.ad = etiketli(self, s, "Adı soyadı:", lambda: wx.TextCtrl(self, value=u.get("ad", "")), genislik=300)
        self.gorev = etiketli(self, s, "Kuruldaki görevi:",
                              lambda: wx.ComboBox(self, value=u.get("gorev", ""),
                                                  choices=TP.KURULLAR[kurul]["gorevler"]), genislik=380)
        self.tel = etiketli(self, s, "Cep telefonu (davet için, isteğe bağlı):",
                            lambda: wx.TextCtrl(self, value=u.get("telefon", "") or ""), genislik=160)
        if ogretmen:
            self.ad.Disable()
            self.tel.Disable()
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        (self.gorev if ogretmen else self.ad).SetFocus()

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            return hata(self, "Üyenin adını soyadını yazın.")
        e.Skip()

    def degerler(self):
        return (re.sub(r"\s+", " ", self.ad.GetValue()).strip(), self.gorev.GetValue().strip() or "Üye",
                self.tel.GetValue().strip())


class UyelerDialog(wx.Dialog):
    """Kurulların üyeleri. Öğretmenler Okul Bilgileri'ndeki listeden seçilir; veli, okul-aile birliği gibi
    üyeler elle eklenir."""

    def __init__(self, parent, veri, kurul="rpd"):
        super().__init__(parent, title="Kurul üyeleri", size=(760, 560), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.veri = veri
        self.satirlar = []
        s = wx.BoxSizer(wx.VERTICAL)
        self.kurul = etiketli(self, s, "Kurul:", lambda: wx.Choice(self, choices=[TP.KURULLAR[k]["ad"]
                                                                                 for k in TP.KURUL_SIRASI]))
        self.kurul.SetSelection(TP.KURUL_SIRASI.index(kurul) if kurul in TP.KURUL_SIRASI else 0)
        self.kurul.Bind(wx.EVT_CHOICE, lambda e: self.yenile())
        self.liste = liste_olustur(self, [("Adı soyadı", 220), ("Görevi", 330), ("Telefon", 130)])
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.duzenle)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "Öğretmen listesinden ekle", self.ogretmenden)
        dugme(self, d, "Elle ekle (veli, okul-aile birliği vb.)", self.ekle)
        dugme(self, d, "Düzenle", self.duzenle, "Enter")
        dugme(self, d, "Sil", self.sil)
        dugme(self, d, "Başka kurulun üyelerini kopyala", self.kopyala)
        s.Add(d, 0, wx.ALL, 4)
        self.bilgi = wx.StaticText(self, label="")
        s.Add(self.bilgi, 0, wx.ALL, 8)
        kapat = wx.Button(self, wx.ID_CANCEL, "Kapat")
        s.Add(kapat, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        self.SetSizer(s)
        self.yenile()
        self.kurul.SetFocus()

    def _kurul(self):
        return TP.KURUL_SIRASI[self.kurul.GetSelection()]

    def yenile(self):
        self.satirlar = TP.uyeler(self.veri, self._kurul())
        satir_doldur(self.liste, [(u["ad"], u["gorev"], C.numara_goster(u["telefon"]) if u["telefon"] else "-")
                                  for u in self.satirlar])
        self.bilgi.SetLabel(("Kurulun görevleri: " if TP.KURULLAR[self._kurul()].get("ozel") else
                             "Yönetmelikteki üyeler: ") + "; ".join(g for g in TP.KURULLAR[self._kurul()]["gorevler"]
                                                                if g != "Üye") +
                            ". Tutanaktaki imza sırası görev sırasıdır.")
        self.bilgi.Wrap(720)
        self.Layout()

    def _secili(self):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden üye seçin.")
        return [self.satirlar[i] for i in idx]

    def ogretmenden(self, e):
        ogretmenler = self.veri.ogretmenler()
        if not ogretmenler:
            return hata(self, "Öğretmen listesi boş. Öğretmenleri Okul Bilgileri sayfasından ekleyin ya da 'Elle ekle'yi "
                              "kullanın.")
        mevcut = {u["ogretmen_id"] for u in self.satirlar if u["ogretmen_id"]}
        adaylar = [o for o in ogretmenler if o["id"] not in mevcut]
        if not adaylar:
            return mesaj(self, "Öğretmen listesindeki herkes bu kurulda zaten var.")
        with wx.MultiChoiceDialog(self, "Kurula eklenecek öğretmenleri işaretleyin:", "Öğretmen seç",
                                  ["%s%s" % (o["ad_soyad"], (" (%s)" % o["gorev"]) if o["gorev"] else "")
                                   for o in adaylar]) as d:
            if d.ShowModal() != wx.ID_OK or not d.GetSelections():
                return
            secilen = [adaylar[i] for i in d.GetSelections()]
        gorevler = TP.KURULLAR[self._kurul()]["gorevler"]
        with wx.SingleChoiceDialog(self, "Seçtiğiniz %d öğretmenin kuruldaki görevi:" % len(secilen), "Görev",
                                   gorevler) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            gorev = gorevler[d.GetSelection()]
        for o in secilen:
            TP.uye_kaydet(self.veri, self._kurul(), o["ad_soyad"], gorev, o["telefon"] or "", o["id"])
        self.yenile()

    def ekle(self, e):
        with UyeDialog(self, self._kurul()) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            ad, gorev, tel = d.degerler()
        TP.uye_kaydet(self.veri, self._kurul(), ad, gorev, tel)
        self.yenile()

    def duzenle(self, e):
        secili = self._secili()
        if not secili:
            return
        u = secili[0]
        with UyeDialog(self, self._kurul(), u) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            ad, gorev, tel = d.degerler()
        TP.uye_kaydet(self.veri, self._kurul(), ad, gorev, tel, u["ogretmen_id"], u["id"])
        self.yenile()

    def sil(self, e):
        secili = self._secili()
        if secili and evet_mi(self, "%d üye kuruldan çıkarılsın mı?" % len(secili)):
            for u in secili:
                TP.uye_sil(self.veri, u["id"])
            self.yenile()

    def kopyala(self, e):
        diger = [k for k in TP.KURUL_SIRASI if k != self._kurul()]
        with wx.SingleChoiceDialog(self, "Hangi kurulun üyeleri kopyalansın? Görevleri sonra düzenleyebilirsiniz.",
                                   "Üyeleri kopyala", [TP.KURULLAR[k]["ad"] for k in diger]) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            kaynak = diger[d.GetSelection()]
        adlar = {C.katla(u["ad"]) for u in self.satirlar}
        gorevler = TP.KURULLAR[self._kurul()]["gorevler"]
        n = 0
        for u in TP.uyeler(self.veri, kaynak):
            if C.katla(u["ad"]) in adlar:
                continue
            gorev = u["gorev"] if u["gorev"] in gorevler else self._gorev_esle(u["gorev"], gorevler)
            TP.uye_kaydet(self.veri, self._kurul(), u["ad"], gorev, u["telefon"] or "", u["ogretmen_id"])
            n += 1
        self.yenile()
        mesaj(self, "%d üye kopyalandı. Görevlerini kontrol edin." % n)

    @staticmethod
    def _gorev_esle(gorev, gorevler):
        g = C.katla(gorev)
        for anahtar in ("mudur", "rehber", "veli", "ogrenci", "ogretmen"):
            if anahtar in g:
                if anahtar == "mudur" and "yardimci" not in g:
                    return gorevler[0]
                for x in gorevler:
                    if anahtar in C.katla(x) and ("yardimci" in g) == ("yardimci" in C.katla(x)):
                        return x
        return "Üye"


class ToplantiDialog(wx.Dialog):
    """Toplantının tarihi, saati, yeri ve gündemi."""

    def __init__(self, parent, t):
        super().__init__(parent, title="Toplantıyı planla: " + TP.toplanti_adi(t), size=(760, 640),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        if t["donem"] and t["son_tarih"]:
            st = wx.StaticText(self, label="Yönetmeliğe göre en geç %s tarihine kadar yapılmalı."
                               % TP.tarih_metni(t["son_tarih"], gunlu=False))
            s.Add(st, 0, wx.ALL, 8)
        self.tarih = etiketli(self, s, "Toplantı tarihi:", lambda: _tarih_ctrl(self, t["tarih"]))
        self.saat = etiketli(self, s, "Saati (ör. 15:30):", lambda: wx.TextCtrl(self, value=t["saat"] or ""),
                             genislik=90)
        self.yer = etiketli(self, s, "Yeri (ör. Öğretmenler odası):", lambda: wx.TextCtrl(self, value=t["yer"] or ""),
                            genislik=300)
        s.Add(wx.StaticText(self, label="Gündem maddeleri (her satıra bir madde; numara yazmayın):"), 0,
              wx.LEFT | wx.TOP, 8)
        self.gundem = wx.TextCtrl(self, value="\n".join(t["gundem"]), style=wx.TE_MULTILINE)
        s.Add(self.gundem, 1, wx.EXPAND | wx.ALL, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        if t["donem"]:
            dugme(self, d, "Hazır gündemi geri yükle",
                  lambda e: self.gundem.SetValue("\n".join(TP.KURULLAR[t["kurul"]]["gundem"][t["donem"]])))
        s.Add(d, 0, wx.LEFT, 4)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.tarih.SetFocus()

    def tamam(self, e):
        if not _tarih_deger(self.tarih):
            return hata(self, "Toplantı tarihini seçin.")
        saat = self.saat.GetValue().strip()
        if saat and not OZ.saat_coz(saat):
            return hata(self, "Saati 15:30 biçiminde yazın.")
        if not self.gundem_listesi():
            return hata(self, "En az bir gündem maddesi yazın.")
        e.Skip()

    def gundem_listesi(self):
        return [re.sub(r"^\s*\d+\s*[.)-]\s*", "", g).strip() for g in self.gundem.GetValue().splitlines() if g.strip()]

    def degerler(self):
        return _tarih_deger(self.tarih), OZ.saat_coz(self.saat.GetValue()) or "", self.yer.GetValue().strip(), \
            self.gundem_listesi()


class TutanakDialog(wx.Dialog):
    """Toplantıdan sonra: katılanlar ve her gündem maddesinin görüşmesi/kararı."""

    def __init__(self, parent, veri, t):
        super().__init__(parent, title="Tutanak: " + TP.toplanti_adi(t), size=(860, 760),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.veri = veri
        self.t = t
        self.uyeler = TP.uyeler(veri, t["kurul"])
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label="Toplantıya katılan üyeleri işaretleyin (boşluk tuşu):"), 0, wx.LEFT | wx.TOP, 8)
        self.katilan = wx.CheckListBox(self, choices=["%s - %s" % (u["ad"], u["gorev"]) for u in self.uyeler],
                                       size=(-1, 140))
        ilk = not t["katilanlar"] and not any(k.strip() for k in t["kararlar"])
        for i, u in enumerate(self.uyeler):
            if ilk or u["id"] in t["katilanlar"]:
                self.katilan.Check(i)
        s.Add(self.katilan, 0, wx.EXPAND | wx.ALL, 8)
        self.ek = etiketli(self, s, "Üye olmayan katılımcılar (isteğe bağlı, ör. Ahmet Yılmaz (veli)):",
                           lambda: wx.TextCtrl(self, value=t.get("ek_katilanlar") or ""), genislik=300)
        s.Add(wx.StaticText(self, label="Her gündem maddesi için görüşülenleri ve alınan kararı yazın. Boş bırakılan "
                                        "maddeler tutanakta noktalı satır olarak çıkar."), 0, wx.ALL, 8)
        self.panel = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
        self.panel.SetScrollRate(0, 20)
        ps = wx.BoxSizer(wx.VERTICAL)
        self.kararlar = []
        onceki = TP.onceki_kararlar_metni(veri, t)
        for i, (g, k) in enumerate(zip(t["gundem"], t["kararlar"])):
            if not k.strip() and g == TP.ONCEKI and onceki:
                k = onceki
            ps.Add(wx.StaticText(self.panel, label="%d. %s:" % (i + 1, g)), 0, wx.LEFT | wx.TOP, 6)
            tc = wx.TextCtrl(self.panel, value=k, style=wx.TE_MULTILINE, size=(-1, 70))
            ps.Add(tc, 0, wx.EXPAND | wx.ALL, 4)
            self.kararlar.append(tc)
        self.panel.SetSizer(ps)
        s.Add(self.panel, 1, wx.EXPAND | wx.ALL, 4)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        b = wx.Button(self, wx.ID_OK, "Kaydet ve Word tutanağını oluştur")
        alt.Add(b, 0, wx.ALL, 3)
        self.sadece = wx.Button(self, wx.ID_SAVE, "Yalnızca kaydet")
        alt.Add(self.sadece, 0, wx.ALL, 3)
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Vazgeç"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, lambda e: self._bitir(wx.ID_OK), id=wx.ID_OK)
        self.Bind(wx.EVT_BUTTON, lambda e: self._bitir(wx.ID_SAVE), id=wx.ID_SAVE)
        self.katilan.SetFocus()

    def _bitir(self, kod):
        if kod == wx.ID_OK and not self.katilan.GetCheckedItems() and self.uyeler:
            return hata(self, "Toplantıya katılan üyeleri işaretleyin.")
        TP.tutanak_kaydet(self.veri, self.t["id"], [self.uyeler[i]["id"] for i in self.katilan.GetCheckedItems()],
                          [tc.GetValue().strip() for tc in self.kararlar], self.ek.GetValue().strip())
        self.EndModal(kod)


class KurulDialog(wx.Dialog):
    """Öğretmenin eklediği kurul: adı, üyelerin görevleri, toplanma dönemleri ve varsayılan gündem."""

    def __init__(self, parent, k=None):
        super().__init__(parent, title="Kurulu düzenle" if k else "Kurul ekle", size=(720, 760),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        k = k or {}
        s = wx.BoxSizer(wx.VERTICAL)
        self.ad = etiketli(self, s, "Kurulun tam adı (tutanakta yazar):",
                           lambda: wx.TextCtrl(self, value=k.get("ad", "")), genislik=380)
        self.kisa = etiketli(self, s, "Kısa adı (listelerde ve dosya adında; boş bırakılabilir):",
                             lambda: wx.TextCtrl(self, value=k.get("kisa", "") if k.get("kisa") != k.get("ad") else ""),
                             genislik=240)
        s.Add(wx.StaticText(self, label="Üyelerin görevleri (her satıra bir görev; başkan en üstte, tutanaktaki imza "
                                        "sırası bu sıradır):"), 0, wx.LEFT | wx.TOP, 8)
        self.gorevler = wx.TextCtrl(self, value="\n".join(g for g in k.get("gorevler", ["Başkan", "Üye"])),
                                    style=wx.TE_MULTILINE, size=(-1, 110))
        s.Add(self.gorevler, 0, wx.EXPAND | wx.ALL, 8)
        s.Add(wx.StaticText(self, label="Yıl içinde hangi dönemlerde toplanır (hiçbirini işaretlemezseniz yalnızca "
                                        "ek toplantı eklersiniz):"), 0, wx.LEFT | wx.TOP, 8)
        self.donemler = wx.CheckListBox(self, choices=["%s (en geç %s)" % (ad, son) for ad, son in
                                                       ((TP.DONEMLER[1], "30 Eylül"), (TP.DONEMLER[2], "Şubat sonu"),
                                                        (TP.DONEMLER[3], "20 Haziran"))], size=(-1, 70))
        for d in k.get("donemler", [1, 2, 3]):
            self.donemler.Check(d - 1)
        s.Add(self.donemler, 0, wx.EXPAND | wx.ALL, 8)
        s.Add(wx.StaticText(self, label="Varsayılan gündem (her satıra bir madde; her toplantıda değiştirilebilir). "
                                        "'Bir önceki toplantıda alınan kararlar' maddesi ilk toplantıda çıkmaz:"),
              0, wx.LEFT | wx.TOP, 8)
        gundem = k.get("gundem", {}).get(2) or [TP.ACILIS, TP.ONCEKI, TP.GENEL_GORUSME, TP.KAPANIS]
        self.gundem = wx.TextCtrl(self, value="\n".join(gundem), style=wx.TE_MULTILINE)
        s.Add(self.gundem, 1, wx.EXPAND | wx.ALL, 8)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.ad.SetFocus()

    @staticmethod
    def _satirlar(tc):
        return [re.sub(r"^\s*\d+\s*[.)-]\s*", "", x).strip() for x in tc.GetValue().splitlines() if x.strip()]

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            return hata(self, "Kurulun adını yazın.")
        if not self._satirlar(self.gundem):
            return hata(self, "En az bir gündem maddesi yazın.")
        e.Skip()

    def degerler(self):
        return (re.sub(r"\s+", " ", self.ad.GetValue()).strip(), re.sub(r"\s+", " ", self.kisa.GetValue()).strip(),
                self._satirlar(self.gorevler) or ["Başkan", "Üye"],
                [i + 1 for i in self.donemler.GetCheckedItems()], self._satirlar(self.gundem))


class ToplantiSayfasi(wx.Panel):
    """RPD Hizmetleri Yürütme Komisyonu, BEP Geliştirme Birimi ve Psikososyal Destek Ekibi toplantıları."""

    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.satirlar = []
        TP.hazirla(self.veri)
        s = wx.BoxSizer(wx.VERTICAL)
        self.ozet = wx.StaticText(self, label="")
        f = self.ozet.GetFont()
        f.SetWeight(wx.FONTWEIGHT_BOLD)
        self.ozet.SetFont(f)
        s.Add(self.ozet, 0, wx.ALL, 8)
        ust = wx.BoxSizer(wx.HORIZONTAL)
        ust.Add(wx.StaticText(self, label="Okulumuzda bulunan kurullar (boşluk tuşuyla işaretleyin):"), 0,
                wx.ALL, 4)
        self.kurullar = wx.CheckListBox(self, size=(420, 100))
        self.kurullar.Bind(wx.EVT_CHECKLISTBOX, self.kurul_degisti)
        ust.Add(self.kurullar, 0, wx.ALL, 4)
        kd = wx.BoxSizer(wx.VERTICAL)
        dugme(self, kd, "Kurul ekle", self.kurul_ekle, "Programda olmayan bir kurul, komisyon ya da ekip")
        dugme(self, kd, "Kurulu düzenle", self.kurul_duzenle, "Yalnızca sizin eklediğiniz kurullar")
        dugme(self, kd, "Kurulu sil", self.kurul_sil, "Yalnızca sizin eklediğiniz kurullar")
        ust.Add(kd, 0, wx.ALL, 2)
        s.Add(ust, 0, wx.LEFT, 4)
        self._kurullari_doldur()
        self.suzgec = etiketli(self, s, "Göster:", lambda: wx.Choice(self, choices=["Bu eğitim yılı", "Bütün yıllar"]))
        self.suzgec.SetSelection(0)
        self.suzgec.Bind(wx.EVT_CHOICE, lambda e: self.yenile())
        self.liste = liste_olustur(self, [("Toplantı", 420), ("Tarih", 190), ("Saat", 60), ("Yer", 160),
                                          ("Durum", 330), ("Yıl", 90)], tekli=True)
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.planla)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "Toplantıyı planla (tarih, saat, yer, gündem)", self.planla, "Enter")
        dugme(self, d, "Üyelere WhatsApp daveti gönder", self.davet)
        dugme(self, d, "Davet metnini kopyala", self.kopyala, "WhatsApp grubuna ya da e-postaya yapıştırmak için")
        dugme(self, d, "Çağrı yazısı oluştur (Word)", self.cagri, "Gündemli, imza tablolu toplantı çağrı yazısı")
        dugme(self, d, "Katılanlar, kararlar ve tutanak", self.tutanak,
              "Toplantıdan sonra; imza tablolu Word tutanağını hazırlar")
        dugme(self, d, "Tutanağı aç", self.tutanak_ac)
        dugme(self, d, "Tamamlandı / tamamlanmadı", self.tamam)
        dugme(self, d, "Kurul üyeleri", self.uyeler)
        dugme(self, d, "Ek toplantı ekle", self.ek_ekle, "Olağanüstü ya da yılda üçten fazla yapılan toplantılar için")
        dugme(self, d, "Ek toplantıyı sil", self.ek_sil)
        dugme(self, d, "Belge klasörünü aç", lambda e: C.dosyayi_ac(TP._klasor()))
        s.Add(d, 0, wx.ALL, 4)
        bilgi = wx.StaticText(self, label="Toplantılar yılda üç kez yapılır: birinci ve ikinci dönemin ilk ayında ve "
                                          "ders yılının son ayında. Program her toplantıyı Yaklaşan İşler'e ekler ve "
                                          "%d gün önceden hatırlatır. Gündemler hazır gelir; isterseniz değiştirin."
                                    % TP.ON_GUN)
        bilgi.Wrap(1000)
        s.Add(bilgi, 0, wx.ALL, 8)
        self.SetSizer(s)
        self.yenile()

    def _kurullari_doldur(self, secili=None):
        TP.hazirla(self.veri)
        acik = TP.acik_kurullar(self.veri)
        self.kurullar.Set([TP.KURULLAR[k]["ad"] + (" (sizin eklediğiniz)" if TP.KURULLAR[k].get("ozel") else "")
                           for k in TP.KURUL_SIRASI])
        for i, k in enumerate(TP.KURUL_SIRASI):
            self.kurullar.Check(i, k in acik)
        if secili in TP.KURUL_SIRASI:
            self.kurullar.SetSelection(TP.KURUL_SIRASI.index(secili))

    def kurul_degisti(self, e):
        TP.kurullari_yaz(self.veri, [TP.KURUL_SIRASI[i] for i in self.kurullar.GetCheckedItems()])
        self._sonra()

    def _secili_kurul(self):
        i = self.kurullar.GetSelection()
        if i == wx.NOT_FOUND:
            t = self._secili(sessiz=True)
            return t["kurul"] if t else None
        return TP.KURUL_SIRASI[i]

    def kurul_ekle(self, e):
        with KurulDialog(self) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            v = d.degerler()
        kod = TP.ozel_kurul_kaydet(self.veri, *v)
        self._kurullari_doldur(kod)
        self._sonra()
        if evet_mi(self, "Kurul eklendi. Şimdi üyelerini girmek ister misiniz?"):
            modal(UyelerDialog(self, self.veri, kod))
            self.yenile()

    def kurul_duzenle(self, e):
        kod = self._secili_kurul()
        if not kod or not TP.KURULLAR[kod].get("ozel"):
            return hata(self, "Kurullar listesinden sizin eklediğiniz bir kurulu seçin. Hazır kurulların gündemini "
                              "her toplantıyı planlarken değiştirebilirsiniz.")
        with KurulDialog(self, TP.KURULLAR[kod]) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            v = d.degerler()
        TP.ozel_kurul_kaydet(self.veri, *v, kod=kod)
        self._kurullari_doldur(kod)
        self._sonra()

    def kurul_sil(self, e):
        kod = self._secili_kurul()
        if not kod or not TP.KURULLAR[kod].get("ozel"):
            return hata(self, "Kurullar listesinden sizin eklediğiniz bir kurulu seçin. Hazır kurullar silinmez; "
                              "okulunuzda yoksa işaretini kaldırın.")
        n = len([t for t in TP.toplantilar(self.veri) if t["kurul"] == kod and (t["tutanak"] or
                                                                                TP.tamam_mi(self.veri, t["id"]))])
        m = "'%s' kurulu, üyeleri ve bütün toplantıları silinsin mi?" % TP.KURULLAR[kod]["ad"]
        if n:
            m += ("\n\nBu kurulun %d tamamlanmış toplantısı var; kayıtları silinir (Word tutanakları klasörde "
                  "kalır). Yalnızca bu yıl toplanmayacaksa silmek yerine işaretini kaldırın." % n)
        if evet_mi(self, m):
            TP.ozel_kurul_sil(self.veri, kod)
            self._kurullari_doldur()
            self._sonra()

    def yenile(self):
        secili = self._secili(sessiz=True)
        TP.takvimi_esitle(self.veri)
        yil = TP.egitim_yili()
        acik = set(TP.acik_kurullar(self.veri))
        hepsi = TP.toplantilar(self.veri, None if self.suzgec.GetSelection() == 1 else yil)
        self.satirlar = [t for t in hepsi if t["kurul"] in acik or TP.tamam_mi(self.veri, t["id"]) or t["tutanak"]]
        durumlar = [TP.durum(self.veri, t) for t in self.satirlar]
        satir_doldur(self.liste, [(TP.toplanti_adi(t), TP.tarih_metni(t["tarih"]) or "-", t["saat"] or "-",
                                   t["yer"] or "-", d[0], TP.yil_metni(t["egitim_yili"]))
                                  for t, d in zip(self.satirlar, durumlar)])
        renk = {"tamam": RENK_TESLIM, "gecikti": RENK_GECIKTI, "yakin": RENK_BEKLIYOR}
        for i, (_, r) in enumerate(durumlar):
            if r in renk:
                self.liste.SetItemBackgroundColour(i, renk[r])
        if not acik:
            self.ozet.SetLabel("Hiçbir kurul işaretli değil. Okulunuzda bulunan kurulları yukarıdan işaretleyin.")
        else:
            bu_yil = [(t, d) for t, d in zip(self.satirlar, durumlar) if t["egitim_yili"] == yil]
            bitti = sum(1 for _, d in bu_yil if d[1] == "tamam")
            bekleyen = sum(1 for _, d in bu_yil if d[1] == "gecikti")
            uyesiz = [TP.KURULLAR[k]["kisa"] for k in TP.KURUL_SIRASI if k in acik and not TP.uyeler(self.veri, k)]
            m = "%s: %d toplantıdan %d tanesi tamamlandı" % (TP.yil_metni(yil), len(bu_yil), bitti)
            if bekleyen:
                m += ", %d toplantı ilgilenmenizi bekliyor" % bekleyen
            m += "."
            if uyesiz:
                m += " Üyeleri girilmemiş: %s ('Kurul üyeleri' düğmesi)." % ", ".join(uyesiz)
            self.ozet.SetLabel(m)
        for i, t in enumerate(self.satirlar):
            if secili and t["id"] == secili["id"]:
                self.liste.Select(i)
                self.liste.Focus(i)

    def secili_yap(self, tid):
        for deneme in range(2):
            for i, t in enumerate(self.satirlar):
                if t["id"] == tid:
                    self.liste.Select(i)
                    self.liste.Focus(i)
                    self.liste.EnsureVisible(i)
                    self.liste.SetFocus()
                    return
            self.suzgec.SetSelection(1)
            self.yenile()
        self.liste.SetFocus()

    def _secili(self, sessiz=False):
        i = self.liste.GetFirstSelected() if hasattr(self, "liste") else -1
        if 0 <= i < len(self.satirlar):
            return TP.toplanti(self.veri, self.satirlar[i]["id"])
        if not sessiz:
            hata(self, "Önce listeden bir toplantı seçin.")
        return None

    def _sonra(self):
        self.yenile()
        self.ana.yaklasan.yenile()
        self.ana.hatirlatma_durumu()

    def _uye_var_mi(self, t):
        if TP.uyeler(self.veri, t["kurul"]):
            return True
        if evet_mi(self, "%s için henüz üye girilmedi. Şimdi üyeleri girmek ister misiniz?" %
                   TP.KURULLAR[t["kurul"]]["ad"]):
            modal(UyelerDialog(self, self.veri, t["kurul"]))
            self.yenile()
        return bool(TP.uyeler(self.veri, t["kurul"]))

    def _planli_mi(self, t):
        if t["tarih"]:
            return True
        if evet_mi(self, "Toplantının tarihi henüz belirlenmedi. Şimdi planlamak ister misiniz?"):
            return self.planla(None, t)
        return False

    def planla(self, e, t=None):
        t = t or self._secili()
        if not t:
            return False
        with ToplantiDialog(self, t) as d:
            if d.ShowModal() != wx.ID_OK:
                return False
            tarih, saat, yer, gundem = d.degerler()
        TP.planla(self.veri, t["id"], tarih, saat, yer, gundem)
        self._sonra()
        self.secili_yap(t["id"])
        return True

    def davet(self, e):
        t = self._secili()
        if not t or not self._planli_mi(t) or not self._uye_var_mi(t):
            return
        t = TP.toplanti(self.veri, t["id"])
        alicilar = TP.davet_alicilari(self.veri, t)
        modal(GonderDialog(self, "Toplantı daveti: %s" % TP.toplanti_adi(t), alicilar, TP.davet_metni(self.veri, t),
                           {"form": TP.toplanti_adi(t)}, [], "Toplantı daveti", None, self.ana))

    def kopyala(self, e):
        t = self._secili()
        if not t or not self._planli_mi(t):
            return
        metin = TP.davet_metni(self.veri, TP.toplanti(self.veri, t["id"]), kisiye=False)
        if panoya(metin):
            mesaj(self, "Davet metni panoya kopyalandı. WhatsApp grubunda ya da e-postada Ctrl+V ile "
                        "yapıştırabilirsiniz.\n\n" + metin)
        else:
            modal(MetinDialog(self, "Davet metni", metin))

    def cagri(self, e):
        t = self._secili()
        if not t or not self._planli_mi(t) or not self._uye_var_mi(t):
            return
        try:
            yol = TP.cagri_olustur(self.veri, t["id"])
        except OSError as h:
            return hata(self, "Çağrı yazısı kaydedilemedi (dosya açık olabilir): %s" % h)
        self.ana.durum("Çağrı yazısı oluşturuldu: %s" % yol)
        C.dosyayi_ac(yol)

    def tutanak(self, e):
        t = self._secili()
        if not t or not self._uye_var_mi(t):
            return
        if not t["tarih"]:
            if not evet_mi(self, "Toplantının tarihi girilmemiş. Önce tarih, saat ve yeri girmek ister misiniz?"):
                return
            if not self.planla(None, t):
                return
        t = TP.toplanti(self.veri, t["id"])
        d = TutanakDialog(self, self.veri, t)
        try:
            sonuc = d.ShowModal()
        finally:
            d.Destroy()
        if sonuc == wx.ID_OK:
            try:
                yol = TP.tutanak_olustur(self.veri, t["id"])
            except OSError as h:
                return hata(self, "Tutanak kaydedilemedi (dosya Word'de açık olabilir): %s" % h)
            if not TP.tamam_mi(self.veri, t["id"]) and evet_mi(
                    self, "Tutanak oluşturuldu. Toplantı tamamlandı olarak işaretlensin mi? (Hatırlatmalar durur.)"):
                TP.tamamla(self.veri, t["id"], True)
            C.dosyayi_ac(yol)
        if sonuc in (wx.ID_OK, wx.ID_SAVE):
            self._sonra()
            self.secili_yap(t["id"])

    def tutanak_ac(self, e):
        t = self._secili()
        if not t:
            return
        if t["tutanak"] and os.path.exists(t["tutanak"]):
            C.dosyayi_ac(t["tutanak"])
        else:
            hata(self, "Bu toplantının tutanağı henüz oluşturulmadı. 'Katılanlar, kararlar ve tutanak' düğmesini "
                       "kullanın.")

    def tamam(self, e):
        t = self._secili()
        if t:
            TP.tamamla(self.veri, t["id"], not TP.tamam_mi(self.veri, t["id"]))
            self._sonra()
            self.secili_yap(t["id"])

    def uyeler(self, e):
        t = self._secili(sessiz=True)
        modal(UyelerDialog(self, self.veri, t["kurul"] if t else "rpd"))
        self.yenile()

    def ek_ekle(self, e):
        acik = TP.acik_kurullar(self.veri)
        if not acik:
            return hata(self, "Önce okulunuzda bulunan kurulları işaretleyin.")
        with wx.SingleChoiceDialog(self, "Ek toplantı hangi kurulun?", "Ek toplantı",
                                   [TP.KURULLAR[k]["ad"] for k in acik]) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            kurul = acik[d.GetSelection()]
        tid = TP.ek_toplanti(self.veri, kurul, datetime.date.today().isoformat())
        if not self.planla(None, TP.toplanti(self.veri, tid)):
            TP.toplanti_sil(self.veri, tid)
        self._sonra()
        self.secili_yap(tid)

    def ek_sil(self, e):
        t = self._secili()
        if not t:
            return
        if t["donem"]:
            return hata(self, "Yılın üç olağan toplantısı silinemez. Okulunuzda bu kurul yoksa yukarıdaki "
                              "işaretini kaldırın.")
        if evet_mi(self, "%s (%s) silinsin mi?" % (TP.toplanti_adi(t), TP.kisa_tarih(t["tarih"]))):
            TP.toplanti_sil(self.veri, t["id"])
            self._sonra()


# ================================================================
# RANDEVULAR (rehberlik servisi görüşmeleri)
# ================================================================
class OkulOgrenciDialog(wx.Dialog):
    def __init__(self, parent, o=None):
        super().__init__(parent, title="Öğrenciyi düzenle" if (o or {}).get("id") else "Öğrenci ekle")
        o = o or {}
        s = wx.BoxSizer(wx.VERTICAL)
        self.alanlar = {}
        for a, etiket, gen in (("ad", "Adı soyadı:", 280), ("ogrenci_no", "Okul numarası:", 100),
                               ("sinif", "Sınıfı / şubesi (ör. 5/A):", 100), ("veli_adi", "Veli adı soyadı:", 280),
                               ("veli_tel", "Veli telefonu:", 160), ("ogrenci_tel", "Öğrenci telefonu (varsa):", 160)):
            self.alanlar[a] = etiketli(self, s, etiket, lambda a=a: wx.TextCtrl(self, value=o.get(a, "") or ""),
                                       genislik=gen)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.alanlar["ad"].SetFocus()

    def tamam(self, e):
        if not self.alanlar["ad"].GetValue().strip():
            return hata(self, "Öğrencinin adını soyadını yazın.")
        for a in ("veli_tel", "ogrenci_tel"):
            v = self.alanlar[a].GetValue().strip()
            if v and not C.numara_temizle(v):
                self.alanlar[a].SetFocus()
                return hata(self, "Telefon numarası hatalı görünüyor: %s" % v)
        e.Skip()

    def degerler(self):
        return {a: re.sub(r"\s+", " ", t.GetValue()).strip() for a, t in self.alanlar.items()}


class SinifSecimi:
    """'Sınıf' açılır kutusu: Bütün sınıflar + listedeki sınıflar (öğrenci sayılarıyla)."""

    def __init__(self, choice):
        self.c = choice
        self.degerler = [None]

    def doldur(self, ogrenciler, secili=None):
        onceki = self.secili() if secili is None else secili
        liste = RD.siniflar(ogrenciler)
        self.degerler = [None] + [k for k, _ in liste]
        self.c.Set(["Bütün sınıflar (%d öğrenci)" % len(ogrenciler)] +
                   ["%s (%d öğrenci)" % (k, n) for k, n in liste])
        i = self.degerler.index(onceki) if onceki in self.degerler else 0
        self.c.SetSelection(i)

    def secili(self):
        i = self.c.GetSelection() if self.c.GetCount() else 0
        return self.degerler[i] if 0 <= i < len(self.degerler) else None

    def sec(self, sinif):
        k = (sinif or "").strip() or RD.SINIFSIZ
        if k in self.degerler:
            self.c.SetSelection(self.degerler.index(k))


class OgrenciListesiDialog(wx.Dialog):
    """Randevu verilecek öğrenciler (okulun bütün öğrencileri olabilir), veli bilgileriyle."""

    def __init__(self, parent, veri, ana=None):
        super().__init__(parent, title="Öğrenci listesi", size=(860, 600), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.veri = veri
        self.ana = ana
        s = wx.BoxSizer(wx.VERTICAL)
        self.ozet = wx.StaticText(self, label="")
        s.Add(self.ozet, 0, wx.ALL, 8)
        self.sinif_kutu = etiketli(self, s, "Sınıf:", lambda: wx.Choice(self), genislik=220)
        self.sinif = SinifSecimi(self.sinif_kutu)
        self.sinif_kutu.Bind(wx.EVT_CHOICE, lambda e: self.yenile(sinif_yenile=False))
        self.ara = etiketli(self, s, "Ara (ad ya da numara; sınıf seçilmediyse sınıf da):", lambda: wx.TextCtrl(self),
                            genislik=260)
        self.ara.Bind(wx.EVT_TEXT, lambda e: self.yenile(sinif_yenile=False))
        self.liste = liste_olustur(self, [("Adı soyadı", 200), ("No", 60), ("Sınıf", 60), ("Veli", 180),
                                          ("Veli telefonu", 130), ("Öğrenci telefonu", 130)])
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.duzenle)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "Excel'den yükle", self.yukle, "e-Okul ya da okulun öğrenci listesi; veli adı ve telefonu "
                                                       "sütunları varsa onlar da alınır")
        dugme(self, d, "Örnek Excel", self.ornek)
        dugme(self, d, "Ekle", self.ekle)
        dugme(self, d, "Düzenle", self.duzenle, "Enter")
        dugme(self, d, "Sil", self.sil)
        s.Add(d, 0, wx.ALL, 4)
        st = wx.StaticText(self, label="Kişisel veriler: öğrenci ve veli bilgileri yalnızca bu bilgisayarda ve "
                                       "yedeklerinizde saklanır. Okuldan ayrılan öğrencileri silin.")
        st.Wrap(820)
        s.Add(st, 0, wx.ALL, 8)
        s.Add(wx.Button(self, wx.ID_CANCEL, "Kapat"), 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        self.SetSizer(s)
        self.yenile()
        self.sinif_kutu.SetFocus()

    def yenile(self, sinif_yenile=True):
        hepsi = RD.okul_ogrencileri(self.veri)
        if sinif_yenile:
            self.sinif.doldur(hepsi)
        self.satirlar = RD.ogrenci_suz(hepsi, self.sinif.secili(), self.ara.GetValue())
        satir_doldur(self.liste, [(o["ad"], o["ogrenci_no"], o["sinif"], o["veli_adi"] or "-",
                                   C.numara_goster(o["veli_tel"]) if o["veli_tel"] else "-",
                                   C.numara_goster(o["ogrenci_tel"]) if o["ogrenci_tel"] else "-")
                                  for o in self.satirlar])
        telsiz = sum(1 for o in hepsi if not C.numara_temizle(o["veli_tel"]))
        sinif = self.sinif.secili()
        self.ozet.SetLabel(("%d öğrenci%s%s." % (len(hepsi), ("; %d öğrencinin veli telefonu yok" % telsiz) if telsiz else "",
                                                 ("; %s sınıfında %d öğrenci gösteriliyor" % (sinif, len(self.satirlar)))
                                                 if sinif else ""))
                           if hepsi else "Liste boş. Okulunuzun öğrenci listesini Excel'den yükleyin ya da öğrenci ekleyin.")

    def _secili(self):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden öğrenci seçin.")
        return [self.satirlar[i] for i in idx]

    def yukle(self, e):
        with wx.FileDialog(self, "Öğrenci listesini seçin (Excel)", wildcard="Excel (*.xlsx;*.xls)|*.xlsx;*.xls|"
                                                                           "Bütün dosyalar (*.*)|*.*",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            yol = fd.GetPath()
        try:
            gelenler = RD.ogrenci_listesini_oku(yol)
        except OZ.ListeOkunamadi as ex:
            return hata(self, str(ex))
        except Exception as ex:
            C.log_yaz("Öğrenci listesi okunamadı: %s\n%s" % (yol, traceback.format_exc()), "HATA")
            return hata(self, "Liste okunurken sorun çıktı: %s" % ex)
        telli = sum(1 for o in gelenler if C.numara_temizle(o["veli_tel"]))
        if not evet_mi(self, "Listede %d öğrenci var; %d öğrencinin veli telefonu var. Programa aktarılsın mı?\n\n"
                             "Aynı öğrenci ikinci kez eklenmez; bilgisi güncellenir." % (len(gelenler), telli)):
            return
        eklenen, guncellenen = RD.ogrenci_listesini_aktar(self.veri, gelenler)
        self.yenile()
        mesaj(self, "%d öğrenci eklendi, %d öğrencinin bilgisi güncellendi." % (eklenen, guncellenen))

    def ornek(self, e):
        with wx.FileDialog(self, "Örnek Excel'i kaydet", defaultFile="Örnek Öğrenci ve Veli Listesi.xlsx",
                           wildcard="Excel (*.xlsx)|*.xlsx", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            RD.ornek_excel(fd.GetPath())
            C.dosyayi_ac(fd.GetPath())

    def ekle(self, e):
        sinif = self.sinif.secili()
        with OkulOgrenciDialog(self, {"sinif": sinif} if sinif and sinif != RD.SINIFSIZ else None) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            RD.ogrenci_kaydet(self.veri, d.degerler())
        self.yenile()

    def duzenle(self, e):
        secili = self._secili()
        if not secili:
            return
        o = secili[0]
        with OkulOgrenciDialog(self, o) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            RD.ogrenci_kaydet(self.veri, d.degerler(), o["id"])
        self.yenile()

    def sil(self, e):
        secili = self._secili()
        if secili and evet_mi(self, "%d öğrenci listeden silinsin mi? Randevu kayıtları silinmez." % len(secili)):
            for o in secili:
                RD.ogrenci_sil(self.veri, o["id"])
            self.yenile()


class RandevuDialog(wx.Dialog):
    """Yeni randevu ya da düzenleme: kiminle (öğrenci, veli, öğretmen, diğer), ne zaman, nerede, konu."""

    def __init__(self, parent, veri, r=None, tarih=None):
        super().__init__(parent, title="Randevuyu düzenle" if r else "Yeni randevu", size=(720, 820),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.veri = veri
        self.r = r or {}
        s = wx.BoxSizer(wx.VERTICAL)
        self.tur = wx.RadioBox(self, label="Kiminle görüşülecek", choices=[ad for _, ad in RD.TURLER],
                               majorDimension=4, style=wx.RA_SPECIFY_COLS)
        kodlar = [k for k, _ in RD.TURLER]
        self.tur.SetSelection(kodlar.index(self.r.get("tur", "ogrenci")))
        self.tur.Bind(wx.EVT_RADIOBOX, lambda e: self._tur_degisti())
        s.Add(self.tur, 0, wx.EXPAND | wx.ALL, 8)
        # öğrenci seçimi (öğrenci ve veli randevusu)
        self.sinif_etiket = wx.StaticText(self, label="Sınıf:")
        s.Add(self.sinif_etiket, 0, wx.LEFT | wx.TOP, 8)
        self.sinif_kutu = wx.Choice(self)
        self.sinif = SinifSecimi(self.sinif_kutu)
        self.sinif_kutu.Bind(wx.EVT_CHOICE, lambda e: self._ogrenci_suz())
        s.Add(self.sinif_kutu, 0, wx.LEFT | wx.RIGHT, 8)
        self.ogr_etiket = wx.StaticText(self, label="Öğrenci ara (ad ya da numara; sınıf seçilmediyse sınıf da):")
        s.Add(self.ogr_etiket, 0, wx.LEFT | wx.TOP, 8)
        self.ara = wx.TextCtrl(self)
        self.ara.Bind(wx.EVT_TEXT, lambda e: self._ogrenci_suz())
        s.Add(self.ara, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self.ogr_liste_etiket = wx.StaticText(self, label="Öğrenci:")
        s.Add(self.ogr_liste_etiket, 0, wx.LEFT | wx.TOP, 8)
        self.ogrenci = wx.ListBox(self, size=(-1, 140))
        self.ogrenci.Bind(wx.EVT_LISTBOX, lambda e: self._ogrenci_secildi())
        s.Add(self.ogrenci, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        od = wx.BoxSizer(wx.HORIZONTAL)
        self.yeni_ogr = dugme(self, od, "Listede yok: yeni öğrenci ekle", self._yeni_ogrenci)
        s.Add(od, 0, wx.LEFT, 4)
        # öğretmen seçimi
        self.ogt_etiket = wx.StaticText(self, label="Öğretmen:")
        s.Add(self.ogt_etiket, 0, wx.LEFT | wx.TOP, 8)
        self.ogretmenler = self.veri.ogretmenler()
        self.ogretmen = wx.Choice(self, choices=["%s%s" % (o["ad_soyad"], (" (%s)" % o["gorev"]) if o["gorev"] else "")
                                                 for o in self.ogretmenler])
        self.ogretmen.Bind(wx.EVT_CHOICE, lambda e: self._ogretmen_secildi())
        s.Add(self.ogretmen, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self.kisi = etiketli(self, s, "Görüşülecek kişinin adı soyadı:",
                             lambda: wx.TextCtrl(self, value=self.r.get("kisi_adi", "") or ""), genislik=300)
        self.tel = etiketli(self, s, "Telefonu (WhatsApp bildirimi için):",
                            lambda: wx.TextCtrl(self, value=self.r.get("telefon", "") or ""), genislik=180)
        self.tarih = etiketli(self, s, "Gün (yanında o günkü randevu sayısı yazar):",
                              lambda: GunSecimi(self, self.veri, self.r.get("tarih") or tarih, self.r.get("id")),
                              genislik=340)
        self.saat = etiketli(self, s, "Saat (listeden seçin ya da yazın; dolu saatlerde kiminle olduğu yazar):",
                             lambda: SaatSecimi(self, self.veri, self.r.get("saat", ""), self.r.get("id")), genislik=340)
        self.saat.doldur(_tarih_deger(self.tarih))
        self.tarih.Bind(wx.EVT_CHOICE, lambda e: self.saat.doldur(_tarih_deger(self.tarih)))
        self.sure = etiketli(self, s, "Süre (dakika):", lambda: wx.SpinCtrl(self, min=10, max=240,
                                                                            initial=int(self.r.get("sure") or
                                                                                        RD.VARSAYILAN_SURE)))
        self.yer = etiketli(self, s, "Yer:", lambda: wx.TextCtrl(self, value=self.r.get("yer") or RD.VARSAYILAN_YER),
                            genislik=260)
        self.konu = etiketli(self, s, "Konu:", lambda: wx.ComboBox(self, value=self.r.get("konu", "") or "",
                                                                   choices=RD.KONULAR), genislik=300)
        self.notlar = etiketli(self, s, "Not (yalnızca sizde kalır, mesaja yazılmaz):",
                               lambda: wx.TextCtrl(self, value=self.r.get("notlar", "") or "", style=wx.TE_MULTILINE,
                                                   size=(-1, 70)), genislik=300)
        self.bildir = wx.CheckBox(self, label="Kaydedince randevu bilgisini WhatsApp ile gönder")
        self.bildir.SetValue(not self.r.get("id"))
        s.Add(self.bildir, 0, wx.ALL, 8)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.tum_ogrenciler = RD.okul_ogrencileri(self.veri)
        self.gorunen = []
        self.sinif.doldur(self.tum_ogrenciler)
        if self.r.get("ogrenci_id"):
            o = RD.okul_ogrencisi(self.veri, self.r["ogrenci_id"])
            if o:
                self.sinif.sec(o["sinif"])
        self._ogrenci_suz(secili=self.r.get("ogrenci_id"))
        if self.r.get("ogretmen_id"):
            for i, o in enumerate(self.ogretmenler):
                if o["id"] == self.r["ogretmen_id"]:
                    self.ogretmen.SetSelection(i)
        self._tur_degisti(ilk=True)
        if not self.r.get("konu"):
            self.konu.SetValue({"ogrenci": "Bireysel görüşme", "veli": "Veli görüşmesi",
                                "ogretmen": "Öğretmen görüşmesi"}.get(self._tur_kod(), ""))
        self.tur.SetFocus()

    def _tur_kod(self):
        return RD.TURLER[self.tur.GetSelection()][0]

    def _tur_degisti(self, ilk=False):
        tur = self._tur_kod()
        ogr = tur in ("ogrenci", "veli")
        for c in (self.sinif_etiket, self.sinif_kutu, self.ogr_etiket, self.ara, self.ogr_liste_etiket, self.ogrenci,
                  self.yeni_ogr):
            c.Show(ogr)
        for c in (self.ogt_etiket, self.ogretmen):
            c.Show(tur == "ogretmen")
        self.kisi.Enable(tur in ("veli", "diger"))
        self.tel.Enable(tur in ("veli", "diger"))
        if not ilk:
            hazir = {"ogrenci": "Bireysel görüşme", "veli": "Veli görüşmesi", "ogretmen": "Öğretmen görüşmesi"}
            if self.konu.GetValue() in list(hazir.values()) + [""]:
                self.konu.SetValue(hazir.get(tur, ""))
            self._ogrenci_secildi()
            self._ogretmen_secildi()
        self.Layout()

    def _ogrenci_suz(self, secili=None):
        sinif = self.sinif.secili()
        self.gorunen = RD.ogrenci_suz(self.tum_ogrenciler, sinif, self.ara.GetValue())[:400]
        if sinif:  # sınıf seçiliyse ad ve numara yeter
            self.ogrenci.Set(["%s%s" % (o["ad"], (", no %s" % o["ogrenci_no"]) if o["ogrenci_no"] else "")
                              for o in self.gorunen])
        else:
            self.ogrenci.Set(["%s - %s%s" % (o["ad"], o["sinif"] or "sınıfı yok",
                                             (", no %s" % o["ogrenci_no"]) if o["ogrenci_no"] else "")
                              for o in self.gorunen])
        for i, o in enumerate(self.gorunen):
            if o["id"] == secili:
                self.ogrenci.SetSelection(i)
        if self.ogrenci.GetSelection() == wx.NOT_FOUND and len(self.gorunen) == 1:
            self.ogrenci.SetSelection(0)
            self._ogrenci_secildi()

    def _secili_ogrenci(self):
        i = self.ogrenci.GetSelection()
        return self.gorunen[i] if i != wx.NOT_FOUND and i < len(self.gorunen) else None

    def _ogrenci_secildi(self):
        o = self._secili_ogrenci()
        tur = self._tur_kod()
        if not o:
            return
        if tur == "ogrenci":
            self.kisi.SetValue(o["ad"])
            self.tel.SetValue(o["veli_tel"] or "")
        elif tur == "veli":
            self.kisi.SetValue(o["veli_adi"] or "")
            self.tel.SetValue(o["veli_tel"] or "")

    def _ogretmen_secildi(self):
        if self._tur_kod() != "ogretmen":
            return
        i = self.ogretmen.GetSelection()
        if i != wx.NOT_FOUND:
            o = self.ogretmenler[i]
            self.kisi.SetValue(o["ad_soyad"])
            self.tel.SetValue(o["telefon"] or "")

    def _yeni_ogrenci(self, e):
        sinif = self.sinif.secili()
        with OkulOgrenciDialog(self, {"sinif": sinif} if sinif and sinif != RD.SINIFSIZ else None) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            oid = RD.ogrenci_kaydet(self.veri, d.degerler())
        self.tum_ogrenciler = RD.okul_ogrencileri(self.veri)
        self.ara.ChangeValue("")
        self.sinif.doldur(self.tum_ogrenciler)
        o = RD.okul_ogrencisi(self.veri, oid)
        if o:
            self.sinif.sec(o["sinif"])
        self._ogrenci_suz(secili=oid)
        self._ogrenci_secildi()

    def tamam(self, e):
        tur = self._tur_kod()
        if tur in ("ogrenci", "veli") and not self._secili_ogrenci():
            self.ogrenci.SetFocus()
            return hata(self, "Listeden öğrenciyi seçin. Listede yoksa 'Listede yok: yeni öğrenci ekle' düğmesini "
                              "kullanın.")
        if tur == "ogretmen" and self.ogretmen.GetSelection() == wx.NOT_FOUND:
            return hata(self, "Öğretmeni seçin. Öğretmenler Okul Bilgileri sayfasından eklenir.")
        if tur == "diger" and not self.kisi.GetValue().strip():
            return hata(self, "Görüşülecek kişinin adını yazın.")
        if not _tarih_deger(self.tarih):
            return hata(self, "Tarihi seçin.")
        if not self.saat.saat():
            self.saat.SetFocus()
            return hata(self, "Saati listeden seçin ya da 10:40 biçiminde yazın.")
        tel = self.tel.GetValue().strip()
        if tel and not C.numara_temizle(tel):
            return hata(self, "Telefon numarası hatalı görünüyor: %s" % tel)
        d = self.degerler()
        cak = RD.cakisanlar(self.veri, d["tarih"], d["saat"], d["sure"], self.r.get("id"))
        if cak and not evet_mi(self, "Bu saatte başka randevu var:\n%s\n\nYine de kaydedilsin mi?" % "\n".join(
                "- %s %s" % (r["saat"], RD.kisi_metni(r)) for r in cak)):
            return
        if d["tarih"] < datetime.date.today().isoformat() and not self.r and not evet_mi(
                self, "Seçtiğiniz tarih geçmişte. Yapılmış bir görüşmeyi mi kaydediyorsunuz?"):
            return
        e.Skip()

    def degerler(self):
        tur = self._tur_kod()
        o = self._secili_ogrenci() if tur in ("ogrenci", "veli") else None
        ogt = self.ogretmenler[self.ogretmen.GetSelection()] if tur == "ogretmen" and \
            self.ogretmen.GetSelection() != wx.NOT_FOUND else None
        return {"tur": tur, "ogrenci_id": o["id"] if o else None, "ogretmen_id": ogt["id"] if ogt else None,
                "kisi_adi": self.kisi.GetValue().strip(), "telefon": self.tel.GetValue().strip(),
                "tarih": _tarih_deger(self.tarih), "saat": self.saat.saat(),
                "sure": self.sure.GetValue(), "yer": self.yer.GetValue().strip() or RD.VARSAYILAN_YER,
                "konu": self.konu.GetValue().strip(), "notlar": self.notlar.GetValue().strip()}


class ErteleDialog(wx.Dialog):
    def __init__(self, parent, r):
        super().__init__(parent, title="Randevuyu ertele")
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label="%s - şu anki tarih: %s saat %s" % (RD.kisi_metni(r), RD.tarih_metni(r["tarih"]),
                                                                            r["saat"] or "-")), 0, wx.ALL, 8)
        yarin = max(datetime.date.today(), datetime.date.fromisoformat(r["tarih"])) + datetime.timedelta(days=1)
        while yarin.weekday() >= 5:
            yarin += datetime.timedelta(days=1)
        self.tarih = etiketli(self, s, "Yeni gün (yanında o günkü randevu sayısı yazar):",
                              lambda: GunSecimi(self, parent.veri, yarin.isoformat(), r["id"]), genislik=340)
        self.saat = etiketli(self, s, "Yeni saat (listeden seçin ya da yazın):",
                             lambda: SaatSecimi(self, parent.veri, r["saat"] or "", r["id"]), genislik=340)
        self.saat.doldur(_tarih_deger(self.tarih))
        self.tarih.Bind(wx.EVT_CHOICE, lambda e: self.saat.doldur(_tarih_deger(self.tarih)))
        self.neden = etiketli(self, s, "Erteleme nedeni (isteğe bağlı; yalnızca sizde kalır):",
                              lambda: wx.TextCtrl(self), genislik=260)
        self.bildir = wx.CheckBox(self, label="Yeni tarihi ilgili kişilere WhatsApp ile bildir")
        self.bildir.SetValue(True)
        s.Add(self.bildir, 0, wx.ALL, 8)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.tarih.SetFocus()

    def tamam(self, e):
        if not _tarih_deger(self.tarih):
            return hata(self, "Yeni tarihi seçin.")
        if not self.saat.saat():
            self.saat.SetFocus()
            return hata(self, "Saati listeden seçin ya da 10:40 biçiminde yazın.")
        e.Skip()

    def degerler(self):
        return (_tarih_deger(self.tarih), self.saat.saat(), self.neden.GetValue().strip(),
                self.bildir.GetValue())


class RandevuSayfasi(wx.Panel):
    SUZGECLER = ["Bugün", "Bu hafta", "Yaklaşan (planlı)", "Durumu işaretlenmeyen ve e-Rehberlik'e işlenmeyen",
                 "Geçmiş", "Hepsi"]

    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.satirlar = []
        RD.hazirla(self.veri)
        s = wx.BoxSizer(wx.VERTICAL)
        self.ozet = wx.StaticText(self, label="")
        f = self.ozet.GetFont()
        f.SetWeight(wx.FONTWEIGHT_BOLD)
        self.ozet.SetFont(f)
        s.Add(self.ozet, 0, wx.ALL, 8)
        self.suzgec = etiketli(self, s, "Göster:", lambda: wx.Choice(self, choices=self.SUZGECLER))
        self.suzgec.SetSelection(2)
        self.suzgec.Bind(wx.EVT_CHOICE, lambda e: self.yenile())
        self.liste = liste_olustur(self, [("Tarih", 190), ("Saat", 55), ("Kişi", 300), ("Kiminle", 75),
                                          ("Konu", 180), ("Durum", 90), ("WhatsApp", 220), ("e-Rehberlik", 90),
                                          ("Yer", 140)])
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.duzenle)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "Yeni randevu", self.yeni)
        dugme(self, d, "Düzenle", self.duzenle, "Enter")
        dugme(self, d, "WhatsApp ile bildir", self.bildir,
              "Veliye, öğrenciye, sınıf öğretmenine ya da görüşülecek kişiye randevu bilgisi")
        dugme(self, d, "Yarınki randevuları hatırlat", self.yarin,
              "Yarın randevusu olanlara WhatsApp hatırlatması")
        dugme(self, d, "Bugün gelmedi: yeniden hatırlat", self.simdi_hatirlat,
              "Randevu günü kişi gelmediyse WhatsApp ile yeniden hatırlatır (öğrenci için sınıf öğretmenine de)")
        dugme(self, d, "Görüşme yapıldı", lambda e: self.durum("Yapıldı"))
        dugme(self, d, "Gelmedi", lambda e: self.durum("Gelmedi"))
        dugme(self, d, "Ertele", self.ertele, "Yeni tarih ve saat verir; isterseniz kişilere WhatsApp ile bildirir")
        dugme(self, d, "İptal et", self.iptal, "Randevuyu iptal eder; isterseniz kişilere WhatsApp ile bildirir")
        dugme(self, d, "e-Rehberlik'e işlendi", self.islendi)
        dugme(self, d, "Gelmedi: yeni randevu ver", self.yeniden,
              "Seçili randevunun kişisiyle yeni tarih için randevu açar")
        dugme(self, d, "Sil", self.sil)
        dugme(self, d, "Öğrenci listesi", lambda e: (modal(OgrenciListesiDialog(self, self.veri, self.ana)),
                                                    self.yenile()))
        dugme(self, d, "Excel'e aktar", self.aktar, "Görüşme kayıtları (randevu defteri)")
        s.Add(d, 0, wx.ALL, 4)
        self.takip = wx.CheckBox(self, label="Yapılan görüşmeleri e-Rehberlik'e işleyene kadar hatırlat")
        self.takip.SetValue(RD.erehberlik_takibi(self.veri))
        self.takip.Bind(wx.EVT_CHECKBOX, self.takip_degisti)
        s.Add(self.takip, 0, wx.ALL, 6)
        st = wx.StaticText(self, label="Randevular bir gün önce ve randevu günü hatırlatılır. " + RD.KVKK_BILGI)
        st.Wrap(1000)
        s.Add(st, 0, wx.ALL, 8)
        self.SetSizer(s)
        self.yenile()

    def takip_degisti(self, e):
        self.veri.ayar_yaz("ran_erehberlik", "1" if self.takip.GetValue() else "0")
        self._sonra()

    def _aralik(self):
        bugun = datetime.date.today()
        i = self.suzgec.GetSelection()
        if i == 0:
            return bugun.isoformat(), bugun.isoformat()
        if i == 1:
            bas = bugun - datetime.timedelta(days=bugun.weekday())
            return bas.isoformat(), (bas + datetime.timedelta(days=6)).isoformat()
        if i == 2:
            return bugun.isoformat(), None
        if i == 4:
            return None, (bugun - datetime.timedelta(days=1)).isoformat()
        return None, None

    def yenile(self):
        secili = self._secili(sessiz=True)
        bas, bit = self._aralik()
        liste = RD.randevular(self.veri, bas, bit)
        i = self.suzgec.GetSelection()
        bugun = datetime.date.today().isoformat()
        if i == 2:
            liste = [r for r in liste if r["durum"] == "Planlandı"]
        elif i == 3:
            liste = [r for r in liste if (r["durum"] == "Planlandı" and r["tarih"] < bugun)
                     or (r["durum"] == "Yapıldı" and not r["erehberlik"])]
        elif i == 4:
            liste = list(reversed(liste))
        self.satirlar = liste
        satir_doldur(self.liste, [(RD.tarih_metni(r["tarih"]), r["saat"], RD.kisi_metni(r), RD.TUR_ADI.get(r["tur"], ""),
                                   r["konu"] or "-", r["durum"],
                                   ("Gönderildi %s" % C.okunur_tarih(r["bildirim"]) if r["bildirim"] else "Gönderilmedi")
                                   + ("; hatırlatıldı %s" % C.okunur_tarih(r["hatirlatma"]) if r["hatirlatma"] else ""),
                                   ("İşlendi" if r["erehberlik"] else "İşlenmedi") if r["durum"] == "Yapıldı" else "-",
                                   r["yer"] or "-") for r in liste])
        for j, r in enumerate(liste):
            if r["durum"] == "Yapıldı":
                self.liste.SetItemBackgroundColour(j, RENK_TESLIM if r["erehberlik"] else RENK_BEKLIYOR)
            elif r["durum"] == "Planlandı" and r["tarih"] < bugun:
                self.liste.SetItemBackgroundColour(j, RENK_GECIKTI)
            elif r["durum"] == "Planlandı" and r["tarih"] == bugun:
                self.liste.SetItemBackgroundColour(j, RENK_BEKLIYOR)
        tum = RD.randevular(self.veri)
        bugunku = [r for r in tum if r["tarih"] == bugun and r["durum"] == "Planlandı"]
        isaretsiz = sum(1 for r in tum if r["durum"] == "Planlandı" and r["tarih"] < bugun)
        islenmemis = sum(1 for r in tum if r["durum"] == "Yapıldı" and not r["erehberlik"])
        m = "Bugün %d randevu var%s." % (len(bugunku), (": " + ", ".join("%s %s" % (r["saat"], RD.kisi_metni(r))
                                                                        for r in bugunku[:4])) if bugunku else "")
        if isaretsiz:
            m += " Durumu işaretlenmeyen %d geçmiş randevu var." % isaretsiz
        if islenmemis and RD.erehberlik_takibi(self.veri):
            m += " e-Rehberlik'e işlenmemiş %d görüşme var." % islenmemis
        if not RD.okul_ogrencileri(self.veri):
            m += " Öğrenci listesi boş: 'Öğrenci listesi' düğmesinden yükleyin."
        self.ozet.SetLabel(m)
        for j, r in enumerate(self.satirlar):
            if secili and r["id"] == secili["id"]:
                self.liste.Select(j)
                self.liste.Focus(j)

    def secili_yap(self, rid):
        for deneme in range(2):
            for j, r in enumerate(self.satirlar):
                if r["id"] == rid:
                    self.liste.Select(j)
                    self.liste.Focus(j)
                    self.liste.EnsureVisible(j)
                    self.liste.SetFocus()
                    return
            self.suzgec.SetSelection(5)
            self.yenile()
        self.liste.SetFocus()

    def _secili(self, sessiz=False):
        idx = secili_indeksler(self.liste) if hasattr(self, "liste") else []
        if not idx:
            if not sessiz:
                hata(self, "Önce listeden randevu seçin.")
            return None
        return self.satirlar[idx[0]] if idx[0] < len(self.satirlar) else None

    def _secililer(self):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden randevu seçin.")
        return [self.satirlar[i] for i in idx]

    def _sonra(self, rid=None):
        self.yenile()
        self.ana.yaklasan.yenile()
        self.ana.hatirlatma_durumu()
        if rid:
            self.secili_yap(rid)

    def _kaydet_dialog(self, r=None, tarih=None, varsayilan=None):
        d = RandevuDialog(self, self.veri, r or varsayilan, tarih)
        if varsayilan and not r:
            d.SetTitle("Yeni randevu")
        try:
            if d.ShowModal() != wx.ID_OK:
                return None
            bilgi, bildir = d.degerler(), d.bildir.GetValue()
        finally:
            d.Destroy()
        rid = RD.randevu_kaydet(self.veri, bilgi, r["id"] if r else None)
        self._sonra(rid)
        if bildir:
            self._bildir(RD.randevu(self.veri, rid))
        return rid

    def yeni(self, e):
        self._kaydet_dialog()

    def duzenle(self, e):
        r = self._secili()
        if r:
            self._kaydet_dialog(r)

    def yeniden(self, e):
        r = self._secili()
        if not r:
            return
        if r["durum"] == "Planlandı" and r["tarih"] < datetime.date.today().isoformat():
            RD.durum_yaz(self.veri, r["id"], "Gelmedi")
        kopya = {k: r[k] for k in ("tur", "ogrenci_id", "ogretmen_id", "kisi_adi", "telefon", "sure", "yer", "konu")}
        self._kaydet_dialog(varsayilan=kopya)

    def _bildir(self, r, hatirlatma=False):
        alicilar = RD.bildirim_alicilari(self.veri, r, hatirlatma)
        if not any(C.numara_temizle(a["telefon"]) for a in alicilar):
            return hata(self, "Bu randevu için kayıtlı telefon yok. Öğrenci listesinde veli telefonunu ya da "
                              "randevuda kişinin telefonunu yazın.")
        self._gonder(alicilar, "Randevu %s: %s" % ("hatırlatması" if hatirlatma else "bilgisi", RD.kisi_metni(r)),
                     "hatirlatma" if hatirlatma else "bildirim")

    def _gonder(self, alicilar, baslik, alan):
        d = GonderDialog(self, baslik, alicilar, alicilar[0]["mesaj"], {"form": "Randevu"}, [],
                         "Randevu " + ("hatırlatması" if alan == "hatirlatma" else "bilgisi"), None, self.ana)
        try:
            d.ShowModal()
            sonuclar = list(d.sonuclar)
        finally:
            d.Destroy()
        for a, kayit in sonuclar:
            if kayit.get("sonuc") in ("BAŞARILI", "DOĞRULANAMADI", "KISMİ"):
                RD.bildirim_yaz(self.veri, a["randevu_id"], alan)
        self._sonra()

    def bildir(self, e):
        r = self._secili()
        if r:
            self._bildir(r)

    def ertele(self, e):
        r = self._secili()
        if not r:
            return
        if r["durum"] not in ("Planlandı", "Gelmedi"):
            return hata(self, "Bu randevunun durumu '%s'; yalnızca planlı randevular ertelenir." % r["durum"])
        with ErteleDialog(self, r) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            tarih, saat, neden, bildir = d.degerler()
        cak = RD.cakisanlar(self.veri, tarih, saat, r["sure"], r["id"])
        if cak and not evet_mi(self, "Bu saatte başka randevu var:\n%s\n\nYine de ertelensin mi?" % "\n".join(
                "- %s %s" % (x["saat"], RD.kisi_metni(x)) for x in cak)):
            return
        eski = RD.ertele(self.veri, r["id"], tarih, saat, neden)
        self._sonra(r["id"])
        if bildir:
            alicilar = RD.degisiklik_alicilari(self.veri, RD.randevu(self.veri, r["id"]), "ertele", eski)
            if any(C.numara_temizle(a["telefon"]) for a in alicilar):
                self._gonder(alicilar, "Erteleme bildirimi: %s" % RD.kisi_metni(r), "bildirim")
            else:
                hata(self, "Randevu ertelendi, ancak kayıtlı telefon olmadığı için bildirim gönderilemedi.")

    def iptal(self, e):
        r = self._secili()
        if not r:
            return
        if r["durum"] != "Planlandı":
            return hata(self, "Bu randevunun durumu '%s'; yalnızca planlı randevular iptal edilir." % r["durum"])
        with wx.TextEntryDialog(self, "%s %s randevusu iptal edilecek.\nİptal nedeni (isteğe bağlı; yalnızca sizde "
                                      "kalır, mesaja yazılmaz):" % (RD.tarih_metni(r["tarih"]), RD.kisi_metni(r)),
                                "Randevuyu iptal et") as d:
            if d.ShowModal() != wx.ID_OK:
                return
            neden = d.GetValue().strip()
        notlar = ((r["notlar"] + "\n") if r["notlar"] else "") + "İptal edildi %s%s" % (
            datetime.date.today().strftime("%d.%m.%Y"), (" (%s)" % neden) if neden else "")
        RD.durum_yaz(self.veri, r["id"], "İptal", notlar)
        self._sonra(r["id"])
        if r["tarih"] >= datetime.date.today().isoformat() and evet_mi(
                self, "Randevu iptal edildi. İlgili kişilere WhatsApp ile iptal bilgisi gönderilsin mi?"):
            alicilar = RD.degisiklik_alicilari(self.veri, r, "iptal")
            if any(C.numara_temizle(a["telefon"]) for a in alicilar):
                self._gonder(alicilar, "İptal bildirimi: %s" % RD.kisi_metni(r), "bildirim")
            else:
                hata(self, "Kayıtlı telefon olmadığı için iptal bildirimi gönderilemedi.")

    def simdi_hatirlat(self, e):
        r = self._secili()
        if not r:
            return
        if r["durum"] != "Planlandı":
            return hata(self, "Bu randevunun durumu '%s'. Yeniden hatırlatma yalnızca planlı randevular için yapılır."
                              % r["durum"])
        if r["tarih"] != datetime.date.today().isoformat() and not evet_mi(
                self, "Bu randevu bugün değil (%s). Yine de 'bugün bekliyoruz' hatırlatması gönderilsin mi?"
                      % RD.tarih_metni(r["tarih"])):
            return
        alicilar = RD.bildirim_alicilari(self.veri, r, hatirlatma="bugun")
        if not any(C.numara_temizle(a["telefon"]) for a in alicilar):
            return hata(self, "Bu randevu için kayıtlı telefon yok.")
        self._gonder(alicilar, "Yeniden hatırlatma: %s" % RD.kisi_metni(r), "hatirlatma")

    def yarin(self, e):
        yarin = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        liste = [r for r in RD.randevular(self.veri, yarin, yarin) if r["durum"] == "Planlandı"]
        if not liste:
            return mesaj(self, "Yarın planlanmış randevu yok.")
        alicilar = []
        for r in liste:
            alicilar += [a for a in RD.bildirim_alicilari(self.veri, r, hatirlatma=True)
                         ]
        if not any(C.numara_temizle(a["telefon"]) for a in alicilar):
            return hata(self, "Yarınki randevular için kayıtlı telefon yok.")
        self._gonder(alicilar, "Yarınki randevuların hatırlatması (%d randevu)" % len(liste), "hatirlatma")

    def durum(self, durum):
        secili = self._secililer()
        if not secili:
            return
        for r in secili:
            notlar = None
            if durum == "Yapıldı" and len(secili) == 1:
                with wx.TextEntryDialog(self, "Görüşme notu (isteğe bağlı; yalnızca sizde kalır):", "Görüşme yapıldı",
                                        r["notlar"] or "", style=wx.OK | wx.CANCEL | wx.TE_MULTILINE) as d:
                    if d.ShowModal() != wx.ID_OK:
                        return
                    notlar = d.GetValue().strip()
            RD.durum_yaz(self.veri, r["id"], durum, notlar)
        self._sonra(secili[0]["id"])
        if durum == "Gelmedi" and len(secili) == 1 and evet_mi(self, "Bu kişiye yeni randevu vermek ister misiniz?"):
            self.yeniden(None)

    def islendi(self, e):
        secili = self._secililer()
        if not secili:
            return
        yapilan = [r for r in secili if r["durum"] == "Yapıldı"]
        if not yapilan:
            return hata(self, "Yalnızca yapılan görüşmeler e-Rehberlik'e işlenir. Önce 'Görüşme yapıldı' işaretleyin.")
        for r in yapilan:
            RD.erehberlik_yaz(self.veri, r["id"], not r["erehberlik"])
        self._sonra(yapilan[0]["id"])

    def sil(self, e):
        secili = self._secililer()
        if secili and evet_mi(self, "%d randevu silinsin mi?" % len(secili)):
            for r in secili:
                RD.randevu_sil(self.veri, r["id"])
            self._sonra()

    def aktar(self, e):
        liste = RD.randevular(self.veri)
        if not liste:
            return mesaj(self, "Henüz randevu yok.")
        yol = os.path.join(self.veri.yollar.ciktilar, C.dosya_adi_temizle(
            "Rehberlik Servisi Randevu Defteri %s.xlsx" % datetime.date.today().strftime("%d.%m.%Y")))
        try:
            RD.excele_aktar(self.veri, liste, yol)
        except PermissionError:
            return hata(self, "Dosya Excel'de açık. Kapatıp yeniden deneyin.")
        C.dosyayi_ac(yol)


# ================================================================
# RAM OKUL REHBERLİK SERVİSİ ZİYARET FORMU (S.İ.6.b)
# ================================================================
class ZiyaretFormuDialog(wx.Dialog):
    """Formu sekme sekme doldurma. 'Programdan doldur' önerileri getirir; öğretmen değiştirebilir."""

    def __init__(self, parent, ana, fid):
        super().__init__(parent, title="RAM okul ziyaret formu (%s)" % ZY.FORM_KODU, size=(900, 760),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
        self.ana = ana
        self.veri = ana.veri
        self.fid = fid
        r = ZY.form(self.veri, fid)
        a = r["alanlar"]
        self.tek_oneri, self.liste_oneri = ZY.oneriler(self.veri)
        s = wx.BoxSizer(wx.VERTICAL)
        bilgi = wx.StaticText(self, label="Bu form RAM'ın okulunuzdaki rehberlik servisi ziyaretinde kullanılır. Ziyaretten "
                                          "önce ya da ziyaret sırasında doldurun. 'Programdan doldur' okul bilgilerini, "
                                          "komisyon ve plan durumunu programdaki kayıtlardan getirir; her cevabı "
                                          "değiştirebilirsiniz. Bilgiler kaydedilir, gelecek yıl hazır gelir.")
        bilgi.Wrap(860)
        s.Add(bilgi, 0, wx.ALL, 8)
        nb = wx.Notebook(self)
        self.k = {}  # alan -> kontrol
        # --- 1. sekme: ziyaret ve okul
        p1 = self._sayfa(nb, "Ziyaret ve okul")
        ps = p1.GetSizer()
        self.tarih = self._etiketli(p1, ps, "Ziyaret tarihi (ileri tarihse Yaklaşan İşler'e hatırlatma eklenir):",
                                    lambda: _tarih_ctrl(p1, r["tarih"]))
        self.ziyaret_eden = self._etiketli(p1, ps, "Ziyaret eden RAM rehber öğretmeni (biliniyorsa):",
                                           lambda: wx.TextCtrl(p1, value=r["ziyaret_eden"] or ""), 300)
        for alan, etiket, gen in (("okul_adi", "Okul adı:", 380), ("sube_sayisi", "Toplam sınıf şube sayısı:", 80),
                                  ("ogrenci_sayisi", "Öğrenci sayısı:", 80),
                                  ("norm", "Rehberlik öğretmeninin normu:", 80),
                                  ("mevcut", "Rehberlik öğretmeninin mevcudu:", 80),
                                  ("ogretmen_sayisi", "Öğretmen sayısı:", 80)):
            self.k[alan] = self._etiketli(p1, ps, etiket, lambda: wx.TextCtrl(p1, value=str(a.get(alan) or "")), gen)
        # --- 2. sekme: rehber öğretmenler
        p2 = self._sayfa(nb, "Rehber öğretmenler")
        ps = p2.GetSizer()
        self.rehber = []
        rehberler = (list(a["rehberler"]) + [{}, {}, {}])[:3]
        for i, x in enumerate(rehberler):
            ps.Add(wx.StaticText(p2, label="%d. rehber öğretmen" % (i + 1)), 0, wx.LEFT | wx.TOP, 8)
            satir = {}
            for alan, etiket in ZY.REHBER_ALANLARI:
                if alan == "kadro":
                    satir[alan] = self._etiketli(p2, ps, "%d. öğretmen - %s:" % (i + 1, etiket.lower()),
                                                 lambda: wx.ComboBox(p2, value=x.get(alan, ""),
                                                                     choices=ZY.KADRO_SECENEKLERI), 200)
                else:
                    satir[alan] = self._etiketli(p2, ps, "%d. öğretmen - %s:" % (i + 1, etiket.lower()),
                                                 lambda: wx.TextCtrl(p2, value=x.get(alan, "")), 320)
            self.rehber.append(satir)
        # --- 3. sekme: rehberlik servisi (evet/hayır)
        p3 = self._sayfa(nb, "Rehberlik servisi")
        ps = p3.GetSizer()
        self.eh = {}
        for alan, soru in ZY.EH_SORULARI:
            rb = wx.RadioBox(p3, label=soru, choices=["Boş", "Evet", "Hayır"], majorDimension=3, style=wx.RA_SPECIFY_COLS)
            rb.SetSelection({"Evet": 1, "Hayır": 2}.get(a.get(alan), 0))
            ps.Add(rb, 0, wx.EXPAND | wx.ALL, 6)
            self.eh[alan] = rb
            if alan in self.tek_oneri and self.tek_oneri[alan][1]:
                st = wx.StaticText(p3, label="Program: " + self.tek_oneri[alan][1])
                st.Wrap(820)
                ps.Add(st, 0, wx.LEFT | wx.BOTTOM, 10)
            if alan == "donanim":
                self.k["donanim_eksik"] = self._etiketli(p3, ps, "Donanım yeterli değilse eksikler:",
                                                         lambda: wx.TextCtrl(p3, value=a.get("donanim_eksik", "")), 500)
                self.k["ihtiyac_test"] = self._etiketli(
                    p3, ps, "Rehberlik servisinde ihtiyaç duyduğunuz test, anket, envanter ve standart formlar:",
                    lambda: wx.TextCtrl(p3, value=a.get("ihtiyac_test", ""), style=wx.TE_MULTILINE, size=(-1, 60)), 500)
            if alan == "uygulanabiliyor":
                self.k["uygulanabiliyor_neden"] = self._etiketli(
                    p3, ps, "Uygulanamıyorsa nedenleri:",
                    lambda: wx.TextCtrl(p3, value=a.get("uygulanabiliyor_neden", ""), style=wx.TE_MULTILINE,
                                        size=(-1, 60)), 500)
        # --- 4. sekme: sorunlar, çalışmalar, beklentiler
        p4 = self._sayfa(nb, "Sorunlar ve beklentiler")
        ps = p4.GetSizer()
        self.liste = {}
        for alan, soru in ZY.LISTE_SORULARI:
            ps.Add(wx.StaticText(p4, label=soru), 0, wx.LEFT | wx.TOP, 8)
            degerler = (list(a.get(alan) or []) + ["", "", ""])[:3]
            kutular = []
            for i in range(3):
                kutular.append(self._etiketli(p4, ps, "%s %d. madde:" % (soru.split(" nelerdir")[0], i + 1),
                                              lambda i=i: wx.TextCtrl(p4, value=degerler[i]), 600))
            self.liste[alan] = kutular
            if self.liste_oneri.get(alan):
                dugme(p4, ps, "Programın önerilerinden seç", lambda e, alan=alan: self._oneri_sec(alan),
                      "%d öneri: randevu konuları, RİBA hedefleri, tamamlanan plan çalışmaları"
                      % len(self.liste_oneri[alan]))
        s.Add(nb, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "Programdan doldur", self.programdan, "Okul bilgileri, komisyon, plan ve uygulama durumu")
        dugme(self, d, "Kaydet", lambda e: self.kaydet(mesajli=True))
        dugme(self, d, "Word belgesi oluştur", self.word, "Formun düzeninde; imza yerleri boş")
        dugme(self, d, "RAM'a e-postayla gönder", self.gonder, "Word belgesi ve RAM programı için veri dosyası")
        d.Add(wx.Button(self, wx.ID_CANCEL, "Kapat"), 0, wx.ALL, 3)
        s.Add(d, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.kapat, id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, self.kapat)
        self.tarih.SetFocus()

    def _sayfa(self, nb, ad):
        p = wx.ScrolledWindow(nb, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
        p.SetScrollRate(0, 20)
        p.SetSizer(wx.BoxSizer(wx.VERTICAL))
        nb.AddPage(p, ad)
        return p

    @staticmethod
    def _etiketli(p, s, etiket, yap, gen=None):
        s.Add(wx.StaticText(p, label=etiket), 0, wx.LEFT | wx.TOP, 6)
        c = yap()
        if gen:
            c.SetMinSize((gen, -1))
        s.Add(c, 0, wx.LEFT | wx.RIGHT, 6)
        return c

    def degerler(self):
        a = ZY.bos_alanlar()
        for alan, c in self.k.items():
            a[alan] = c.GetValue().strip()
        a["rehberler"] = [{k: c.GetValue().strip() for k, c in satir.items()} for satir in self.rehber]
        a["rehberler"] = [x for x in a["rehberler"] if any(x.values())]
        for alan, rb in self.eh.items():
            a[alan] = ["", "Evet", "Hayır"][rb.GetSelection()]
        for alan, kutular in self.liste.items():
            a[alan] = [c.GetValue().strip() for c in kutular]
        return a

    def kaydet(self, mesajli=False):
        ZY.kaydet(self.veri, self.fid, self.degerler(), _tarih_deger(self.tarih), self.ziyaret_eden.GetValue().strip())
        self.ana.yaklasan.yenile()
        if mesajli:
            self.ana.durum("Ziyaret formu kaydedildi.")
            mesaj(self, "Form kaydedildi.")

    def kapat(self, e):
        self.kaydet()
        self.EndModal(wx.ID_CANCEL) if self.IsModal() else self.Destroy()

    def programdan(self, e):
        bilgi = ZY.okul_bilgileri(self.veri)
        degisen = []
        for alan, deger in bilgi.items():
            if deger and self.k[alan].GetValue().strip() != deger:
                self.k[alan].SetValue(deger)
                degisen.append(alan)
        for alan, (deger, _) in self.tek_oneri.items():
            if alan in self.eh and deger:
                self.eh[alan].SetSelection({"Evet": 1, "Hayır": 2}[deger])
                degisen.append(alan)
        neden = self.tek_oneri.get("uygulanabiliyor_neden")
        if neden and not self.k["uygulanabiliyor_neden"].GetValue().strip() and \
                self.eh["uygulanabiliyor"].GetSelection() == 2:
            self.k["uygulanabiliyor_neden"].SetValue(neden[1])
        mesaj(self, ("Programdan %d bilgi dolduruldu: okul bilgileri%s. Diğer sekmelerdeki cevapları kontrol edin."
                     % (len(degisen), ", komisyon, plan ve uygulama durumu" if self.tek_oneri else ""))
              if degisen else "Programdaki bilgiler formdakilerle aynı; değişen bir şey yok.")

    def _oneri_sec(self, alan):
        oneriler = self.liste_oneri.get(alan) or []
        with wx.MultiChoiceDialog(self, "En fazla 3 madde işaretleyin; seçilenler boş maddelere yazılır:",
                                  "Programın önerileri", oneriler) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            secilen = [oneriler[i] for i in d.GetSelections()]
        kutular = self.liste[alan]
        for metin in secilen:
            bos = next((c for c in kutular if not c.GetValue().strip()), None)
            if not bos:
                break
            bos.SetValue(re.sub(r"\s*\((bu yıl \d+ görüşme|RİBA özel hedefi)\)$", "", metin))
        kutular[0].SetFocus()

    def word(self, e=None, ac=True):
        self.kaydet()
        docx, js = ZY.dosya_adlari(self.veri, self.fid)
        try:
            ZY.word_olustur(self.veri, self.fid, docx)
            ZY.veri_dosyasi(self.veri, self.fid, js)
        except OSError as ex:
            hata(self, "Dosya kaydedilemedi (Word'de açık olabilir): %s" % ex)
            return None
        if ac:
            C.dosyayi_ac(docx)
        return docx, js

    def gonder(self, e):
        dosyalar = self.word(ac=False)
        if not dosyalar:
            return
        okul = self.k["okul_adi"].GetValue().strip() or "Okul"
        govde = ("Merhaba,\n\n%s Okul Rehberlik Servisi Ziyaret Formu (%s) ektedir. Ekteki .json dosyası formun "
                 "bilgilerini RAM'ın programına aktarmak içindir.\n\n%s\n%s Rehber Öğretmeni"
                 % (okul, ZY.FORM_KODU, self.veri.ayar("rehber_adi") or "", okul))
        eposta_ile_gonder(self, self.ana, list(dosyalar), "%s - Okul Rehberlik Servisi Ziyaret Formu" % okul, govde,
                          ram_secili=True)


def ziyaret_formu_ac(parent, ana):
    """Bu eğitim yılının formunu açar; yoksa yenisini (geçen yılın bilgileriyle) oluşturur."""
    veri = ana.veri
    yil = TP.egitim_yili()
    liste = [f for f in ZY.formlar(veri) if f["egitim_yili"] == yil]
    if liste:
        fid = liste[0]["id"]
        if True:
            secenekler = ["Bu yılın formunu aç (%s)" % (TP.kisa_tarih(liste[0]["tarih"]) or "tarihsiz"),
                          "Yeni ziyaret için yeni form oluştur"]
            with wx.SingleChoiceDialog(parent, "Bu eğitim yılı için kayıtlı ziyaret formu var.", "RAM ziyaret formu",
                                       secenekler) as d:
                if d.ShowModal() != wx.ID_OK:
                    return
                if d.GetSelection() == 1:
                    fid = ZY.yeni_form(veri)
    else:
        fid = ZY.yeni_form(veri)
    d = ZiyaretFormuDialog(parent, ana, fid)
    try:
        d.ShowModal()
    finally:
        d.Destroy()
    ana.yaklasan.yenile()


class YaklasanSayfasi(wx.Panel):
    """Takvimdeki işler (RAM'in gönderdikleri, yıllık plandan gelenler ve öğretmenin ekledikleri) ile açık işlerin
    son tarihleri."""
    YAKIN_GUN = 14
    SUZGECLER = ["Bekleyen bütün işler", "Önümüzdeki 30 gün ve tarihi geçenler", "Yalnızca tarihi geçenler",
                 "Şubelerden istenebilecek işler", "Tamamlananlar dahil hepsi"]
    KAYNAK_ADI = {"Plan": "Yıllık plan", "Kullanıcı": "Kendi kaydım", "Özel eğitim": "RAM randevusu",
                  "Toplantı": "Toplantı", "Randevu": "Randevu"}

    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.satirlar = []
        s = wx.BoxSizer(wx.VERTICAL)
        self.ozet = wx.StaticText(self, label="")
        f = self.ozet.GetFont()
        f.SetWeight(wx.FONTWEIGHT_BOLD)
        self.ozet.SetFont(f)
        s.Add(self.ozet, 0, wx.ALL, 8)
        self.suzgec = etiketli(self, s, "Göster:", lambda: wx.Choice(self, choices=self.SUZGECLER))
        self.suzgec.SetSelection(0)
        self.suzgec.Bind(wx.EVT_CHOICE, lambda e: self.yenile())
        self.liste = liste_olustur(self, [("İş", 330), ("Tarih", 150), ("Kalan", 110), ("Durum", 250),
                                          ("Kaynak", 90)], tekli=True)
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.takip_baslat(None))
        self.liste.Bind(wx.EVT_LIST_ITEM_SELECTED, self.secildi)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        self.aciklama = wx.StaticText(self, label="")
        s.Add(self.aciklama, 0, wx.ALL, 8)
        d = wx.WrapSizer()
        self.takip_b = dugme(self, d, "Bu iş için takip başlat", self.takip_baslat,
                             "Şubelerden istenecek bir işse İş Takibi'nde yeni iş açar (Enter)")
        dugme(self, d, "Tamamlandı / tamamlanmadı", self.tamam, "Takvim kaydını tamamlandı olarak işaretler")
        dugme(self, d, "Takvime iş ekle", self.ekle)
        dugme(self, d, "Yıllık planı kontrol et", lambda e: plan_kontrol_et(self, self.ana),
              "Planın eksiklerini ve hatalarını gösterir; takvime aktarmaz")
        dugme(self, d, "Yıllık planı yükle", lambda e: plan_yukle(self, self.ana),
              "e-Rehberlik'ten indirilen ya da Yıllık Çerçeve Plan şablonuyla hazırlanan Excel planı takvime aktarır")
        self.duzenle_b = dugme(self, d, "Düzenle", self.duzenle)
        self.sil_b = dugme(self, d, "Takvimden kaldır", self.sil)
        s.Add(d, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.yenile()

    def yenile(self):
        secili = self._secili(sessiz=True)
        tumu = C.yaklasan_isler(self.veri)
        self.satirlar = [r for r in tumu if self._suzgecten_gecer(r)]
        satir_doldur(self.liste, [(r["ad"], C.okunur_tarih(r["tarih"], saatli=False),
                                   "" if r["tamam"] else C.kalan_metni(r["kalan_gun"]), self._durum_metni(r),
                                   self.KAYNAK_ADI.get(r["kaynak"], r["kaynak"]))
                                  for r in self.satirlar])
        for i, r in enumerate(self.satirlar):
            if r["tamam"]:
                self.liste.SetItemBackgroundColour(i, RENK_TESLIM)
            elif r["kalan_gun"] < 0:
                self.liste.SetItemBackgroundColour(i, RENK_GECIKTI)
            elif r["kalan_gun"] <= self.YAKIN_GUN:
                self.liste.SetItemBackgroundColour(i, RENK_BEKLIYOR)
        acik = [r for r in tumu if not r["tamam"]]
        gecen = sum(1 for r in acik if r["kalan_gun"] < 0)
        yakin = sum(1 for r in acik if 0 <= r["kalan_gun"] <= self.YAKIN_GUN)
        if not acik:
            self.ozet.SetLabel("Bekleyen iş yok. 'Takvime iş ekle' ile yıl içindeki işlerinizi ekleyebilirsiniz.")
        else:
            self.ozet.SetLabel("%d iş bekliyor: %d tanesinin tarihi geçti, %d tanesi önümüzdeki %d gün içinde."
                               % (len(acik), gecen, yakin, self.YAKIN_GUN))
        for i, r in enumerate(self.satirlar):
            if secili and (r["tur"], r["id"]) == (secili["tur"], secili["id"]):
                self.liste.Select(i)
                self.liste.Focus(i)
        self.secildi(None)

    def _suzgecten_gecer(self, r):
        i = self.suzgec.GetSelection()
        if i == 4:
            return True
        if r["tamam"]:
            return False
        if i == 1:
            return r["kalan_gun"] <= 30
        if i == 2:
            return r["kalan_gun"] < 0
        if i == 3:
            return bool(r.get("oneri")) and not r["toplama_id"]
        return True

    @staticmethod
    def _durum_metni(r):
        if r["durum"]:
            return r["durum"]
        if r.get("oneri"):
            return "Şubelerden istenebilir (%s)" % r["oneri"].lower()
        return ""

    def secili_yap(self, tur, kid):
        """Hatırlatmadan gelince ilgili satırı seçer (süzgeç gerekirse 'hepsi' yapılır)."""
        for deneme in range(2):
            for i, r in enumerate(self.satirlar):
                if (r["tur"], r["id"]) == (tur, kid):
                    self.liste.Select(i)
                    self.liste.Focus(i)
                    self.liste.EnsureVisible(i)
                    self.liste.SetFocus()
                    self.secildi(None)
                    return
            self.suzgec.SetSelection(4)
            self.yenile()

    def ozet_metni(self):
        """Açılışta durum çubuğuna yazılır."""
        return self.ozet.GetLabel()

    def _secili(self, sessiz=False):
        i = self.liste.GetFirstSelected() if hasattr(self, "liste") else -1
        if 0 <= i < len(self.satirlar):
            return self.satirlar[i]
        if not sessiz:
            hata(self, "Önce listeden bir iş seçin.")
        return None

    def secildi(self, e):
        r = self._secili(sessiz=True)
        takvim = bool(r and r["tur"] == "takvim")
        self.duzenle_b.Enable(takvim)
        self.duzenle_b.SetLabel("Düzenle / tarihi değiştir")
        self.sil_b.Enable(takvim)
        if r and r["kaynak"] == OZ.KAYNAK:
            self.takip_b.SetLabel("Öğrenciye git")
        elif r and r["kaynak"] == TP.KAYNAK:
            self.takip_b.SetLabel("Toplantıya git")
        elif r and r["kaynak"] == RD.KAYNAK:
            self.takip_b.SetLabel("Randevuya git")
        else:
            self.takip_b.SetLabel("İşe git" if (r and r["toplama_id"]) else "Bu iş için takip başlat")
        metin = (r["aciklama"] if r else "") or ""
        self.aciklama.SetLabel(("Açıklama: " + metin) if metin else "")
        self.aciklama.Wrap(900)
        self.Layout()
        if e is not None:
            e.Skip()

    def takip_baslat(self, e):
        r = self._secili()
        if not r:
            return
        if r["kaynak"] == OZ.KAYNAK:
            self.ana.ogrenciye_git(r["id"])
            return
        if r["kaynak"] == TP.KAYNAK:
            self.ana.toplantiya_git(r["id"])
            return
        if r["kaynak"] == RD.KAYNAK:
            self.ana.randevuya_git(r["id"])
            return
        if (r.get("anahtar") or "").startswith("ziy|"):
            ziyaret_formu_ac(self, self.ana)
            return
        if r["toplama_id"] and self.veri.toplama(r["toplama_id"]):
            self.ana.ise_git(r["toplama_id"])
            return
        tarih = datetime.date.fromisoformat(r["tarih"])
        if tarih < datetime.date.today():
            tarih = datetime.date.today() + datetime.timedelta(days=7)
        subeler = PL.subeleri_esle(r.get("siniflar"), self.veri.subeler_sirali())
        tid = self.ana.toplama.yeni_is(r["ad"], tarih, "", r["id"] if r["tur"] == "takvim" else None,
                                       tur=r.get("oneri") or None, sube_idleri=subeler)
        if tid:
            self.yenile()
            self.ana.ise_git(tid)

    def tamam(self, e):
        r = self._secili()
        if not r:
            return
        if r["tur"] != "takvim":
            return mesaj(self, "Bu satır İş Takibi'ndeki bir iş. Bütün şubeler tamamlayınca kendiliğinden "
                               "listeden çıkar. İşi açmak için 'İşe git' düğmesine basın.")
        self.veri.takvim_tamam(r["id"], not r["tamam"])
        self.yenile()

    def ekle(self, e):
        with TakvimDialog(self) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            ad, tarih, aciklama = d.degerler()
        self.veri.takvim_kaydet(ad, tarih, aciklama)
        self.yenile()

    def duzenle(self, e):
        r = self._secili()
        if not r or r["tur"] != "takvim":
            return
        if r["kaynak"] == TP.KAYNAK:
            return self.ana.toplantiya_git(r["id"], planla=True)
        if r["kaynak"] == RD.KAYNAK:
            return self.ana.randevuya_git(r["id"], duzenle=True)
        k = self.veri.takvim_kaydi(r["id"])
        with TakvimDialog(self, k) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            ad, tarih, aciklama = d.degerler()
            kaynaga_don = d.kaynaga_don and k.get("ram_tarihi") == tarih
        self.veri.takvim_kaydet(ad, tarih, aciklama, kid=r["id"])
        if kaynaga_don:
            self.veri.calistir("UPDATE takvim SET elle=0 WHERE id=?", (r["id"],))
            C.ram_takvimini_uygula(self.veri)
        self.yenile()

    def sil(self, e):
        r = self._secili()
        if not r or r["tur"] != "takvim":
            return
        if r["kaynak"] == RD.KAYNAK:
            return mesaj(self, "Randevular Randevular sayfasından yönetilir: randevuyu orada iptal edebilir ya da "
                               "silebilirsiniz.")
        if r["kaynak"] == TP.KAYNAK:
            return mesaj(self, "Kurul toplantıları Toplantılar sayfasından yönetilir. Okulunuzda bu kurul yoksa "
                               "Toplantılar sayfasında kurulun işaretini kaldırın; toplantı yapıldıysa "
                               "'Tamamlandı' işaretleyin.")
        if evet_mi(self, "'%s' takvimden kaldırılsın mı?" % r["ad"]):
            self.veri.takvim_sil(r["id"])
            self.yenile()


# ================================================================
# İŞ TAKİBİ SAYFASI
# ================================================================
class YeniToplamaDialog(wx.Dialog):
    """Yeni iş: form toplama, plan/rapor toplama, etkinlik uygulama takibi ya da başka bir iş."""
    BOS_IS = "(Hazır iş seçmeden kendim yazacağım)"
    FORMSUZ = "(Form yok - yalnızca mesajla istenecek)"

    def __init__(self, parent, formlar, subeler, ad="", tarih=None, aciklama="", tur=None, sube_idleri=None):
        super().__init__(parent, title="Yeni iş", size=(600, 720),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.formlar = formlar
        self.subeler = subeler
        self.turler = list(C.IS_TURLERI)
        s = wx.BoxSizer(wx.VERTICAL)
        self.hazir = etiketli(self, s, "Hazır iş:", lambda: wx.Choice(
            self, choices=[self.BOS_IS] + [h[0] for h in C.HAZIR_ISLER]))
        self.hazir.Bind(wx.EVT_CHOICE, self.hazir_secildi)
        self.tur = etiketli(self, s, "İşin türü:", lambda: wx.Choice(self, choices=self.turler))
        self.tur.Bind(wx.EVT_CHOICE, self.tur_secildi)
        self.tur_bilgi = wx.StaticText(self, label="")
        s.Add(self.tur_bilgi, 0, wx.LEFT | wx.RIGHT, 12)
        self.form = etiketli(self, s, "Form (isteğe bağlı):", lambda: wx.Choice(self, choices=[self.FORMSUZ] + [
            ("%s %s" % (f["kod"], f["ad"])).strip() for f in formlar]))
        self.form.Bind(wx.EVT_CHOICE, self.form_secildi)
        self.ad = etiketli(self, s, "İşin adı:", lambda: wx.TextCtrl(self), genislik=360)
        self.tarih = etiketli(self, s, "Son tarih:", lambda: wx.adv.DatePickerCtrl(
            self, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY))
        if tarih:
            self.tarih.SetValue(wx.DateTime.FromDMY(tarih.day, tarih.month - 1, tarih.year))
        else:
            self.tarih.SetValue(wx.DateTime.Now().Add(wx.DateSpan(days=7)))
        self.aciklama = etiketli(self, s, "Mesaja eklenecek açıklama (isteğe bağlı):",
                                 lambda: wx.TextCtrl(self, style=wx.TE_MULTILINE, size=(-1, 60)), genislik=360)
        self.aciklama.SetValue(aciklama)
        s.Add(wx.StaticText(self, label="İşin istendiği şubeler:"), 0, wx.LEFT | wx.TOP, 8)
        self.liste = wx.CheckListBox(self, choices=["%s - %s" % (x["ad"], x.get("ogretmen") or "öğretmen seçilmedi")
                                                    for x in subeler])
        for i in range(len(subeler)):
            self.liste.Check(i)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        dugme(self, d, "Tümünü işaretle", lambda e: [self.liste.Check(i, True) for i in range(len(subeler))])
        dugme(self, d, "Hiçbirini işaretleme", lambda e: [self.liste.Check(i, False) for i in range(len(subeler))])
        s.Add(d, 0, wx.LEFT, 4)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.hazir.SetSelection(0)
        self.tur.SetSelection(0)
        self.form.SetSelection(0)
        self.tur_secildi(None)
        if ad:
            self.ad.SetValue(ad)
            self._ada_gore_hazir_sec(ad)
        if tur in self.turler:
            self.tur.SetSelection(self.turler.index(tur))
            self.tur_secildi(None)
            if self.form.GetSelection() <= 0:
                fi = self._koda_gore_form(ad)
                if fi >= 0:
                    self.form.SetSelection(fi + 1)
        if sube_idleri:
            for i, x in enumerate(subeler):
                self.liste.Check(i, x["id"] in sube_idleri)
        self.hazir.SetFocus()

    def _koda_gore_form(self, ad):
        """'S.İ.4.a.1 - Sınıf Risk Haritası' gibi plan adlarındaki form koduyla kütüphanedeki formu bulur."""
        m = re.search(r"([BS])\s*\.\s*([A-ZÇĞİÖŞÜ]{1,2})\s*\.\s*(?:([A-ZÇĞİÖŞÜ])\s*\.\s*)?(\d+)\s*\.\s*([abc])",
                      ad or "", re.I)
        if not m:
            return -1
        kod = ".".join(x for x in m.groups() if x).upper()
        kod = kod[:-1] + kod[-1].lower()
        adaylar = [i for i, f in enumerate(self.formlar) if C.katla(f.get("kod") or "") == C.katla(kod)]
        for i in adaylar:  # risk haritasında programın veri girişli formu öncelikli
            if self.formlar[i].get("veri_turu") == "risk_program":
                return i
        if C.katla(kod) == C.katla("S.İ.4.a"):
            for i, f in enumerate(self.formlar):
                if f.get("veri_turu") == "risk_program":
                    return i
        return adaylar[0] if adaylar else -1

    def _ada_gore_hazir_sec(self, ad):
        """Takvimden gelen işin adı hazır işlerden birine benziyorsa türünü ve formunu seçer (ad korunur)."""
        k = C.katla(ad)
        for i, h in enumerate(C.HAZIR_ISLER):
            if C.katla(h[0]) in k:
                self.hazir.SetSelection(i + 1)
                self.hazir_secildi(None, ad_yaz=False)
                return

    def _form_bul(self, aranan):
        if not aranan:
            return -1
        for i, f in enumerate(self.formlar):
            if f.get("veri_turu") == aranan or C.katla(aranan) in C.katla(f["ad"]):
                return i
        return -1

    def hazir_secildi(self, e, ad_yaz=True):
        i = self.hazir.GetSelection()
        if i <= 0:
            return
        ad, tur, form, _ = C.HAZIR_ISLER[i - 1]
        self.tur.SetSelection(self.turler.index(tur))
        self.tur_secildi(None)
        fi = self._form_bul(form)
        self.form.SetSelection(fi + 1)
        if ad_yaz:
            self.ad.SetValue("%s %s" % (ad, C.egitim_yili()))

    def tur_secildi(self, e):
        self.tur_bilgi.SetLabel(C.IS_TURLERI[self.turler[self.tur.GetSelection()]]["aciklama"])
        self.tur_bilgi.Wrap(540)
        self.Layout()

    def form_secildi(self, e):
        i = self.form.GetSelection()
        if i > 0 and (not self.ad.GetValue().strip() or self.hazir.GetSelection() <= 0):
            f = self.formlar[i - 1]
            self.ad.SetValue("%s %s" % (f["ad"].replace(" (veri girişli)", ""), C.egitim_yili()))

    def tamam(self, e):
        if not self.ad.GetValue().strip():
            return hata(self, "İşin adını yazın.")
        tur = self.turler[self.tur.GetSelection()]
        if tur == "Form toplama" and self.form.GetSelection() <= 0:
            return hata(self, "Form toplamada bir form seçin. Formu olmayan işler için türü "
                              "'Plan / rapor toplama' ya da 'Diğer iş' yapın.")
        if not self.liste.GetCheckedItems():
            return hata(self, "En az bir şube işaretleyin.")
        e.Skip()

    def degerler(self):
        """(form_id ya da None, ad, son tarih, şube id'leri, tür, açıklama)"""
        t = self.tarih.GetValue()
        tarih = datetime.date(t.GetYear(), t.GetMonth() + 1, t.GetDay()).isoformat()
        i = self.form.GetSelection()
        return (self.formlar[i - 1]["id"] if i > 0 else None, self.ad.GetValue().strip(), tarih,
                [self.subeler[i]["id"] for i in self.liste.GetCheckedItems()],
                self.turler[self.tur.GetSelection()], self.aciklama.GetValue().strip())


class RiskVeriDialog(wx.Dialog):
    """Kâğıt sınıf risk haritalarının bilgileri: Enter ile sonraki alan, hata anında bildirilir."""

    def __init__(self, parent, veri, toplama, sube_id=None):
        super().__init__(parent, title="Risk haritası veri girişi - %s" % toplama["ad"], size=(720, 720),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.veri = veri
        self.toplama = toplama
        self.liste = veri.teslim_listesi(toplama["id"])
        s = wx.BoxSizer(wx.VERTICAL)
        ust = wx.BoxSizer(wx.HORIZONTAL)
        ust.Add(wx.StaticText(self, label="Şube:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.sube = wx.Choice(self, choices=[self._sube_metni(t) for t in self.liste])
        self.sube.Bind(wx.EVT_CHOICE, lambda e: self.sube_yukle())
        ust.Add(self.sube, 1, wx.ALL, 4)
        s.Add(ust, 0, wx.EXPAND | wx.ALL, 4)
        self.bilgi = wx.StaticText(self, label="")
        s.Add(self.bilgi, 0, wx.LEFT | wx.RIGHT, 10)
        self.uyari = wx.StaticText(self, label="")
        self.uyari.SetForegroundColour(wx.Colour(192, 0, 0))
        s.Add(self.uyari, 0, wx.ALL, 6)
        self.panel = wx.ScrolledWindow(self, style=wx.VSCROLL)
        self.panel.SetScrollRate(0, 20)
        g = wx.FlexGridSizer(cols=2, hgap=10, vgap=3)
        g.AddGrowableCol(0)
        self.kutular = []
        for i, alan in enumerate(C.RISK_ALANLARI):
            g.Add(wx.StaticText(self.panel, label="%d. %s" % (i + 1, alan)), 0, wx.ALIGN_CENTER_VERTICAL)
            t = wx.TextCtrl(self.panel, size=(70, -1), style=wx.TE_PROCESS_ENTER | wx.TE_RIGHT)
            t.SetName("%d. %s" % (i + 1, alan))
            t.Bind(wx.EVT_TEXT_ENTER, lambda e, i=i: self.enter(i))
            t.Bind(wx.EVT_KILL_FOCUS, lambda e, i=i: (self.kontrol(i, sessiz=True), e.Skip()))
            g.Add(t, 0)
            self.kutular.append(t)
        self.panel.SetSizer(g)
        s.Add(self.panel, 1, wx.EXPAND | wx.ALL, 8)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        dugme(self, alt, "Şubeyi kaydet", lambda e: self.kaydet())
        dugme(self, alt, "Alanları temizle", lambda e: [k.SetValue("") for k in self.kutular])
        alt.AddStretchSpacer()
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Kapat"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(s)
        ilk = 0
        for i, t in enumerate(self.liste):
            if (sube_id and t["sube_id"] == sube_id) or (not sube_id and veri.risk_verisi(toplama["id"], t["sube_id"]) is None):
                ilk = i
                break
        if self.liste:
            self.sube.SetSelection(ilk)
            self.sube_yukle()

    def _sube_metni(self, t):
        girildi = self.veri.risk_verisi(self.toplama["id"], t["sube_id"]) is not None
        return "%s - %s%s" % (t["sube"], t["ogretmen"] or "öğretmen seçilmedi", " (girildi)" if girildi else "")

    def _secili(self):
        i = self.sube.GetSelection()
        return self.liste[i] if i >= 0 else None

    def sube_yukle(self):
        t = self._secili()
        if not t:
            return
        d = self.veri.risk_verisi(self.toplama["id"], t["sube_id"])
        for i, k in enumerate(self.kutular):
            k.SetValue(str(d[i]) if d and d[i] else "")
        self.bilgi.SetLabel("Şube %s, mevcut %s. Boş bırakılan alan 0 sayılır. Sayıyı yazıp Enter'a basın."
                            % (t["sube"], t["mevcut"] or "girilmemiş"))
        self.uyari.SetLabel("")
        self.kutular[0].SetFocus()
        self.panel.Scroll(0, 0)

    def kontrol(self, i, sessiz=False):
        t = self._secili()
        n, h = C.risk_degeri_kontrol(self.kutular[i].GetValue(), t["mevcut"] if t else None)
        if h:
            self.uyari.SetLabel("%d. alan (%s): %s" % (i + 1, C.RISK_ALANLARI[i], h))
            if not sessiz:
                wx.Bell()
                hata(self, "%d. %s\n%s" % (i + 1, C.RISK_ALANLARI[i], h))
                self.kutular[i].SetFocus()
                self.kutular[i].SelectAll()
            return None
        if self.uyari.GetLabel().startswith("%d. alan" % (i + 1)):
            self.uyari.SetLabel("")
        return n

    def enter(self, i):
        if self.kontrol(i) is None:
            return
        if i + 1 < len(self.kutular):
            self.kutular[i + 1].SetFocus()
            self.kutular[i + 1].SelectAll()
            self.gorunur_yap(self.kutular[i + 1])
        else:
            self.kaydet()

    def gorunur_yap(self, k):
        """Odaklanan kutu görünür alanın dışındaysa kaydırır."""
        _, y = k.GetPosition()
        _, h = self.panel.GetClientSize()
        _, adim = self.panel.GetScrollPixelsPerUnit()
        _, bas = self.panel.GetViewStart()
        ust = bas * max(1, adim)
        if y < 0 or y + k.GetSize().height > h:
            self.panel.Scroll(-1, max(0, (ust + y - h // 2) // max(1, adim)))

    def kaydet(self):
        t = self._secili()
        if not t:
            return
        degerler = []
        for i in range(len(self.kutular)):
            n = self.kontrol(i)
            if n is None:
                return
            degerler.append(n)
        dolu = ["%d. %s: %d" % (i + 1, C.RISK_ALANLARI[i], v) for i, v in enumerate(degerler) if v]
        ozet = "Şube %s için girilen değerler:\n\n%s\n\nToplam %d kayıt. Kâğıtla karşılaştırdınız mı? Kaydedilsin mi?" % (
            t["sube"], "\n".join(dolu) if dolu else "Hiçbir risk alanında öğrenci yok (hepsi 0).", sum(degerler))
        if not evet_mi(self, ozet, "Şubeyi kaydet"):
            return
        self.veri.risk_kaydet(self.toplama["id"], t["sube_id"], degerler)
        self.veri.teslim_isaretle(self.toplama["id"], t["sube_id"], True, "veri girişi")
        i = self.sube.GetSelection()
        self.sube.SetString(i, self._sube_metni(t))
        kalan = [j for j, x in enumerate(self.liste) if self.veri.risk_verisi(self.toplama["id"], x["sube_id"]) is None]
        if kalan:
            sonraki = min([j for j in kalan if j > i] or kalan)
            self.sube.SetSelection(sonraki)
            self.sube_yukle()
            self.uyari.SetLabel("%s kaydedildi. Sıradaki şube: %s" % (t["sube"], self.liste[sonraki]["sube"]))
        else:
            mesaj(self, "%s kaydedildi. Bütün şubelerin bilgileri girildi. İş Takibi sayfasında "
                        "'RAM\'e gönderilecek dosyayı oluştur' düğmesine basabilirsiniz." % t["sube"])
            self.EndModal(wx.ID_OK)


class GelenDosyaDialog(wx.Dialog):
    """Tanınmayan gelen dosyaların hangi şubeye ait olduğunu seçtirir."""

    def __init__(self, parent, dosyalar, satirlar):
        super().__init__(parent, title="Gelen dosyalar", size=(760, 520),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.dosyalar = dosyalar
        self.satirlar = satirlar
        self.atama = {}
        s = wx.BoxSizer(wx.VERTICAL)
        st = wx.StaticText(self, label="Toplama başladıktan sonra gelen dosyalar. Adında şube yazan dosyaların şubesi "
                                       "önceden seçildi; kontrol edin. Bir dosyayı seçip ait olduğu şubeyi seçin. "
                                       "Bu işe ait olmayan dosyaları boş bırakın.")
        st.Wrap(720)
        s.Add(st, 0, wx.ALL, 8)
        self.liste = liste_olustur(self, [("Dosya", 380), ("Geliş zamanı", 180), ("Şube", 120)], tekli=True)
        # Dosya adından şube tahmini (ör. "4-A RİBA.xlsx" -> 4-A); kullanıcı değiştirebilir
        sube_no = {C.katla(t["sube"]): j + 1 for j, t in enumerate(satirlar)}
        for i, d in enumerate(dosyalar):
            j = sube_no.get(C.katla(R.sube_tahmin(d["ad"])))
            if j:
                self.atama[i] = j
        satir_doldur(self.liste, [(d["ad"], C.okunur_tarih(datetime.datetime.fromtimestamp(d["zaman"])),
                                   satirlar[self.atama[i] - 1]["sube"] if self.atama.get(i) else "")
                                  for i, d in enumerate(dosyalar)])
        self.liste.Bind(wx.EVT_LIST_ITEM_SELECTED, self.secildi)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        d.Add(wx.StaticText(self, label="Seçili dosyanın şubesi:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.sube = wx.Choice(self, choices=["(Bu toplamaya ait değil)"] + [
            "%s - %s" % (t["sube"], t["ogretmen"] or "") for t in satirlar])
        self.sube.Bind(wx.EVT_CHOICE, self.sube_secildi)
        d.Add(self.sube, 1, wx.ALL, 4)
        dugme(self, d, "Dosyayı aç", self.ac)
        s.Add(d, 0, wx.EXPAND | wx.ALL, 4)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        if dosyalar:
            self.liste.Select(0)
            self.liste.Focus(0)
        self.liste.SetFocus()

    def secildi(self, e):
        self.sube.SetSelection(self.atama.get(e.GetIndex(), 0))

    def sube_secildi(self, e):
        i = self.liste.GetFirstSelected()
        if i < 0:
            return
        self.atama[i] = self.sube.GetSelection()
        self.liste.SetItem(i, 2, self.satirlar[self.atama[i] - 1]["sube"] if self.atama[i] else "")

    def ac(self, e):
        i = self.liste.GetFirstSelected()
        if i >= 0:
            C.dosyayi_ac(self.dosyalar[i]["yol"])

    def sonuc(self):
        return [(self.dosyalar[i], self.satirlar[j - 1]) for i, j in self.atama.items() if j]


class ToplamaSayfasi(wx.Panel):
    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.toplamalar = []
        self.satirlar = []
        s = wx.BoxSizer(wx.VERTICAL)
        ust = wx.BoxSizer(wx.HORIZONTAL)
        ust.Add(wx.StaticText(self, label="İş:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.secim = wx.Choice(self, size=(460, -1))
        self.secim.Bind(wx.EVT_CHOICE, lambda e: self.liste_yenile())
        ust.Add(self.secim, 0, wx.ALL, 4)
        dugme(self, ust, "Yeni iş", self.yeni)
        dugme(self, ust, "İşi sil", self.sil)
        s.Add(ust, 0, wx.EXPAND | wx.ALL, 4)
        self.ozet = wx.StaticText(self, label="")
        f = self.ozet.GetFont()
        f.SetWeight(wx.FONTWEIGHT_BOLD)
        self.ozet.SetFont(f)
        s.Add(self.ozet, 0, wx.ALL, 8)
        self.liste = liste_olustur(self, [("Şube", 70), ("Sınıf öğretmeni", 170), ("Durum", 150),
                                          ("Tarih", 170), ("Nasıl", 90), ("Hatırlatma", 80),
                                          ("Son hatırlatma", 170)])
        self.liste.Bind(wx.EVT_KEY_DOWN, self.tus)
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.veri_gir(None) if self._risk_mi() else None)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        self.teslim_b = dugme(self, d, "Teslim alındı", self.teslim, "Seçili şubeleri tamamlandı işaretler (Boşluk tuşu)")
        self.geri_b = dugme(self, d, "Teslimi geri al", self.geri_al)
        self.veri_b = dugme(self, d, "Veri gir", self.veri_gir, "Risk haritası kâğıtlarındaki sayıları girin")
        dugme(self, d, "Gelen dosyaları al", self.gelen)
        dugme(self, d, "Şube formlarını yazdır", self.yazdir)
        self.gonder_b = dugme(self, d, "Formu WhatsApp'tan gönder", self.form_gonder)
        dugme(self, d, "Hatırlatma gönder", self.hatirlat)
        self.sablon_b = dugme(self, d, "Excel şablonlarını oluştur", self.sablonlar,
                              "Bilgisayarda dolduracak öğretmenler için kilitli Excel dosyaları")
        self.sonuc_b = dugme(self, d, "RAM'e gönderilecek dosyayı oluştur", self.sonuc_dosyasi,
                             "Risk haritası ya da RİBA okul sonuç çizelgesi; RAM'e ya da başka bir yere e-postayla gönderilebilir")
        dugme(self, d, "Çıktılar klasörünü aç", lambda e: C.dosyayi_ac(self.veri.yollar.ciktilar))
        s.Add(d, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.yenile()

    def yenile(self):
        eski = self._toplama()
        self.toplamalar = self.veri.toplamalar()
        self.secim.Set(["%s (%s, son tarih %s)" % (t["ad"], (t.get("tur") or "Form toplama").lower(),
                                                   C.okunur_tarih(t["son_tarih"], saatli=False))
                        for t in self.toplamalar] or ["Henüz iş yok - 'Yeni iş' düğmesine basın"])
        sec = 0
        if eski:
            for i, t in enumerate(self.toplamalar):
                if t["id"] == eski["id"]:
                    sec = i
        self.secim.SetSelection(sec)
        self.liste_yenile()

    def _toplama(self):
        i = self.secim.GetSelection() if hasattr(self, "secim") else -1
        return self.toplamalar[i] if 0 <= i < len(self.toplamalar) else None

    def toplamayi_sec(self, tid):
        """Yaklaşan İşler sayfasından bir işe geçerken kullanılır."""
        self.yenile()
        for i, t in enumerate(self.toplamalar):
            if t["id"] == tid:
                self.secim.SetSelection(i)
        self.liste_yenile()

    @staticmethod
    def _isaret_yolu(t):
        """Elle işaretlemede 'Nasıl' sütununa yazılan: formlu işlerde kâğıt, diğerlerinde elle."""
        return "kağıt" if t and t.get("form_id") else "elle"

    def _risk_mi(self):
        t = self._toplama()
        return bool(t and (t.get("veri_turu") or "").startswith("risk"))

    def _riba_mi(self):
        t = self._toplama()
        return bool(t and C.riba_sinif_formu_mu(t.get("form_adi") or ""))

    def liste_yenile(self):
        t = self._toplama()
        risk = self._risk_mi()
        for b in (self.veri_b, self.sablon_b):
            b.Enable(risk)
        self.sonuc_b.Enable(risk or self._riba_mi())
        it = C.is_turu(t)
        teslim_mi = it["tamam"] == "Teslim edildi"
        self.teslim_b.SetLabel("Teslim alındı" if teslim_mi else "%s olarak işaretle" % it["tamam"])
        self.geri_b.SetLabel("Teslimi geri al" if teslim_mi else "%s olarak işaretle" % it["bekliyor"])
        self.gonder_b.SetLabel("Formu WhatsApp'tan gönder" if (t and t.get("form_id")) else "İşi WhatsApp'tan duyur")
        self.Layout()
        if not t:
            self.satirlar = []
            self.liste.DeleteAllItems()
            self.ozet.SetLabel("")
            return
        secili = self.liste.GetFirstSelected()
        self.satirlar = self.veri.teslim_listesi(t["id"])
        bugun = datetime.date.today().isoformat()
        gecti = t["son_tarih"] and t["son_tarih"] < bugun
        satir_doldur(self.liste, [(
            r["sube"], r["ogretmen"] or "(seçilmedi)",
            it["tamam"] if r["durum"] == "teslim" else (it["bekliyor"] + " - süresi geçti" if gecti else it["bekliyor"]),
            C.okunur_tarih(r["teslim_tarihi"]) if r["teslim_tarihi"] else "", r["yol"],
            r["hatirlatma_sayisi"] or "", C.okunur_tarih(r["son_hatirlatma"]) if r["son_hatirlatma"] else "")
            for r in self.satirlar])
        for i, r in enumerate(self.satirlar):
            self.liste.SetItemBackgroundColour(i, RENK_TESLIM if r["durum"] == "teslim" else
                                               (RENK_GECIKTI if gecti else RENK_BEKLIYOR))
        teslim = sum(1 for r in self.satirlar if r["durum"] == "teslim")
        self.ozet.SetLabel("%s: %d şubeden %d tanesi %s, %d tanesi bekliyor. Son tarih %s."
                           % (t["ad"], len(self.satirlar), teslim, it["fiil"], len(self.satirlar) - teslim,
                              C.okunur_tarih(t["son_tarih"], saatli=False)))
        if 0 <= secili < len(self.satirlar):
            self.liste.Select(secili)
            self.liste.Focus(secili)

    def _secili(self, coklu=True):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden şube seçin.")
            return []
        return [self.satirlar[i] for i in idx] if coklu else self.satirlar[idx[0]]

    def tus(self, e):
        if e.GetKeyCode() == wx.WXK_SPACE:
            secili = self._secili()
            if secili:
                t = self._toplama()
                yeni = not all(r["durum"] == "teslim" for r in secili)
                for r in secili:
                    self.veri.teslim_isaretle(t["id"], r["sube_id"], yeni, self._isaret_yolu(t))
                self.liste_yenile()
                it = C.is_turu(t)
                self.ana.durum("%s: %s olarak işaretlendi" % (", ".join(r["sube"] for r in secili),
                                                              it["tamam"] if yeni else it["bekliyor"]))
        else:
            e.Skip()

    def yeni(self, e):
        self.yeni_is()

    def yeni_is(self, ad="", tarih=None, aciklama="", takvim_id=None, tur=None, sube_idleri=None):
        """Yeni iş penceresi. Yaklaşan İşler sayfasından takvim kaydıyla da çağrılır. Dönüş: iş id'si ya da None."""
        subeler = self.veri.subeler_sirali()
        if not subeler:
            hata(self, "Önce Okul Bilgileri sayfasında şubeleri ekleyin.")
            return None
        formlar = [f for f in self.veri.formlar() if f["veri_turu"] == "risk_program"] + \
                  [f for f in self.veri.formlar() if f["veri_turu"] != "risk_program"]
        with YeniToplamaDialog(self, formlar, subeler, ad, tarih, aciklama, tur, sube_idleri) as d:
            if d.ShowModal() != wx.ID_OK:
                return None
            fid, ad, tarih, sube_idleri, tur, aciklama = d.degerler()
        tid = self.veri.toplama_olustur(fid, ad, tarih, sube_idleri, aciklama, tur)
        if takvim_id:
            self.veri.takvim_ise_bagla(takvim_id, tid)
        self.toplamayi_sec(tid)
        self.ana.durum("Yeni iş oluşturuldu: %s" % ad)
        return tid

    def sil(self, e):
        t = self._toplama()
        if t and evet_mi(self, "'%s' işi silinsin mi? Teslim kayıtları ve girilen veriler silinir "
                               "(silmeden önce yedek alınır)." % t["ad"]):
            self.ana.yedekleyici.yedek_al("iş silme öncesi")
            self.veri.toplama_sil(t["id"])
            self.yenile()

    def teslim(self, e):
        t = self._toplama()
        for r in self._secili():
            self.veri.teslim_isaretle(t["id"], r["sube_id"], True, self._isaret_yolu(t))
        self.liste_yenile()

    def geri_al(self, e):
        t = self._toplama()
        for r in self._secili():
            self.veri.teslim_isaretle(t["id"], r["sube_id"], False)
        self.liste_yenile()

    def veri_gir(self, e):
        t = self._toplama()
        if not t:
            return
        idx = secili_indeksler(self.liste)
        sid = self.satirlar[idx[0]]["sube_id"] if idx else None
        with RiskVeriDialog(self, self.veri, t, sid) as d:
            d.ShowModal()
        self.liste_yenile()

    def gelen(self, e):
        t = self._toplama()
        if not t:
            return
        klasor = C.indirilenler_klasoru()
        if not os.path.isdir(klasor) or evet_mi(self, "Gelen dosyalar İndirilenler klasöründe aranacak:\n%s\n\n"
                                                      "Başka bir klasör seçmek ister misiniz?" % klasor):
            with wx.DirDialog(self, "Gelen dosyaların bulunduğu klasörü seçin", defaultPath=klasor) as dd:
                if dd.ShowModal() != wx.ID_OK:
                    return
                klasor = dd.GetPath()
        if C.klasor_icinde_mi(klasor, self.veri.yollar.veri):
            return mesaj(self, "Seçtiğiniz klasör programın kendi Veriler klasörünün içinde.\n"
                               "Gelen dosyalar buraya zaten kopyalanmış. Lütfen öğretmenlerin gönderdiği "
                               "dosyaların bulunduğu klasörü (ör. İndirilenler) seçin.")
        baslangic = datetime.datetime.fromisoformat(t["baslangic"]).timestamp() - 60
        dosyalar = C.yeni_dosyalar(klasor, baslangic)
        if not dosyalar:
            return mesaj(self, "Toplama başladıktan sonra bu klasöre gelen dosya bulunamadı.")
        hedef_klasor = os.path.join(self.veri.yollar.gelen, C.dosya_adi_temizle(t["ad"]))
        os.makedirs(hedef_klasor, exist_ok=True)
        taninan, tanınmayan, hatalar = [], [], []
        sube_ile = {r["sube_id"]: r for r in self.satirlar}
        for d in dosyalar:
            okunan = C.sube_excel_oku(d["yol"]) if d["ad"].lower().endswith(".xlsx") else None
            if okunan and okunan["toplama"] == t["id"] and okunan["sube"] in sube_ile:
                r = sube_ile[okunan["sube"]]
                self._dosyayi_kaydet(t, r, d, hedef_klasor)
                self.veri.risk_kaydet(t["id"], r["sube_id"], okunan["degerler"])
                taninan.append(r["sube"])
                if okunan["hatalar"]:
                    hatalar.append("%s: %s" % (r["sube"], "; ".join(okunan["hatalar"])))
            else:
                tanınmayan.append(d)
        atanan = []
        if tanınmayan:
            with GelenDosyaDialog(self, tanınmayan, self.satirlar) as gd:
                if gd.ShowModal() == wx.ID_OK:
                    for d, r in gd.sonuc():
                        self._dosyayi_kaydet(t, r, d, hedef_klasor)
                        atanan.append(r["sube"])
        self.liste_yenile()
        m = "%d dosya program tarafından tanındı%s.\n%d dosya sizin seçiminizle şubeye bağlandı%s." % (
            len(taninan), (": " + ", ".join(taninan)) if taninan else "", len(atanan),
            (": " + ", ".join(atanan)) if atanan else "")
        if hatalar:
            m += "\n\nDikkat, şu dosyalarda sayı olmayan değerler 0 sayıldı:\n" + "\n".join(hatalar)
        m += "\n\nDosyaların kopyaları şu klasöre kaydedildi:\n%s" % hedef_klasor
        modal(MetinDialog(self, "Gelen dosyalar", m))

    def _dosyayi_kaydet(self, t, r, d, hedef_klasor):
        import shutil
        on_ek = r["sube"].replace("/", "-")
        ad = d["ad"]
        # Dosya adı zaten şubeyle başlıyorsa (ör. "5-B Sınıf Risk Haritası.xlsx") tekrar eklenmez
        if not C.katla(ad).startswith(C.katla(on_ek)):
            ad = "%s - %s" % (on_ek, ad)
        ad = C.dosya_adi_temizle(ad)
        hedef = os.path.join(hedef_klasor, ad)
        if not (os.path.exists(hedef) and C.ayni_dosya_mi(hedef, d["yol"])):
            if os.path.exists(hedef):
                taban, uz = os.path.splitext(ad)
                hedef = os.path.join(hedef_klasor, "%s (%s)%s" % (
                    taban, datetime.datetime.now().strftime("%d.%m.%Y %H.%M"), uz))
            shutil.copy2(d["yol"], hedef)
        self.veri.teslim_isaretle(t["id"], r["sube_id"], True, "dosya", os.path.relpath(hedef, self.veri.yollar.veri))

    def yazdir(self, e):
        t = self._toplama()
        if not t:
            return
        secili = [r for r in self.satirlar if r["durum"] != "teslim"] or self.satirlar
        subeler = [{"id": r["sube_id"], "ad": r["sube"], "mevcut": r["mevcut"], "ogretmen": r["ogretmen"]}
                   for r in self.satirlar]
        if not subeler:
            return hata(self, "Bu işte şube kalmamış. Okul Bilgileri sayfasından şubeleri kontrol edin.")
        if self._risk_mi():
            with YazdirDialog(self, t["ad"], True, subeler, varsayilan_subeli=True) as d:
                d.subeli.Disable()
                for i, s in enumerate(subeler):
                    d.liste.Check(i, any(x["sube_id"] == s["id"] for x in secili))
                if d.ShowModal() != wx.ID_OK:
                    return
                kopya, secilen = d.secim()
            if not secilen:
                return
            hedef = os.path.join(self.veri.yollar.ciktilar, C.dosya_adi_temizle(
                "%s - şube formları - %s.pdf" % (t["ad"], C.okunur_tarih())))
            C.sinif_risk_formu_pdf(self.veri, t, secilen, hedef)
            self.ana.yazdir(hedef, kopya, [])
            return
        if not t.get("form_id"):
            return mesaj(self, "Bu işe bağlı bir form yok; yazdırılacak bir şey bulunmuyor.")
        f = self.veri.form(t["form_id"])
        yol = self.veri.form_dosya_yolu(f) if f else ""
        if not yol or not os.path.exists(yol):
            return hata(self, "Bu işin formunun dosyası kütüphanede bulunamadı.")
        with YazdirDialog(self, t["ad"], yol.lower().endswith(".pdf"), subeler, varsayilan_subeli=True) as d:
            for i, s in enumerate(subeler):
                d.liste.Check(i, any(x["sube_id"] == s["id"] for x in secili))
            if d.ShowModal() != wx.ID_OK:
                return
            kopya, secilen = d.secim()
        if yol.lower().endswith(".pdf"):
            self.ana.yazdir(yol, kopya, secilen)
        else:
            self.ana.yazdir(yol, kopya * max(1, len(secilen)), [])

    def _alicilar(self, sadece_bekleyen):
        t = self._toplama()
        return self.ana.alici_listesi(t, sadece_bekleyen)

    def form_gonder(self, e):
        t = self._toplama()
        if not t:
            return
        dosyalar = []
        if self._risk_mi():
            if evet_mi(self, "Her öğretmene kendi şubesinin kilitli Excel şablonu gönderilsin mi?\n"
                             "Hayır derseniz yazdırılabilir PDF formu gönderilir."):
                return self._sablon_gonder(t)
            hedef = os.path.join(self.veri.yollar.ciktilar, C.dosya_adi_temizle("%s - boş form.pdf" % t["ad"]))
            C.sinif_risk_formu_pdf(self.veri, t, [{"ad": "........", "mevcut": None, "ogretmen": ""}], hedef)
            dosyalar = [hedef]
        elif t.get("form_id"):
            f = self.veri.form(t["form_id"])
            yol = self.veri.form_dosya_yolu(f) if f else ""
            if not yol or not os.path.exists(yol):
                return hata(self, "Bu işin formunun dosyası kütüphanede bulunamadı.")
            dosyalar = [yol]
        alicilar = self._alicilar(True)
        if not alici_yok_uyarisi(self, alicilar, True):
            return
        modal(GonderDialog(self, ("Formu gönder: %s" if dosyalar else "İşi duyur: %s") % t["ad"], alicilar,
                           C.is_turu(t)["mesaj"], C.is_mesaj_alanlari(t), dosyalar,
                           "Form gönderimi" if dosyalar else "Duyuru", t["id"], self.ana))
        self.liste_yenile()

    def _sablon_gonder(self, t):
        """Her öğretmene kendi şubesinin Excel'i ayrı ayrı gönderilir."""
        klasor = self._sablon_olustur(t)
        alicilar = self._alicilar(True)
        if not alici_yok_uyarisi(self, alicilar, True):
            return
        for a in alicilar:
            a["dosya"] = os.path.join(klasor, C.dosya_adi_temizle("%s Sınıf Risk Haritası.xlsx" % a["sube"].replace("/", "-")))
        d = GonderDialog(self, "Excel şablonlarını gönder: %s" % t["ad"], alicilar, C.VARSAYILAN_FORM_MESAJI,
                         C.is_mesaj_alanlari(t),
                         ["(her öğretmene kendi şubesinin dosyası)"], "Form gönderimi", t["id"], self.ana)
        d.dosyalar = []

        def dongu(isler, bekleme):
            # Her kişinin kendi dosyası
            import random
            import time
            kayitlar = []
            try:
                for i, (a, metin) in enumerate(isler):
                    if d.iptal:
                        break
                    wx.CallAfter(d.durum.SetLabel, "(%d/%d) %s gönderiliyor..." % (i + 1, len(isler), a["ad"]))
                    kayit = C.gonderim_kaydi(a, d.tur, d.alanlar.get("form", ""), metin, [a["dosya"]], d.toplama_id)
                    try:
                        C.tek_gonderim(kayit, C.numara_temizle(a.get("telefon")), metin, [a["dosya"]])
                    except Exception:
                        d.iptal = True
                    kayitlar.append(kayit)
                    wx.CallAfter(d.gauge.SetValue, i + 1)
                    if i < len(isler) - 1 and not d.iptal and kayit["sonuc"] != "ATLANDI":
                        bitis = time.time() + random.uniform(bekleme, bekleme + 1)
                        while time.time() < bitis and not d.iptal:
                            time.sleep(0.2)
            finally:
                wx.CallAfter(d._bitir, kayitlar)
        d._dongu = dongu
        modal(d)
        self.liste_yenile()

    def _sablon_olustur(self, t):
        klasor = os.path.join(self.veri.yollar.ciktilar, C.dosya_adi_temizle("%s - Excel şablonları" % t["ad"]))
        os.makedirs(klasor, exist_ok=True)
        for r in self.satirlar:
            s = {"id": r["sube_id"], "ad": r["sube"], "mevcut": r["mevcut"], "ogretmen": r["ogretmen"]}
            C.sube_excel_sablonu(self.veri, t, s, os.path.join(
                klasor, C.dosya_adi_temizle("%s Sınıf Risk Haritası.xlsx" % r["sube"].replace("/", "-"))))
        return klasor

    def sablonlar(self, e):
        t = self._toplama()
        if not t:
            return
        klasor = self._sablon_olustur(t)
        if evet_mi(self, "%d şube için kilitli Excel şablonu oluşturuldu:\n%s\n\nÖğretmenler bu dosyalara yalnızca "
                         "sayı yazabilir. Dosya adı değişse bile program dosyayı tanır.\n\nKlasör açılsın mı?"
                         % (len(self.satirlar), klasor), "Excel şablonları"):
            C.dosyayi_ac(klasor)

    def hatirlat(self, e):
        t = self._toplama()
        if not t:
            return
        alicilar = self._alicilar(True)
        if not self.satirlar or all(r["durum"] == "teslim" for r in self.satirlar):
            return mesaj(self, "Bütün şubeler bu işi %s. Hatırlatma gerekmiyor." % C.is_turu(t)["fiil"])
        if not alici_yok_uyarisi(self, alicilar, True):
            return
        modal(GonderDialog(self, "Hatırlatma gönder: %s" % t["ad"], alicilar, C.is_turu(t)["hatirlatma"],
                           C.is_mesaj_alanlari(t), [], "Hatırlatma", t["id"], self.ana))
        self.liste_yenile()

    def sonuc_dosyasi(self, e):
        """RAM'e gönderilecek okul risk haritası: kullanıcının seçtiği yere (varsayılan Masaüstü) kaydedilir,
        bir kopyası Çıktılar klasöründe kalır; ardından dosya açılabilir ya da RAM'e e-postayla gönderilebilir."""
        t = self._toplama()
        if not t:
            return
        if self._riba_mi():
            return self.riba_sonuc(t)
        okul = self.veri.ayar("okul_adi") or "Okul"
        dosya_adi = C.dosya_adi_temizle("%s Okul Risk Haritası %s.xlsx" % (okul, C.egitim_yili()))
        eksik_bilgi = [ad for a, ad in (("okul_adi", "okul adı"), ("ilce", "ilçe"), ("toplam_ogrenci", "toplam öğrenci sayısı"),
                                        ("toplam_ogretmen", "toplam öğretmen sayısı")) if not self.veri.ayar(a)]
        if eksik_bilgi and not evet_mi(self, "Okul Bilgileri sayfasında şunlar eksik: %s. Bunlar RAM'e gidecek dosyanın "
                                             "üst kısmına yazılır.\n\nYine de devam edilsin mi?" % ", ".join(eksik_bilgi)):
            return
        with wx.FileDialog(self, "RAM'e gönderilecek dosyayı nereye kaydedeyim?", defaultDir=C.masaustu_klasoru(),
                           defaultFile=dosya_adi, wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            hedef = fd.GetPath()
        if not hedef.lower().endswith(".xlsx"):
            hedef += ".xlsx"
        try:
            _, eksik = C.okul_risk_haritasi_xlsx(self.veri, t, hedef)
        except PermissionError:
            return hata(self, "Bu dosya Excel'de açık. Kapatıp yeniden deneyin.")
        try:
            import shutil
            shutil.copy2(hedef, os.path.join(self.veri.yollar.ciktilar, os.path.basename(hedef)))
        except Exception:
            pass
        m = "RAM'e gönderilecek okul risk haritası hazırlandı:\n%s" % hedef
        if eksik:
            m += ("\n\nDİKKAT: Şu şubelerin bilgileri henüz girilmedi, dosyada boş görünür:\n%s\n"
                  "Göndermeden önce bu şubelerin bilgilerini girip dosyayı yeniden oluşturun." % ", ".join(eksik))
        m += "\n\nAşağıdaki düğmelerle dosyayı açabilir ya da RAM'e veya başka bir kişi ya da kuruma e-postayla gönderebilirsiniz."
        modal(MetinDialog(self, "RAM'e gönderilecek dosya", m, [
            ("Dosyayı aç", lambda ev: C.dosyayi_ac(hedef)),
            ("Klasörü aç", lambda ev: C.dosyayi_ac(os.path.dirname(hedef))),
            ("E-postayla gönder (RAM ya da başka yere)...", lambda ev: self.rama_eposta(t, hedef, eksik)),
        ]))

    def riba_sonuc(self, t):
        dosyalar = []
        dosyasiz = []
        for r in self.satirlar:
            if r["durum"] != "teslim":
                continue
            yol = os.path.join(self.veri.yollar.veri, r["dosya"]) if r.get("dosya") else ""
            if yol and os.path.exists(yol) and yol.lower().endswith((".xlsx", ".xlsm")):
                dosyalar.append((r["sube"], yol))
            else:
                dosyasiz.append(r["sube"])
        bekleyen = [r["sube"] for r in self.satirlar if r["durum"] != "teslim"]
        if not dosyalar:
            if not evet_mi(self, "Bu işte dosyayla (Excel) teslim edilmiş RİBA sınıf sonuç çizelgesi yok.\n"
                                 "Öğretmenlerden gelen dosyaları önce 'Gelen dosyaları al' düğmesiyle alabilirsiniz.\n\n"
                                 "Çizelge dosyalarını şimdi kendiniz seçmek ister misiniz?"):
                return
            return riba_dosya_secerek(self, self.ana, t)
        uyari = []
        if bekleyen:
            uyari.append("Henüz teslim etmeyen şubeler: %s" % ", ".join(bekleyen))
        if dosyasiz:
            uyari.append("Teslim edildi görünen ama Excel dosyası olmayan şubeler (kâğıtla teslim): %s" % ", ".join(dosyasiz))
        if uyari and not evet_mi(self, "\n\n".join(uyari) + "\n\nBu şubeler okul sonucuna katılmayacak. "
                                                             "Yine de devam edilsin mi?"):
            return
        riba_okul_sonucu(self, self.ana, dosyalar, t)

    def rama_eposta(self, t, dosya, eksik, konu=None, govde=None):
        """Okul sonuç dosyasını e-postayla gönderir: RAM hazır seçili gelir, başka kişi ya da kurum da seçilebilir."""
        if eksik and not evet_mi(self, "Şu şubelerin bilgileri girilmedi: %s\nYine de gönderilsin mi?" % ", ".join(eksik)):
            return
        okul = self.veri.ayar("okul_adi") or "Okulumuz"
        if konu is None:
            konu = "%s Okul Risk Haritası %s" % (okul, C.egitim_yili())
        if govde is None:
            govde = ("Sayın Yetkili,\n\n%s %s eğitim öğretim yılı okul risk haritası ektedir.\n\nBilgilerinize arz ederim."
                     "\n\n%s\nRehber Öğretmen\n%s" % (okul, C.egitim_yili(), self.veri.ayar("rehber_adi"), okul))
        eposta_ile_gonder(self, self.ana, dosya, konu, govde, t, ram_secili=True)


# ================================================================
# E-POSTA İLE GÖNDERME (RAM ya da başka bir kişi / kurum)
# ================================================================
class AliciEkleDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(parent, title="Yeni kişi ya da kurum ekle")
        s = wx.BoxSizer(wx.VERTICAL)
        self.tur = wx.RadioBox(self, label="Alıcı türü", choices=list(C.ALICI_TURLERI), majorDimension=2)
        s.Add(self.tur, 0, wx.EXPAND | wx.ALL, 6)
        self.ad = etiketli(self, s, "Adı (ör. İlçe Milli Eğitim Müdürlüğü, Ayşe Yılmaz):",
                           lambda: wx.TextCtrl(self), genislik=320)
        self.adres = etiketli(self, s, "E-posta adresi:", lambda: wx.TextCtrl(self), genislik=320)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        tamam = wx.Button(self, wx.ID_OK, "Ekle")
        tamam.Bind(wx.EVT_BUTTON, self._tamam)
        alt.Add(tamam, 0, wx.ALL, 3)
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Vazgeç"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizerAndFit(s)
        tamam.SetDefault()
        self.ad.SetFocus()

    def _tamam(self, e):
        if not C.eposta_gecerli_mi(self.adres.GetValue()):
            hata(self, "E-posta adresi hatalı görünüyor. Örnek: ad@meb.gov.tr")
            self.adres.SetFocus()
            return
        self.EndModal(wx.ID_OK)

    def degerler(self):
        return (self.ad.GetValue().strip(), self.adres.GetValue().strip(),
                C.ALICI_TURLERI[self.tur.GetSelection()])


class EpostaDialog(wx.Dialog):
    """Dosya ekli e-posta: alıcılar kayıtlı kişi/kurum listesinden seçilir, konu ve metin düzenlenebilir."""

    def __init__(self, parent, veri, dosyalar, konu, govde, ram_secili=False, ozel_alicilar=None):
        super().__init__(parent, title="E-postayla gönder", size=(720, 720),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.veri = veri
        self.ozel = ozel_alicilar
        self.dosyalar = dosyalar
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label="Kime gönderilsin? (Boşluk tuşuyla işaretleyin; birden çok seçebilirsiniz):"),
              0, wx.LEFT | wx.TOP, 8)
        self.liste = wx.CheckListBox(self, size=(-1, 150))
        s.Add(self.liste, 0, wx.EXPAND | wx.ALL, 6)
        ld = wx.BoxSizer(wx.HORIZONTAL)
        if not ozel_alicilar:
            dugme(self, ld, "Yeni kişi ya da kurum ekle...", self.ekle)
            dugme(self, ld, "Seçili alıcıyı listeden çıkar", self.cikar)
            s.Add(ld, 0, wx.LEFT, 4)
        self.yol = wx.RadioBox(self, label="E-postanızı nereden gönderiyorsunuz?",
                               choices=[ad for _, ad in C.EPOSTA_YOLLARI], majorDimension=1, style=wx.RA_SPECIFY_COLS)
        kodlar = [k for k, _ in C.EPOSTA_YOLLARI]
        onceki = veri.ayar("eposta_yolu")
        if onceki not in kodlar:
            onceki = "outlook" if C.outlook_kurulu_mu() else "gmail"
        self.yol.SetSelection(kodlar.index(onceki))
        s.Add(self.yol, 0, wx.EXPAND | wx.ALL, 6)
        self.konu = etiketli(self, s, "Konu:", lambda: wx.TextCtrl(self, value=konu))
        s.Add(wx.StaticText(self, label="E-posta metni:"), 0, wx.LEFT, 8)
        self.govde = wx.TextCtrl(self, value=govde, style=wx.TE_MULTILINE)
        s.Add(self.govde, 1, wx.EXPAND | wx.ALL, 6)
        s.Add(wx.StaticText(self, label="Ekli dosyalar:"), 0, wx.LEFT, 8)
        s.Add(wx.TextCtrl(self, value="\n".join(os.path.basename(d) for d in dosyalar),
                          style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 60)), 0, wx.EXPAND | wx.ALL, 6)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        tamam = wx.Button(self, wx.ID_OK, "E-postayı hazırla")
        tamam.Bind(wx.EVT_BUTTON, self._tamam)
        alt.Add(tamam, 0, wx.ALL, 3)
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Vazgeç"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizer(s)
        ilk = set()
        if ram_secili:
            hepsi = C.eposta_alicilari(veri)
            ilk = {a["adres"].lower() for a in hepsi if a.get("ram")} or \
                  {a["adres"].lower() for a in hepsi if re.search(r"\bRAM\b", a["ad"])}
        if ozel_alicilar:
            ilk = {a["adres"].lower() for a in ozel_alicilar}
        self.yenile(isaretli=ilk)
        self.liste.SetFocus()

    def yenile(self, isaretli=None):
        if isaretli is None:
            isaretli = {a["adres"].lower() for a in self.secilenler()}
        self.alicilar = list(self.ozel) if self.ozel else C.eposta_alicilari(self.veri)
        self.liste.Set(["%s - %s (%s)" % (a["ad"], a["adres"], a["tur"]) for a in self.alicilar] or
                       ["(Henüz kayıtlı alıcı yok. 'Yeni kişi ya da kurum ekle' düğmesine basın.)"])
        for i, a in enumerate(self.alicilar):
            if a["adres"].lower() in isaretli:
                self.liste.Check(i)
        if self.alicilar:
            self.liste.SetSelection(0)

    def secilenler(self):
        return [self.alicilar[i] for i in self.liste.GetCheckedItems() if i < len(getattr(self, "alicilar", []))]

    def ekle(self, e):
        with AliciEkleDialog(self) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            ad, adres, tur = d.degerler()
        isaretli = {a["adres"].lower() for a in self.secilenler()} | {adres.lower()}
        C.eposta_alicisi_ekle(self.veri, ad, adres, tur)
        self.yenile(isaretli)
        for i, a in enumerate(self.alicilar):
            if a["adres"].lower() == adres.lower():
                self.liste.SetSelection(i)
        self.liste.SetFocus()

    def cikar(self, e):
        i = self.liste.GetSelection()
        if i == wx.NOT_FOUND or i >= len(self.alicilar):
            return hata(self, "Önce listeden bir alıcı seçin.")
        a = self.alicilar[i]
        if a.get("ram"):
            return hata(self, "RAM'in adresi Okul Bilgileri sayfasından gelir; orada değiştirebilir ya da silebilirsiniz.")
        if evet_mi(self, "'%s - %s' listeden çıkarılsın mı?" % (a["ad"], a["adres"])):
            C.eposta_alicisi_sil(self.veri, a["adres"])
            self.yenile()
            self.liste.SetFocus()

    def _tamam(self, e):
        if not self.secilenler():
            hata(self, "Kime gönderileceğini işaretlemediniz. Listede yoksa 'Yeni kişi ya da kurum ekle' düğmesine basın.")
            self.liste.SetFocus()
            return
        if not self.konu.GetValue().strip():
            hata(self, "Konu boş olmasın.")
            self.konu.SetFocus()
            return
        self.veri.ayar_yaz("eposta_yolu", self.secilen_yol())
        self.EndModal(wx.ID_OK)

    def secilen_yol(self):
        return C.EPOSTA_YOLLARI[self.yol.GetSelection()][0]


def panoya(metin):
    try:
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(metin))
            wx.TheClipboard.Close()
            return True
    except Exception:
        pass
    return False


def eposta_ile_gonder(parent, ana, dosya, konu, govde, toplama=None, ram_secili=False, ozel_alicilar=None):
    """Dosyayı (ya da dosyaları) seçilen kişi/kurumlara Outlook'ta ekli e-posta olarak hazırlar."""
    veri = ana.veri
    dosyalar = list(dosya) if isinstance(dosya, (list, tuple)) else [dosya]
    with EpostaDialog(parent, veri, dosyalar, konu, govde, ram_secili, ozel_alicilar) as d:
        if d.ShowModal() != wx.ID_OK:
            return
        alicilar = d.secilenler()
        konu = d.konu.GetValue().strip()
        govde = d.govde.GetValue()
        yol = d.secilen_yol()
    adresler = [a["adres"] for a in alicilar]
    kime = ", ".join(a["ad"] for a in alicilar)
    ok, aciklama = False, ""
    if yol == "outlook":
        ok, aciklama = C.outlook_taslak(adresler, konu, govde, dosyalar)
        if not ok:
            yol = "diger"  # Outlook yoksa varsayılan e-posta programı ya da elle gönderme
    acildi = ok or C.eposta_ac(yol, adresler, konu, govde)
    form_adi = toplama["ad"] if toplama else konu
    kayitlar = []
    for a in alicilar:
        k = C.gonderim_kaydi({"ad": "%s (%s)" % (a["ad"], a["adres"]), "telefon": "", "sube": ""},
                             "E-posta", form_adi, konu, dosyalar, toplama["id"] if toplama else None)
        if ok:
            k.update(mesaj_durumu="E-POSTA HAZIRLANDI (Outlook'ta)", dosya_durumu="EKLENDİ",
                     sonuc="DOĞRULANAMADI", aciklama="Outlook'ta Gönder'e basılması gerekir")
        elif acildi:
            k.update(mesaj_durumu="E-POSTA AÇILDI (%s)" % C.EPOSTA_YOLU_ADI[yol], dosya_durumu="ELLE EKLENECEK",
                     sonuc="DOĞRULANAMADI", aciklama="Dosyanın eklenip Gönder'e basılması gerekir")
        else:
            k.update(mesaj_durumu="E-POSTA ELLE YAZILACAK", dosya_durumu="ELLE EKLENECEK",
                     sonuc="DOĞRULANAMADI", aciklama=aciklama or "E-posta programı açılamadı")
        kayitlar.append(k)
    try:
        C.rapor_yaz(veri, kayitlar)
    except Exception as e:
        C.log_yaz("E-posta gönderim kaydı yazılamadı: %s" % e, "UYARI")
    if ok:
        mesaj(parent, "E-posta Outlook'ta hazırlandı.\nAlıcı: %s\nKonu, metin ve dosya ekli.\n\nOutlook penceresinde "
                      "kontrol edip Gönder düğmesine basın. Birden çok hesabınız varsa 'Kimden' alanından "
                      "göndermek istediğiniz hesabı seçebilirsiniz." % kime)
        return
    klasor = os.path.dirname(dosyalar[0])
    C.dosyayi_ac(klasor)
    ilk_yol = os.path.abspath(dosyalar[0])
    if acildi:
        panoya(ilk_yol)
        m = ("%s yeni bir e-postayla açıldı. Alıcı (%s), konu ve metin hazır yazılı.\n\n"
             "Size kalan iki adım:\n"
             "1) E-postada 'Dosya ekle' (ataç) düğmesine basın. Açılan pencerede 'Dosya adı' kutusuna yapıştırın "
             "(Ctrl+V) ve Enter'a basın. Dosyanın tam yolu panoya kopyalandı.\n"
             "2) Gönder'e basın.\n\n" % (C.EPOSTA_YOLU_ADI[yol], kime))
        if yol in ("gmail", "yahoo", "outlookcom"):
            m += ("Tarayıcıda e-posta hesabınız açık değilse önce oturum açın; e-posta sonra hazır gelir.\n\n")
    else:
        panoya("; ".join(adresler))
        m = ("Bu bilgisayarda kendiliğinden açılabilen bir e-posta programı bulunamadı. Kendi e-posta hesabınızdan "
             "(Gmail, Yahoo, MEB e-posta...) şöyle gönderebilirsiniz:\n"
             "1) Yeni bir e-posta açın. Alıcı kutusuna yapıştırın (Ctrl+V): alıcı adresi panoya kopyalandı.\n"
             "2) Konuyu yazın (aşağıda). Aşağıdaki düğmelerle konuyu ve metni de kopyalayabilirsiniz.\n"
             "3) 'Dosya ekle' (ataç) düğmesine basın; 'Dosya yolunu kopyala' düğmesiyle kopyaladığınız yolu "
             "'Dosya adı' kutusuna yapıştırıp Enter'a basın.\n"
             "4) Gönder'e basın.\n\n")
    m += "Alıcı: %s\nKonu: %s\nEklenecek dosya:\n%s" % (
        "; ".join("%s <%s>" % (a["ad"], a["adres"]) for a in alicilar), konu,
        "\n".join(os.path.abspath(x) for x in dosyalar))
    dugmeler = [("Alıcı adresini kopyala", lambda ev: panoya("; ".join(adresler)))]
    for i, x in enumerate(dosyalar):
        etiket = "Dosya yolunu kopyala" if len(dosyalar) == 1 else "%d. dosyanın yolunu kopyala" % (i + 1)
        dugmeler.append((etiket, lambda ev, x=x: panoya(os.path.abspath(x))))
    dugmeler += [("Konuyu kopyala", lambda ev: panoya(konu)), ("Metni kopyala", lambda ev: panoya(govde)),
                 ("Klasörü aç", lambda ev: C.dosyayi_ac(klasor))]
    modal(MetinDialog(parent, "E-postayı tamamlayın", m, dugmeler))


class HataBildirDialog(wx.Dialog):
    """Eksik ya da hata bildirimi: program yöneticisinin iletişim bilgileri ve hata kaydını gönderme."""

    def __init__(self, parent, ana, aciklama=""):
        super().__init__(parent, title="Hata ya da eksik bildir", size=(700, 600),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ana = ana
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label="Programda bir hata ya da eksik gördüyseniz program yöneticisine bildirin:"),
              0, wx.ALL, 8)
        self.bilgi = wx.TextCtrl(self, value=C.yonetici_bilgisi(), style=wx.TE_MULTILINE | wx.TE_READONLY,
                                 size=(-1, 110))
        s.Add(self.bilgi, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        s.Add(wx.StaticText(self, label="Ne oldu? Hangi sayfada, hangi düğmeye bastığınızda ne oldu? Kısaca yazın:"),
              0, wx.LEFT | wx.TOP, 8)
        self.aciklama = wx.TextCtrl(self, value=aciklama, style=wx.TE_MULTILINE)
        s.Add(self.aciklama, 1, wx.EXPAND | wx.ALL, 8)
        self.log = wx.CheckBox(self, label="Hata kaydını (log) da gönder (sorunun bulunmasını kolaylaştırır)")
        self.log.SetValue(True)
        s.Add(self.log, 0, wx.LEFT, 8)
        alt = wx.WrapSizer()
        dugme(self, alt, "E-postayla gönder", self.eposta, "Hata raporu dosya olarak e-postaya eklenir")
        dugme(self, alt, "WhatsApp'tan yaz", self.whatsapp, "Program yöneticisiyle WhatsApp sohbeti açılır")
        dugme(self, alt, "İletişim bilgilerini kopyala", self.kopyala)
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Kapat"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALL, 6)
        self.SetSizer(s)
        self.aciklama.SetFocus()

    def kopyala(self, e):
        if panoya(C.yonetici_bilgisi()):
            mesaj(self, "İletişim bilgileri panoya kopyalandı.")

    def _rapor(self):
        try:
            return C.hata_raporu_olustur(self.ana.veri, self.aciklama.GetValue(), self.log.GetValue())
        except Exception as e:
            hata(self, "Hata raporu hazırlanamadı: %s" % e)
            return None

    def eposta(self, e):
        y = C.YONETICI
        if not y["eposta"]:
            return hata(self, "Program yöneticisinin e-posta adresi programda kayıtlı değil.")
        rapor = self._rapor()
        if not rapor:
            return
        okul = self.ana.veri.ayar("okul_adi") or ""
        konu = "%s %s - hata bildirimi%s" % (C.PROGRAM_ADI, C.SURUM, (" (%s)" % okul) if okul else "")
        govde = ("Merhaba,\n\n%s programında bir sorunla karşılaştım.\n\n%s\n\nHata raporu ektedir.\n\n%s\n%s"
                 % (C.PROGRAM_ADI, self.aciklama.GetValue().strip() or "(Açıklama yazılmadı)",
                    self.ana.veri.ayar("rehber_adi"), okul))
        eposta_ile_gonder(self, self.ana, [rapor], konu, govde,
                          ozel_alicilar=[{"ad": "%s (program yöneticisi)" % (y["ad"] or "Program yöneticisi"),
                                          "adres": y["eposta"], "tur": "Kişi", "ram": False}])

    def whatsapp(self, e):
        tel = C.numara_temizle(C.YONETICI["telefon"])
        if not tel:
            return hata(self, "Program yöneticisinin telefonu programda kayıtlı değil.")
        rapor = self._rapor()
        if not rapor:
            return
        metin = "Merhaba, %s %s programında bir sorun: %s" % (
            C.PROGRAM_ADI, C.SURUM, self.aciklama.GetValue().strip() or "(açıklama)")
        from urllib.parse import quote
        import webbrowser
        if C.whatsapp_kurulu_mu():
            webbrowser.open("whatsapp://send?phone=%s&text=%s" % (tel, quote(metin)))
        else:
            webbrowser.open("https://wa.me/%s?text=%s" % (tel, quote(metin)))
        panoya(os.path.abspath(rapor))
        C.dosyayi_ac(os.path.dirname(rapor))
        mesaj(self, "WhatsApp'ta program yöneticisiyle sohbet açıldı, mesajınız yazılı. Göndermek için Enter'a basın.\n\n"
                    "Hata raporunu da eklemek için: sohbette ataç (Ekle) düğmesine basıp 'Belge'yi seçin, 'Dosya adı' "
                    "kutusuna yapıştırın (Ctrl+V) ve Enter'a basın. Raporun tam yolu panoya kopyalandı:\n%s" % rapor)


class YoneticiBilgiDialog(wx.Dialog):
    """Yalnız geliştirici (py) kipinde: program yöneticisinin iletişim bilgilerini girer; bilgiler Program
    klasöründeki yonetici.json'a yazılır ve yayımlanınca herkesin programına gider."""

    def __init__(self, parent):
        super().__init__(parent, title="Program yöneticisi bilgileri")
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label="Bu bilgiler 'Hata ya da eksik bildir' penceresinde herkese görünür."),
              0, wx.ALL, 8)
        self.alanlar = {}
        for k, ad in C.YONETICI_ALANLARI:
            self.alanlar[k] = etiketli(self, s, ad + ":", lambda k=k: wx.TextCtrl(self, value=C.YONETICI[k]),
                                       genislik=340)
        alt = wx.BoxSizer(wx.HORIZONTAL)
        tamam = wx.Button(self, wx.ID_OK, "Kaydet")
        tamam.Bind(wx.EVT_BUTTON, self._tamam)
        alt.Add(tamam, 0, wx.ALL, 3)
        alt.Add(wx.Button(self, wx.ID_CANCEL, "Vazgeç"), 0, wx.ALL, 3)
        s.Add(alt, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizerAndFit(s)
        self.alanlar["ad"].SetFocus()

    def _tamam(self, e):
        ep = self.alanlar["eposta"].GetValue().strip()
        if ep and not C.eposta_gecerli_mi(ep):
            hata(self, "E-posta adresi hatalı görünüyor.")
            return self.alanlar["eposta"].SetFocus()
        try:
            C.yonetici_kaydet({k: t.GetValue() for k, t in self.alanlar.items()})
        except OSError as h:
            return hata(self, "Kaydedilemedi: %s" % h)
        mesaj(self, "Kaydedildi. Bir sonraki yayımla bütün kullanıcıların programına gider.")
        if self.IsModal():
            self.EndModal(wx.ID_OK)


def hata_bildir(parent, ana, aciklama=""):
    modal(HataBildirDialog(parent, ana, aciklama))


def dosya_secip_eposta(parent, ana):
    """Dosya menüsü: herhangi bir dosyayı (ya da dosyaları) e-postayla gönderir."""
    with wx.FileDialog(parent, "E-postayla gönderilecek dosyaları seçin (birden çok seçebilirsiniz)",
                       defaultDir=ana.veri.yollar.ciktilar, wildcard="Tüm dosyalar (*.*)|*.*",
                       style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE) as fd:
        if fd.ShowModal() != wx.ID_OK:
            return
        dosyalar = fd.GetPaths()
    okul = ana.veri.ayar("okul_adi") or ""
    konu = os.path.splitext(os.path.basename(dosyalar[0]))[0] if len(dosyalar) == 1 else "%s - Dosyalar" % (okul or "Okul")
    govde = ("Merhaba,\n\nEkte gönderiyorum.\n\nİyi çalışmalar dilerim.\n\n%s\nRehber Öğretmen\n%s"
             % (ana.veri.ayar("rehber_adi"), okul))
    eposta_ile_gonder(parent, ana, dosyalar, konu, govde)


# ================================================================
# RİBA OKUL SONUÇ ÇİZELGESİ
# ================================================================
class OzelHedefDialog(wx.Dialog):
    """Okulun özel hedeflerini rehber öğretmene yazdırır (yönerge: en yüksek puanlı hedefler ile yıl içindeki
    gözlem ve görüşme sonuçları birlikte değerlendirilir)."""

    def __init__(self, parent, kademe, siralama):
        super().__init__(parent, title="Okulun özel hedefleri - %s" % kademe, size=(720, 560),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        st = wx.StaticText(self, label=(
            "Yönergeye göre okulun özel hedeflerini siz belirlersiniz: en yüksek puanı alan hedefler ile yıl içinde "
            "gözlem ve görüşmelerden elde ettiğiniz sonuçları birlikte değerlendirin. Yazdıklarınız okul sonuç "
            "çizelgesinin Yönerge sayfasındaki 'OKULUN ÖZEL HEDEFLERİ' tablosuna işlenir. Boş bırakırsanız tablo "
            "boş kalır, sonra Excel'de yazabilirsiniz."))
        st.Wrap(680)
        s.Add(st, 0, wx.ALL, 8)
        s.Add(wx.StaticText(self, label="Okulun en yüksek puanlı hedefleri (ortalama ASP):"), 0, wx.LEFT | wx.TOP, 8)
        metin = "\n".join("%d. %s (%.2f)" % (i + 1, ad, puan) for i, (ad, puan) in enumerate(siralama[:10]))
        self.liste = wx.TextCtrl(self, value=metin, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 190))
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        self.alanlar = []
        for i in range(2):
            s.Add(wx.StaticText(self, label="%d. özel hedef:" % (i + 1)), 0, wx.LEFT | wx.TOP, 8)
            t = wx.TextCtrl(self, value=siralama[i][0] if i < len(siralama) else "")
            s.Add(t, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
            self.alanlar.append(t)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.liste.SetFocus()

    def degerler(self):
        return [t.GetValue().strip() for t in self.alanlar]


def riba_dosya_secerek(parent, ana, toplama=None):
    """Toplama olmadan da çalışır: rehber öğretmen sınıf çizelgesi dosyalarını kendisi seçer."""
    with wx.FileDialog(parent, "RİBA sınıf sonuç çizelgelerini seçin (birden çok dosya seçebilirsiniz)",
                       defaultDir=C.indirilenler_klasoru(), wildcard="Excel (*.xlsx)|*.xlsx",
                       style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST) as fd:
        if fd.ShowModal() != wx.ID_OK:
            return
        yollar = fd.GetPaths()
    dosyalar = [(R.sube_tahmin(y), y) for y in yollar]
    riba_okul_sonucu(parent, ana, dosyalar, toplama)


def riba_okul_sonucu(parent, ana, dosyalar, toplama=None):
    """dosyalar: [(şube adı, sınıf çizelgesi yolu)]. Çizelgeleri okur, denetler, okul sonuç çizelgesini oluşturur."""
    veri = ana.veri

    def bitince(sonuclar, iptal):
        if iptal:
            return
        _riba_devam(parent, ana, veri, sonuclar, toplama)
    ArkaPlanIsi(parent, "RİBA sınıf çizelgeleri okunuyor", dosyalar, lambda o: R.sinif_cizelgesi_oku(o[1]),
                lambda o: "%s (%s)" % (o[0], os.path.basename(o[1])), bitince)


def _riba_devam(parent, ana, veri, sonuclar, toplama):
    gruplar, rapor, disarida = {}, [], []
    for (sube, yol), d, hata_ in sorted(sonuclar, key=lambda x: C.sube_sira_anahtari(x[0][0])):
        ad = os.path.basename(yol)
        if hata_ is not None:
            disarida.append("%s: dosya okunamadı (%s)" % (sube, hata_))
            continue
        kisi = ", ".join("%d %s" % (b["kisi"], R.GRUP_ADLARI[g]) for g, b in d["gruplar"].items())
        satir = "%s (%s, %s): %s" % (sube, d["kademe"] or "kademe anlaşılamadı", ad, kisi)
        if d["sorunlar"]:
            satir += "\n   - " + "\n   - ".join(d["sorunlar"])
        rapor.append(satir)
        if d["hesaplanamadi"] or not d["kademe"]:
            disarida.append("%s: %s" % (sube, "ASP hesaplanamadığı için okul sonucuna katılmadı" if d["hesaplanamadi"]
                                        else "kademesi anlaşılamadı"))
            continue
        gruplar.setdefault(d["kademe"], []).append((sube, d))
    metin = "Okunan sınıf çizelgeleri:\n\n" + ("\n\n".join(rapor) if rapor else "(yok)")
    if disarida:
        metin += "\n\nOKUL SONUCUNA KATILMAYANLAR:\n" + "\n".join(disarida)
    if not gruplar:
        modal(MetinDialog(parent, "RİBA okul sonucu", metin + "\n\nOkul sonuç çizelgesi oluşturulacak geçerli sınıf "
                                                              "çizelgesi yok."))
        return
    metin += "\n\nOluşturulacak okul sonuç çizelgesi: " + ", ".join(
        "%s (%d sınıf)" % (k, len(v)) for k, v in gruplar.items())
    metin += ("\n\nHatalı giriş ya da boş sayfa uyarısı olan sınıfları düzeltmek isterseniz bu pencereyi kapatıp "
              "'Hayır' deyin, dosyayı düzeltip yeniden deneyin.")
    modal(MetinDialog(parent, "RİBA sınıf çizelgeleri denetimi", metin))
    if not evet_mi(parent, "Okul sonuç çizelgesi oluşturulsun mu?"):
        return
    okul = veri.ayar("okul_adi") or "Okul"
    olusan, ozet = [], []
    for kademe, siniflar in gruplar.items():
        bsy = wx.BusyInfo("RİBA %s Okul Sonuç Çizelgesi hazırlanıyor..." % kademe, parent)
        try:
            sablon = C.riba_okul_sablonu(veri, kademe)
            bilgi = R.okul_sablonu_incele(sablon)
        except Exception as e:
            del bsy
            hata(parent, "RİBA %s Okul Sonuç Çizelgesi alınamadı: %s\n\nForm Kütüphanesi'nden ÖRGM form "
                         "haritasını kullanarak indirmeyi deneyin." % (kademe, C.indirme_hatasi_aciklamasi(e)))
            continue
        del bsy
        uygun = []
        for sube, d in siniflar:
            tamam, neden = R.hedefler_uyumlu_mu(d["hedefler"], bilgi["satirlar"])
            if tamam:
                uygun.append((sube, d))
            else:
                hata(parent, "%s şubesinin çizelgesi okul çizelgesiyle uyuşmuyor, katılmadı.\n%s\n\nBu genellikle "
                             "eski yıla ait bir çizelge kullanıldığında olur." % (sube, neden))
        if not uygun:
            continue
        if len(uygun) > len(bilgi["sinif_sutunlari"]):
            hata(parent, "Resmi okul çizelgesinde en fazla %d sınıf için yer var; %s için %d sınıf var. İlk %d sınıf "
                         "alınacak." % (len(bilgi["sinif_sutunlari"]), kademe, len(uygun), len(bilgi["sinif_sutunlari"])))
            uygun = uygun[:len(bilgi["sinif_sutunlari"])]
        puanlar = [(sube, [p for _, p in d["hedefler"]]) for sube, d in uygun]
        on = R.okul_sonucu_hesapla(puanlar, len(bilgi["satirlar"]))
        siralama = sorted([(bilgi["satirlar"][i][1], o) for i, (o, _) in enumerate(on) if o is not None],
                          key=lambda x: -x[1])
        with OzelHedefDialog(parent, kademe, siralama) as od:
            if od.ShowModal() != wx.ID_OK:
                continue
            ozel = od.degerler()
        try:
            PD.riba_hedeflerini_kaydet(veri, ozel)  # yıllık plan kontrolünde özel hedeflerle karşılaştırılır
        except Exception as e:
            C.log_yaz("RİBA özel hedefleri saklanamadı: %s" % e, "UYARI")
        dosya_adi = C.dosya_adi_temizle("%s RİBA %s Okul Sonuç Çizelgesi %s.xlsx" % (okul, kademe, C.egitim_yili()))
        with wx.FileDialog(parent, "RAM'e gönderilecek %s RİBA okul sonuç çizelgesini nereye kaydedeyim?" % kademe,
                           defaultDir=C.masaustu_klasoru(), defaultFile=dosya_adi, wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
            if fd.ShowModal() != wx.ID_OK:
                continue
            hedef = fd.GetPath()
        if not hedef.lower().endswith(".xlsx"):
            hedef += ".xlsx"
        try:
            sonuc = R.okul_cizelgesi_yaz(sablon, hedef, puanlar, ozel)
        except PermissionError:
            hata(parent, "Bu dosya Excel'de açık. Kapatıp yeniden deneyin.")
            continue
        except Exception as e:
            C.log_yaz("RİBA okul çizelgesi yazılamadı: %s" % traceback.format_exc(), "HATA")
            hata(parent, "Okul sonuç çizelgesi yazılamadı: %s" % e)
            continue
        try:
            shutil.copy2(hedef, os.path.join(veri.yollar.ciktilar, os.path.basename(hedef)))
        except Exception:
            pass
        olusan.append(hedef)
        ilk = "\n".join("   %d. %s (%.2f)" % (i + 1, a, o) for i, (a, o) in enumerate(sonuc["siralama"][:5]))
        ozet.append("%s RİBA Okul Sonuç Çizelgesi (%d sınıf: %s)\n%s\n   Okulun en yüksek puanlı hedefleri:\n%s%s" % (
            kademe, len(uygun), ", ".join(s for s, _ in uygun), hedef, ilk,
            ("\n   Özel hedefler: " + "; ".join(o for o in ozel if o)) if any(ozel) else
            "\n   Özel hedefler yazılmadı; Excel'de Yönerge sayfasındaki tabloya yazabilirsiniz."))
    if not olusan:
        return
    m = "RAM'e gönderilecek RİBA okul sonuç çizelgesi hazırlandı.\n\n" + "\n\n".join(ozet)
    if disarida:
        m += "\n\nDİKKAT, okul sonucuna katılmayan sınıflar:\n" + "\n".join(disarida)
    m += ("\n\nOrtalama ve sıra, resmi çizelgenin kendi formülleriyle Excel'de yeniden hesaplanır. Aşağıdaki "
          "düğmelerle dosyayı açabilir ya da RAM'e veya başka bir kişi ya da kuruma e-postayla gönderebilirsiniz.")
    konu = "%s RİBA Okul Sonuç Çizelgesi %s" % (okul, C.egitim_yili())
    govde = ("Sayın Yetkili,\n\n%s %s eğitim öğretim yılı RİBA okul sonuç çizelgesi ektedir.\n\nBilgilerinize arz "
             "ederim.\n\n%s\nRehber Öğretmen\n%s" % (okul, C.egitim_yili(), veri.ayar("rehber_adi"), okul))
    modal(MetinDialog(parent, "RİBA okul sonuç çizelgesi", m, [
        ("Dosyayı aç", lambda ev: [C.dosyayi_ac(y) for y in olusan]),
        ("Klasörü aç", lambda ev: C.dosyayi_ac(os.path.dirname(olusan[0]))),
        ("E-postayla gönder (RAM ya da başka yere)...", lambda ev: ana.toplama.rama_eposta(toplama, olusan, [], konu, govde)),
    ]))



def riba_google_al(parent, ana):
    """Google Forms'tan indirilen RİBA yanıt dosyalarını okuyup her şube için resmi sınıf çizelgesini doldurur."""
    with wx.FileDialog(parent, "Google Forms'tan indirdiğiniz RİBA yanıt dosyalarını seçin (öğrenci, veli, öğretmen; "
                               "birden çok seçebilirsiniz)", defaultDir=C.indirilenler_klasoru(),
                       wildcard="Yanıt dosyaları (*.csv;*.xlsx)|*.csv;*.xlsx|Tüm dosyalar (*.*)|*.*",
                       style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST) as fd:
        if fd.ShowModal() != wx.ID_OK:
            return
        yollar = fd.GetPaths()

    def bitince(sonuclar, iptal):
        if not iptal:
            _riba_google_devam(parent, ana, sonuclar)
    ArkaPlanIsi(parent, "Google Forms yanıtları okunuyor", yollar, R.google_yanitlari_oku, os.path.basename, bitince)


def _riba_google_devam(parent, ana, sonuclar):
    veri = ana.veri
    kayitli = {C.katla(s["ad"]): s for s in veri.subeler()}
    rapor, okunan = [], []
    for yol, d, hata_ in sonuclar:
        ad = os.path.basename(yol)
        if hata_ is not None:
            rapor.append("%s: OKUNAMADI. %s" % (ad, hata_))
            continue
        okunan.append(d)
        say = {}
        for y in d["yanitlar"]:
            say[y["sube"]] = say.get(y["sube"], 0) + 1
        satir = "%s\n   RİBA %s %s formu, %d yanıt" % (ad, d["kademe"], d["grup"], len(d["yanitlar"]))
        parcalar = []
        for sb in sorted(say, key=C.sube_sira_anahtari):
            k = kayitli.get(C.katla(sb))
            ek = ""
            if k and k.get("mevcut") and d["grup"] in ("Öğrenci", "Veli"):
                oran = 100.0 * say[sb] / k["mevcut"]
                ek = " (mevcudun yüzde %d kadarı%s)" % (round(oran), "; yüzde 30'un altında" if oran < 30 else "")
            elif kayitli and not k:
                ek = " (Okul Bilgileri'nde böyle bir şube kayıtlı değil)"
            parcalar.append("%s: %d%s" % (sb, say[sb], ek))
        satir += "\n   " + "\n   ".join(parcalar)
        eksikli = [y for y in d["yanitlar"] if y["eksik"]]
        if eksikli:
            satir += "\n   Boş bırakılmış maddesi olan yanıt: %d (boş maddeler çizelgede boş kalır)" % len(eksikli)
        tuhaf = sorted({y["ham_sube"] for y in d["yanitlar"]
                        if y["ham_sube"] and not re.match(r"^(\d{1,2}-[A-ZÇĞİÖŞÜ]|Anasınıfı)", y["sube"])})
        if tuhaf:
            satir += "\n   Anlaşılamayan şube yazımları (olduğu gibi alındı): %s" % ", ".join(tuhaf[:10])
        for u in d["uyarilar"]:
            satir += "\n   - " + u
        rapor.append(satir)
    if not okunan:
        modal(MetinDialog(parent, "RİBA Google Forms yanıtları", "\n\n".join(rapor)))
        return
    # kademe -> şube -> grup -> [seçimler]
    plan = {}
    for d in okunan:
        for y in d["yanitlar"]:
            plan.setdefault(d["kademe"], {}).setdefault(y["sube"], {}).setdefault(d["grup"], []).extend([y["secim"]])
    ozet = []
    for kademe, subeler in plan.items():
        gruplar = sorted({g for sg in subeler.values() for g in sg})
        ozet.append("%s: %d şube (%s)" % (kademe, len(subeler), ", ".join(gruplar)))
        beklenen = ["Veli", "Öğretmen"] if kademe == "Okul Öncesi" else ["Öğrenci", "Veli", "Öğretmen"]
        for sb in sorted(subeler, key=C.sube_sira_anahtari):
            eksik = [g for g in beklenen if g not in subeler[sb]]
            if eksik:
                not_ = " (ilkokulda öğrenci formu yalnız 3. ve 4. sınıflara uygulanır)" if (
                    kademe == "İlkokul" and eksik == ["Öğrenci"]) else ""
                ozet.append("   %s şubesinde %s yanıtı yok%s." % (sb, " ve ".join(e.lower() for e in eksik), not_))
    metin = ("Okunan dosyalar:\n\n" + "\n\n".join(rapor) + "\n\nHazırlanacak resmi sınıf sonuç çizelgeleri:\n" +
             "\n".join(ozet) + "\n\nŞube adları yanlış yazılmış yanıtlar ayrı bir 'şube' gibi görünür; öyle bir durum "
                               "varsa Google Formlar'daki yanıt tablosunda düzeltip dosyayı yeniden indirebilirsiniz.")
    modal(MetinDialog(parent, "RİBA Google Forms yanıtları", metin))
    if not evet_mi(parent, "Her şube için resmi RİBA sınıf sonuç çizelgesi hazırlansın mı?"):
        return
    klasor = os.path.join(veri.yollar.ciktilar, "RİBA Sınıf Çizelgeleri %s" % C.egitim_yili())
    os.makedirs(klasor, exist_ok=True)
    olusan, hatalar_ = [], []
    for kademe, subeler in plan.items():
        bsy = wx.BusyInfo("RİBA %s sınıf çizelgeleri hazırlanıyor..." % kademe, parent)
        try:
            sablon = C.riba_sablonu(veri, kademe, "Sınıf")
        except Exception as e:
            del bsy
            hata(parent, "RİBA %s Sınıf Sonuç Çizelgesi alınamadı: %s" % (kademe, C.indirme_hatasi_aciklamasi(e)))
            continue
        for sb in sorted(subeler, key=C.sube_sira_anahtari):
            hedef = os.path.join(klasor, C.dosya_adi_temizle("%s RİBA %s Sınıf Sonuç Çizelgesi.xlsx" % (sb, kademe)))
            try:
                sonuc = R.sinif_cizelgesi_doldur(sablon, hedef, subeler[sb])
                olusan.append((sb, hedef))
                for g, n in sonuc["tasan"].items():
                    hatalar_.append("%s %s: çizelgede 69 kişilik yer var, %d yanıt alınamadı." % (sb, g.lower(), n))
            except PermissionError:
                hatalar_.append("%s: dosya Excel'de açık, yazılamadı." % sb)
            except Exception as e:
                C.log_yaz("RİBA sınıf çizelgesi yazılamadı: %s" % traceback.format_exc(), "HATA")
                hatalar_.append("%s: %s" % (sb, e))
        del bsy
    if not olusan:
        hata(parent, "Çizelge hazırlanamadı.\n" + "\n".join(hatalar_))
        return
    m = "%d şube için resmi RİBA sınıf sonuç çizelgesi hazırlandı:\n%s\n\nKlasör: %s" % (
        len(olusan), "\n".join("   " + os.path.basename(h) for _, h in olusan), klasor)
    if hatalar_:
        m += "\n\nSORUNLAR:\n" + "\n".join(hatalar_)
    m += ("\n\nÇizelgelerde her yanıt bir satırdır; seçilen seçeneğe 1, diğerine 0 yazıldı. Kâğıtla toplanan "
          "yanıtlarınız da varsa ilgili şubenin çizelgesini açıp boş satırlara ekleyebilirsiniz.")
    modal(MetinDialog(parent, "RİBA sınıf çizelgeleri", m, [
        ("Klasörü aç", lambda ev: C.dosyayi_ac(klasor))]))
    if evet_mi(parent, "Bu çizelgelerden RAM'e gönderilecek RİBA okul sonuç çizelgesini şimdi oluşturayım mı?"):
        riba_okul_sonucu(parent, ana, olusan)


class GoogleSablonDialog(wx.Dialog):
    """RİBA Google Form şablonlarının 'kopyasını oluştur' bağlantıları."""

    def __init__(self, parent):
        from oft_riba_maddeler import GOOGLE_FORM_SABLONLARI as S
        super().__init__(parent, title="RİBA Google Form şablonları", size=(760, 640),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.kayitlar = [(k, S[k]) for k in sorted(S, key=lambda x: (R.KADEMELER.index(x.split("|")[0])
                                                                    if x.split("|")[0] in R.KADEMELER else 9, x))]
        s = wx.BoxSizer(wx.VERTICAL)
        from oft_kilavuz import RIBA_GOOGLE_ACIKLAMA
        s.Add(wx.StaticText(self, label="&Şablonlar (birini seçip Kopyasını oluştur'a basın):"), 0, wx.LEFT | wx.TOP, 8)
        self.liste = wx.ListBox(self, choices=["RİBA %s %s Formu" % tuple(k.split("|")) for k, _ in self.kayitlar])
        s.Add(self.liste, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        s.Add(wx.StaticText(self, label="&Nasıl kullanılır:"), 0, wx.LEFT | wx.TOP, 8)
        self.aciklama = wx.TextCtrl(self, value=RIBA_GOOGLE_ACIKLAMA, style=wx.TE_MULTILINE | wx.TE_READONLY,
                                    size=(-1, 220))
        s.Add(self.aciklama, 2, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        if not self.kayitlar:
            s.Add(wx.StaticText(self, label="Şablon bağlantıları henüz eklenmedi."), 0, wx.ALL, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        b1 = wx.Button(self, label="&Kopyasını oluştur (tarayıcıda aç)")
        b2 = wx.Button(self, label="&Bağlantıyı panoya kopyala")
        b4 = wx.Button(self, label="&Açıklamayı panoya kopyala")
        b3 = wx.Button(self, wx.ID_CLOSE, "&Kapat")
        for b in (b1, b2, b4, b3):
            d.Add(b, 0, wx.ALL, 4)
        s.Add(d, 0, wx.ALL, 4)
        self.SetSizer(s)
        b1.Bind(wx.EVT_BUTTON, self.ac)
        b2.Bind(wx.EVT_BUTTON, self.kopyala)
        b4.Bind(wx.EVT_BUTTON, self.aciklama_kopyala)
        b3.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.liste.Bind(wx.EVT_LISTBOX_DCLICK, self.ac)
        if self.kayitlar:
            self.liste.SetSelection(0)
        self.liste.SetFocus()

    def _secili(self):
        i = self.liste.GetSelection()
        return self.kayitlar[i][1] if i != wx.NOT_FOUND else None

    def ac(self, e):
        u = self._secili()
        if u:
            import webbrowser
            webbrowser.open(u)

    def aciklama_kopyala(self, e):
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(self.aciklama.GetValue()))
            wx.TheClipboard.Close()
            mesaj(self, "Açıklama panoya kopyalandı. WhatsApp ya da e-postaya yapıştırabilirsiniz.")

    def kopyala(self, e):
        u = self._secili()
        if u and wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(u))
            wx.TheClipboard.Close()
            mesaj(self, "Bağlantı panoya kopyalandı. WhatsApp ya da e-postayla paylaşabilirsiniz.")



class YayimlaDialog(wx.Dialog):
    """Yeni sürüm numarası ve sürüm notlarını sorar."""

    def __init__(self, parent, bilgi):
        super().__init__(parent, title="GitHub'a yükle - yeni sürüm", size=(720, 600),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        ust = ("GitHub'daki sürüm: %s\nDeğişen dosyalar (%d):\n%s" % (
            bilgi["github_surum"], len(bilgi["degisen"]),
            "\n".join("  " + d for d in bilgi["degisen"]) or "  (yok)"))
        s.Add(wx.StaticText(self, label="&Değişiklikler:"), 0, wx.LEFT | wx.TOP, 8)
        bilgi_kutusu = wx.TextCtrl(self, value=ust, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 130))
        s.Add(bilgi_kutusu, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        s.Add(wx.StaticText(self, label="Yeni &sürüm numarası:"), 0, wx.LEFT | wx.TOP, 8)
        self.surum = wx.TextCtrl(self, value=bilgi["onerilen"])
        s.Add(self.surum, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        s.Add(wx.StaticText(self, label="&Yenilikler (her satıra bir madde; programın açılışında öğretmenlere "
                                        "gösterilir):"), 0, wx.LEFT | wx.TOP, 8)
        self.notlar = wx.TextCtrl(self, value="\n".join(bilgi["notlar"]), style=wx.TE_MULTILINE, size=(-1, 200))
        s.Add(self.notlar, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        d = self.CreateButtonSizer(wx.OK | wx.CANCEL)
        self.FindWindowById(wx.ID_OK).SetLabel("&Yayımla")
        s.Add(d, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.bilgi = bilgi
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.notlar.SetFocus() if not bilgi["notlar"] else bilgi_kutusu.SetFocus()

    def degerler(self):
        maddeler = [m.strip().lstrip("-").strip() for m in self.notlar.GetValue().splitlines() if m.strip()]
        return self.surum.GetValue().strip(), maddeler

    def tamam(self, e):
        surum, maddeler = self.degerler()
        if not re.match(r"^\d+\.\d+\.\d+$", surum):
            return hata(self, "Sürüm numarası 1.3.2 biçiminde olmalı.")
        if YA.sayi(surum) <= YA.sayi(self.bilgi["github_surum"]):
            return hata(self, "Yeni sürüm numarası GitHub'daki sürümden (%s) büyük olmalı." % self.bilgi["github_surum"])
        if not maddeler:
            return hata(self, "Yenilikler kutusuna en az bir madde yazın; öğretmenler açılışta bunu görür.")
        e.Skip()


# ================================================================
# GÖNDERİM GEÇMİŞİ SAYFASI
# ================================================================
class GecmisSayfasi(wx.Panel):
    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        s = wx.BoxSizer(wx.VERTICAL)
        ust = wx.BoxSizer(wx.HORIZONTAL)
        self.f_ogr = self._secim(ust, "Alıcı:", ["Tümü"])
        self.f_tur = self._secim(ust, "Mesaj türü:", ["Tümü"])
        self.f_sonuc = self._secim(ust, "Sonuç:", ["Tümü", "Başarılı olanlar", "Sorunlu olanlar"])
        dugme(self, ust, "Raporu Excel'de aç", self.rapor)
        s.Add(ust, 0, wx.ALL, 4)
        self.liste = liste_olustur(self, [("Tarih", 170), ("Alıcı", 150), ("Şube / görev", 90), ("Form", 180),
                                          ("Tür", 100), ("Sonuç", 190), ("Açıklama", 250)], tekli=True)
        self.liste.Bind(wx.EVT_LIST_ITEM_SELECTED, self.secildi)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        s.Add(wx.StaticText(self, label="Gönderilen mesaj:"), 0, wx.LEFT, 8)
        self.metin = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 110))
        s.Add(self.metin, 0, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(s)
        self.yenile()

    def _secim(self, sizer, etiket, secenekler):
        sizer.Add(wx.StaticText(self, label=etiket), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        c = wx.Choice(self, choices=secenekler)
        c.SetSelection(0)
        c.Bind(wx.EVT_CHOICE, lambda e: self.yenile(False))
        sizer.Add(c, 0, wx.ALL, 4)
        return c

    def yenile(self, ogretmenleri_yenile=True):
        tum = self.veri.gonderimler()
        if ogretmenleri_yenile:
            eski = self.f_ogr.GetStringSelection()
            adlar = sorted({g["ogretmen"] for g in tum if g["ogretmen"]})
            self.f_ogr.Set(["Tümü"] + adlar)
            self.f_ogr.SetStringSelection(eski if eski in adlar else "Tümü")
            eski_tur = self.f_tur.GetStringSelection()
            turler = sorted({g["tur"] for g in tum if g["tur"]} | {"Hatırlatma", "Form gönderimi", "Duyuru"})
            self.f_tur.Set(["Tümü"] + turler)
            self.f_tur.SetStringSelection(eski_tur if eski_tur in turler else "Tümü")
        o = self.f_ogr.GetStringSelection()
        tur = self.f_tur.GetStringSelection()
        sn = self.f_sonuc.GetSelection()
        self.kayitlar = [g for g in tum if (o == "Tümü" or g["ogretmen"] == o) and (tur == "Tümü" or g["tur"] == tur)
                         and (sn == 0 or (sn == 1 and g["sonuc"] == "BAŞARILI") or (sn == 2 and g["sonuc"] != "BAŞARILI"))]
        satir_doldur(self.liste, [(C.okunur_tarih(g["tarih"]), g["ogretmen"], g["sube"], g["form"], g["tur"],
                                   C.SONUC_ACIKLAMALARI.get(g["sonuc"], g["sonuc"]), g["aciklama"]) for g in self.kayitlar])
        for i, g in enumerate(self.kayitlar):
            if g["sonuc"] == "BAŞARILI":
                self.liste.SetItemBackgroundColour(i, RENK_TESLIM)
            elif g["sonuc"] in ("HATALI", "ATLANDI"):
                self.liste.SetItemBackgroundColour(i, RENK_GECIKTI)
            else:
                self.liste.SetItemBackgroundColour(i, RENK_BEKLIYOR)
        self.metin.SetValue("")

    def secildi(self, e):
        g = self.kayitlar[e.GetIndex()]
        self.metin.SetValue("%s\n\nDosya: %s\nMesaj durumu: %s\nDosya durumu: %s\nTelefon: %s" % (
            g["mesaj"], g["dosya"], g["mesaj_durumu"], g["dosya_durumu"], C.numara_goster(g["telefon"])))

    def rapor(self, e):
        yol, h = C.excel_rapor_yaz(self.veri)
        if h:
            return hata(self, h)
        C.dosyayi_ac(yol)


# ================================================================
# YEDEKLEME SAYFASI
# ================================================================
TASIMA_ACIKLAMASI = (
    "Programı okuldaki ve evdeki bilgisayarınızda kullanabilirsiniz. Bilgiler internete gönderilmez; bir taşıma "
    "dosyasıyla elden taşınır:\n"
    "1. Okuldan çıkarken 'Taşıma dosyası oluştur'a basın ve dosyayı flash belleğe ya da kendi e-postanıza kaydedin. "
    "Dosya şifrelidir; kaybolsa da şifre olmadan açılmaz.\n"
    "2. Evdeki bilgisayara programı kurun, 'Taşıma dosyasını yükle' ile dosyayı seçip şifreyi yazın. "
    "Okuldaki bütün bilgileriniz gelir.\n"
    "3. Evde çalıştıktan sonra yine 'Taşıma dosyası oluştur', okulda 'Taşıma dosyasını yükle'. Böylece iki bilgisayar "
    "hep aynı bilgilerle çalışır.\n"
    "Program hangi bilgisayarda en son değişiklik yapıldığını izler: eski bir dosyayı yeni bilgilerin üzerine "
    "yüklemek isterseniz ya da bu bilgisayarda taşınmamış değişiklikler varsa sizi uyarır. Her yüklemeden önce şu "
    "anki bilgilerin yedeği alınır. Bu bilgisayara özgü ayarlar (yedek yeri, Windows açılınca başlama, WhatsApp "
    "hatırlatması) değişmez.")


def tasima_durum_metni(veri, y):
    d = y.tasima_durumu()
    if not d["son_paket"]:
        return "Bu bilgisayarda henüz taşıma dosyası oluşturulmadı ya da yüklenmedi."
    m = "Son taşıma: %s, taşıma dosyası %s (%s)." % (
        C.okunur_tarih(d["tarih"]) if d["tarih"] else "-",
        "bu bilgisayarda oluşturuldu" if d["tur"] == "olusturuldu" else "bu bilgisayara yüklendi",
        d["cihaz"] or "-")
    if d["degisiklik"]:
        m += (" O zamandan beri bu bilgisayarda değişiklik yapıldı (ilk değişiklik %s). Diğer bilgisayarda çalışacaksanız "
              "yeni taşıma dosyası oluşturun." % C.okunur_tarih(d["degisiklik"]))
    else:
        m += " O zamandan beri bu bilgisayarda değişiklik yapılmadı."
    return m


def tasima_sifresi_sor(parent, veri, yeni=False):
    """Kayıtlı taşıma şifresi yoksa (ya da yeni isteniyorsa) iki kez sorar ve kaydeder. Dönüş: şifre ya da None."""
    kayitli = veri.ayar("tasima_sifre")
    if kayitli and not yeni:
        return kayitli
    while True:
        with wx.PasswordEntryDialog(parent, "Taşıma dosyası için bir şifre belirleyin (en az 4 karakter). Diğer "
                                            "bilgisayarda dosyayı açarken bu şifreyi yazacaksınız:",
                                    "Taşıma şifresi") as pd:
            if pd.ShowModal() != wx.ID_OK:
                return None
            s1 = pd.GetValue()
        if len(s1) < 4:
            hata(parent, "Şifre en az 4 karakter olmalı.")
            continue
        with wx.PasswordEntryDialog(parent, "Şifreyi bir kez daha yazın:", "Taşıma şifresi") as pd:
            if pd.ShowModal() != wx.ID_OK:
                return None
            s2 = pd.GetValue()
        if s1 != s2:
            hata(parent, "İki şifre aynı değil, yeniden deneyin.")
            continue
        veri.ayar_yaz("tasima_sifre", s1)
        return s1


def tasima_dosyasi_olustur(parent, ana):
    veri, y = ana.veri, ana.yedekleyici
    sifre = tasima_sifresi_sor(parent, veri)
    if not sifre:
        return False
    ad = C.dosya_adi_temizle("Rehberlik İş Takip Taşıma - %s - %s.zip" % (
        veri.ayar("okul_adi") or "okul", datetime.datetime.now().strftime("%d.%m.%Y %H.%M")))
    with wx.FileDialog(parent, "Taşıma dosyasını nereye kaydedeyim? (flash bellek ya da bir klasör)", defaultFile=ad,
                       defaultDir=C.masaustu_klasoru(), wildcard="Taşıma dosyası (*.zip)|*.zip",
                       style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
        if fd.ShowModal() != wx.ID_OK:
            return False
        hedef = fd.GetPath()
    if not hedef.lower().endswith(".zip"):
        hedef += ".zip"
    wx.BeginBusyCursor()
    try:
        y.tasima_olustur(hedef, sifre)
    except Exception as ex:
        C.log_yaz("Taşıma dosyası oluşturulamadı: %s" % traceback.format_exc(), "HATA")
        hata(parent, "Taşıma dosyası oluşturulamadı: %s" % ex)
        return False
    finally:
        wx.EndBusyCursor()
    ana.yedek.yenile()
    mesaj(parent, "Taşıma dosyası oluşturuldu:\n%s\n\nDiğer bilgisayarda programı açıp Yedekleme sayfasında "
                  "'Taşıma dosyasını yükle'ye basın ve bu dosyayı seçin. Şifre: taşıma şifreniz.\n\n"
                  "Dosyayı kendinize e-postayla da gönderebilirsiniz; şifreli olduğu için güvenlidir." % hedef)
    return True


def tasima_dosyasini_yukle(parent, ana, yol=None, sifre=None, bilgi=None):
    veri, y = ana.veri, ana.yedekleyici
    if not yol:
        with wx.FileDialog(parent, "Diğer bilgisayarda oluşturduğunuz taşıma dosyasını seçin",
                           wildcard="Taşıma dosyası (*.zip)|*.zip", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return False
            yol = fd.GetPath()
    if bilgi is None:
        denenecek = [s for s in (sifre, veri.ayar("tasima_sifre")) if s]
        for s_ in denenecek:
            try:
                bilgi = y.tasima_bilgisi(yol, s_)
                sifre = s_
                break
            except RuntimeError:
                continue
            except Exception as ex:
                return hata(parent, "Dosya açılamadı: %s" % ex)
        while bilgi is None:
            with wx.PasswordEntryDialog(parent, "Taşıma dosyasının şifresini yazın:", "Taşıma şifresi") as pd:
                if pd.ShowModal() != wx.ID_OK:
                    return False
                sifre = pd.GetValue()
            try:
                bilgi = y.tasima_bilgisi(yol, sifre)
                if bilgi is None:
                    return hata(parent, "Bu dosya bir taşıma dosyası değil. Yedekleri 'Yedekten geri yükle' ile "
                                        "açabilirsiniz.")
            except RuntimeError:
                hata(parent, "Şifre yanlış. Yeniden deneyin.")
            except Exception as ex:
                return hata(parent, "Dosya açılamadı: %s" % ex)
    engel, uyarilar = y.tasima_uyarilari(bilgi)
    if engel:
        return mesaj(parent, engel)
    m = ("Taşıma dosyası: %s tarihinde %s bilgisayarında oluşturuldu%s.\n\nBu bilgisayardaki bilgiler dosyadakilerle "
         "değişecek (önce yedeği alınır)." % (C.okunur_tarih(bilgi.get("tarih")), bilgi.get("cihaz") or "?",
                                              (", okul: %s" % bilgi["okul"]) if bilgi.get("okul") else ""))
    if uyarilar:
        m += "\n\nDİKKAT:\n" + "\n\n".join("- " + u for u in uyarilar) + "\n\nYine de yüklensin mi?"
        if not evet_mi(parent, m, "Taşıma dosyası uyarısı"):
            return False
    elif not evet_mi(parent, m + "\n\nYüklensin mi?"):
        return False
    wx.BeginBusyCursor()
    try:
        ok, sonuc = y.tasima_yukle(yol, sifre, bilgi)
    except Exception as ex:
        ok, sonuc = False, "Yükleme başarısız: %s" % ex
        C.log_yaz(traceback.format_exc(), "HATA")
    finally:
        wx.EndBusyCursor()
    ana.tum_yenile()
    if ok:
        mesaj(parent, "Bilgiler yüklendi. Bu bilgisayarda çalışıp diğer bilgisayara döneceğinizde yine 'Taşıma dosyası "
                      "oluştur'a basmayı unutmayın.")
    else:
        hata(parent, sonuc)
    return ok


class YedekSayfasi(wx.Panel):
    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.y = ana.yedekleyici
        s = wx.BoxSizer(wx.VERTICAL)
        tk = wx.StaticBoxSizer(wx.VERTICAL, self, "Başka bir bilgisayarda çalışmak isterseniz (ör. evde)")
        acik = wx.StaticText(self, label=TASIMA_ACIKLAMASI)
        acik.Wrap(1000)
        tk.Add(acik, 0, wx.ALL, 6)
        self.tasima_metin = wx.StaticText(self, label="")
        tk.Add(self.tasima_metin, 0, wx.ALL, 6)
        td = wx.WrapSizer()
        dugme(self, td, "Taşıma dosyası oluştur (bu bilgisayardan götür)", self.tasi,
              "Bütün bilgileri şifreli tek dosyaya kaydeder; flash belleğe ya da kendi e-postanıza alın")
        dugme(self, td, "Taşıma dosyasını yükle (diğer bilgisayardan getir)", self.tasima_yukle,
              "Diğer bilgisayarda oluşturduğunuz taşıma dosyasındaki bilgileri bu bilgisayara alır")
        dugme(self, td, "Taşıma şifresini değiştir", self.tasima_sifre_degistir)
        tk.Add(td, 0, wx.ALL, 2)
        self.cikis_hatirlat = wx.CheckBox(self, label="Program kapatılırken, değişiklik varsa taşıma dosyası oluşturmayı "
                                                      "hatırlat (taşıma dosyası kullanıyorsanız)")
        self.cikis_hatirlat.SetValue(self.veri.ayar("tasima_cikis_hatirlat", "1") == "1")
        self.cikis_hatirlat.Bind(wx.EVT_CHECKBOX, lambda e: self.veri.ayar_yaz(
            "tasima_cikis_hatirlat", "1" if self.cikis_hatirlat.GetValue() else "0"))
        tk.Add(self.cikis_hatirlat, 0, wx.ALL, 6)
        s.Add(tk, 0, wx.EXPAND | wx.ALL, 6)
        self.durum_metin = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 150))
        s.Add(wx.StaticText(self, label="Yedekleme durumu:"), 0, wx.LEFT | wx.TOP, 8)
        s.Add(self.durum_metin, 0, wx.EXPAND | wx.ALL, 8)
        d = wx.WrapSizer()
        dugme(self, d, "Şimdi yedekle", self.simdi)
        dugme(self, d, "İkinci yedek yerini seç", self.ikinci_sec)
        dugme(self, d, "Şifre koy / değiştir", self.sifre_koy)
        dugme(self, d, "Şifreyi kaldır", self.sifre_kaldir)
        dugme(self, d, "Yedekten geri yükle", self.geri_yukle)
        dugme(self, d, "Yedekler klasörünü aç", lambda e: C.dosyayi_ac(self.veri.yollar.yedekler))
        s.Add(d, 0, wx.ALL, 4)
        s.Add(wx.StaticText(self, label="Son yedekler:"), 0, wx.LEFT | wx.TOP, 8)
        self.liste = liste_olustur(self, [("Yedek", 420), ("Boyut", 90)], tekli=True)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.yenile()

    def yenile(self):
        son = self.veri.ayar("son_yedek")
        ikinci = self.y.ikinci_yer()
        satirlar = ["Son yedek: %s" % (C.okunur_tarih(son) if son else "henüz alınmadı"),
                    "Yedekler klasörü: %s" % self.veri.yollar.yedekler,
                    "İkinci yedek yeri: %s" % (ikinci or "SEÇİLMEDİ"),
                    "İkinci yere son yedek: %s" % (C.okunur_tarih(self.veri.ayar("son_ikinci_yedek"))
                                                   if self.veri.ayar("son_ikinci_yedek") else "yok"),
                    "Şifre: %s" % ("var (yedekler şifreli)" if self.veri.ayar("yedek_sifre") else "yok (yedekler şifresiz)"),
                    "Program kendiliğinden yedek alır: kapatılırken, her gün bir kez ve büyük işlemlerden önce."]
        self.tasima_metin.SetLabel(tasima_durum_metni(self.veri, self.y))
        self.tasima_metin.Wrap(1000)
        self.Layout()
        uyari = self.y.ikinci_yer_uyarisi()
        if uyari:
            satirlar.append("")
            satirlar.append("UYARI: " + uyari)
        self.durum_metin.SetValue("\n".join(satirlar))
        self.yedekler = self.y.yedekler()
        satir_doldur(self.liste, [(y["ad"], "%.1f MB" % (y["boyut"] / 1048576.0)) for y in self.yedekler])

    def simdi(self, e):
        wx.BeginBusyCursor()
        try:
            yol, mesajlar = self.y.yedek_al("elle")
        finally:
            wx.EndBusyCursor()
        self.yenile()
        mesaj(self, "Yedek alındı:\n%s%s" % (os.path.basename(yol), ("\n\n" + "\n".join(mesajlar)) if mesajlar else ""))

    def ikinci_sec(self, e):
        bulut = C.bulut_klasorleri()
        yol = None
        if bulut:
            secenekler = [os.path.join(b, "Rehberlik İş Takip Yedekleri") for b in bulut] + ["Başka bir klasör seç..."]
            with wx.SingleChoiceDialog(self, "Bilgisayarınızda şu bulut klasörleri bulundu. Yedekler bu klasörlerde "
                                             "internete de kaydedilir.", "İkinci yedek yeri", secenekler) as sd:
                if sd.ShowModal() != wx.ID_OK:
                    return
                if sd.GetSelection() < len(bulut):
                    yol = secenekler[sd.GetSelection()]
        if not yol:
            with wx.DirDialog(self, "İkinci yedek yerini seçin (flash bellek, başka disk ya da bulut klasörü)") as dd:
                if dd.ShowModal() != wx.ID_OK:
                    return
                yol = dd.GetPath()
        if os.path.abspath(yol).startswith(os.path.abspath(self.veri.yollar.kok)):
            return hata(self, "İkinci yedek yeri programın kendi klasörü olamaz. Başka bir disk, flash bellek ya da "
                              "bulut klasörü seçin.")
        self.veri.ayar_yaz("ikinci_yedek_yeri", yol)
        self.simdi(None)

    def sifre_koy(self, e):
        with wx.PasswordEntryDialog(self, "Yedeklerin şifresi (en az 4 karakter):", "Yedek şifresi") as d1:
            if d1.ShowModal() != wx.ID_OK:
                return
            s1 = d1.GetValue()
        if len(s1) < 4:
            return hata(self, "Şifre en az 4 karakter olmalıdır.")
        with wx.PasswordEntryDialog(self, "Şifreyi yeniden yazın:", "Yedek şifresi") as d2:
            if d2.ShowModal() != wx.ID_OK:
                return
            if d2.GetValue() != s1:
                return hata(self, "İki şifre aynı değil.")
        if evet_mi(self, "ŞİFREYİ UNUTURSANIZ ŞİFRELİ YEDEKLER AÇILAMAZ. Şifreyi güvenli bir yere not ettiniz mi?"):
            self.veri.ayar_yaz("yedek_sifre", s1)
            self.simdi(None)

    def sifre_kaldir(self, e):
        if self.veri.ayar("yedek_sifre") and evet_mi(self, "Bundan sonraki yedekler şifresiz alınsın mı? "
                                                           "Eski şifreli yedekler yine eski şifreyle açılır."):
            self.veri.ayar_yaz("yedek_sifre", "")
            self.yenile()

    def geri_yukle(self, e):
        adaylar = list(self.yedekler)
        ikinci = self.y.ikinci_yer()
        if ikinci and os.path.isdir(ikinci):
            adlar = {a["ad"] for a in adaylar}
            adaylar += [dict(y, ad=y["ad"] + " (ikinci yer)") for y in self.y.yedekler(ikinci) if y["ad"] not in adlar]
        secenekler = [a["ad"] for a in adaylar] + ["Başka bir yedek dosyası seç (ör. taşıma dosyası)..."]
        with wx.SingleChoiceDialog(self, "Geri yüklenecek yedeği seçin. Şu anki bilgilerin de önce yedeği alınır.",
                                   "Yedekten geri yükle", secenekler) as sd:
            if sd.ShowModal() != wx.ID_OK:
                return
            i = sd.GetSelection()
        if i < len(adaylar):
            yol = adaylar[i]["yol"]
        else:
            with wx.FileDialog(self, "Yedek dosyasını seçin", wildcard="Yedek (*.zip)|*.zip",
                               style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
                if fd.ShowModal() != wx.ID_OK:
                    return
                yol = fd.GetPath()
        sifre = None
        try:
            if self.y.sifreli_mi(yol):
                with wx.PasswordEntryDialog(self, "Bu yedek şifreli. Şifresini yazın:", "Yedek şifresi") as pd:
                    if pd.ShowModal() != wx.ID_OK:
                        return
                    sifre = pd.GetValue()
        except Exception as ex:
            return hata(self, "Yedek dosyası okunamadı: %s" % ex)
        try:
            tbilgi = self.y.tasima_bilgisi(yol, sifre)
        except Exception:
            tbilgi = None
        if tbilgi:
            return tasima_dosyasini_yukle(self, self.ana, yol, sifre, tbilgi)
        if not evet_mi(self, "Bu yedek geri yüklensin mi?\n%s\n\nŞu anki bilgiler yedeğin içindekilerle değişecek."
                       % os.path.basename(yol)):
            return
        wx.BeginBusyCursor()
        try:
            ok, m = self.y.geri_yukle(yol, sifre)
        except Exception as ex:
            ok, m = False, "Geri yükleme başarısız: %s" % ex
            C.log_yaz(traceback.format_exc(), "HATA")
        finally:
            wx.EndBusyCursor()
        self.ana.tum_yenile()
        mesaj(self, m) if ok else hata(self, m)

    def tasi(self, e):
        tasima_dosyasi_olustur(self, self.ana)
        self.yenile()

    def tasima_yukle(self, e):
        tasima_dosyasini_yukle(self, self.ana)
        self.yenile()

    def tasima_sifre_degistir(self, e):
        if tasima_sifresi_sor(self, self.veri, yeni=True):
            mesaj(self, "Taşıma şifresi değiştirildi. Bundan sonraki taşıma dosyaları bu şifreyle oluşturulur; diğer "
                        "bilgisayarda dosyayı yüklerken bu şifreyi yazın.")


# ================================================================
# KILAVUZ VE KARŞILAMA
# ================================================================
class KilavuzDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(parent, title="Kullanım Kılavuzu", size=(900, 620),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
        s = wx.BoxSizer(wx.HORIZONTAL)
        sol = wx.BoxSizer(wx.VERTICAL)
        sol.Add(wx.StaticText(self, label="Bölümler:"), 0, wx.ALL, 4)
        self.bolumler = wx.ListBox(self, choices=[b for b, _ in KILAVUZ], size=(250, -1))
        self.bolumler.Bind(wx.EVT_LISTBOX, self.goster)
        sol.Add(self.bolumler, 1, wx.EXPAND | wx.ALL, 4)
        dugme(self, sol, "Kılavuzu yazdır / PDF kaydet", self.pdf)
        sol.Add(wx.Button(self, wx.ID_CANCEL, "Kapat"), 0, wx.ALL, 3)
        s.Add(sol, 0, wx.EXPAND | wx.ALL, 4)
        self.metin = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY)
        f = self.metin.GetFont()
        f.SetPointSize(f.GetPointSize() + 1)
        self.metin.SetFont(f)
        s.Add(self.metin, 1, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.bolumler.SetSelection(0)
        self.goster(None)
        self.bolumler.SetFocus()

    def goster(self, e):
        b, m = KILAVUZ[self.bolumler.GetSelection()]
        self.metin.SetValue(b + "\n\n" + m)
        self.metin.SetInsertionPoint(0)

    def pdf(self, e):
        hedef = os.path.join(C.YOLLAR.ciktilar, "Rehberlik İş Takip Kullanım Kılavuzu.pdf")
        try:
            kilavuz_pdf(hedef)
            C.dosyayi_ac(hedef)
        except Exception as ex:
            hata(self, "Kılavuz PDF olarak kaydedilemedi: %s" % ex)


def kilavuz_pdf(hedef):
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from xml.sax.saxutils import escape
    font, kalin = C._font_kaydet()
    st = getSampleStyleSheet()
    normal = ParagraphStyle("n", parent=st["Normal"], fontName=font, fontSize=10.5, leading=14)
    baslik = ParagraphStyle("b", parent=st["Heading2"], fontName=kalin, fontSize=13, spaceBefore=10)
    ana = ParagraphStyle("a", parent=st["Title"], fontName=kalin, fontSize=17)
    parcalar = [Paragraph("Rehberlik İş Takip %s - Kullanım Kılavuzu" % C.SURUM, ana), Spacer(1, 8)]
    for b, m in KILAVUZ:
        parcalar.append(Paragraph(escape(b), baslik))
        for p in m.split("\n\n"):
            parcalar.append(Paragraph(escape(p).replace("\n", "<br/>"), normal))
            parcalar.append(Spacer(1, 5))
    SimpleDocTemplate(hedef, pagesize=A4, leftMargin=50, rightMargin=50, topMargin=45, bottomMargin=45,
                      title="Rehberlik İş Takip Kullanım Kılavuzu").build(parcalar)
    return hedef


HOSGELDIN = """\
Rehberlik İş Takip programına hoş geldiniz.

Programı kullanmaya başlamak için şu adımları bir kez yapın:

1) Okul Bilgileri sayfasında okulunuzun bilgilerini yazın; öğretmenleri (ad soyad ve cep telefonu) ve şubeleri ekleyin. Excel'den toplu alabilirsiniz.

2) Yedekleme sayfasında "İkinci yedek yerini seç" ile flash bellek ya da OneDrive / Google Drive klasörü seçin. Program bilgilerinizi her gün kendiliğinden yedekler.

3) Form Kütüphanesi sayfasında "ÖRGM formlarını indir" düğmesine basın.

Program her açıldığında önce Yaklaşan İşler sayfası görünür: RAM'in takvimi, kendi eklediğiniz işler ve süren işleriniz tarih sırasıyla burada durur. Bu sayfadaki "Yıllık planı yükle" düğmesiyle okulunuzun yıllık rehberlik planını (Excel) yüklerseniz plandaki çalışmalar da takvime gelir. Öğretmenlerden form, plan, rapor isteme ya da etkinlik uygulatma işlerini İş Takibi sayfasında "Yeni iş" ile başlatırsınız.

ÖNEMLİ: Öğretmenlere WhatsApp mesajı gönderebilmek için bu bilgisayarda WhatsApp masaüstü uygulaması kurulu ve oturumu açık olmalıdır. Microsoft Store'dan "WhatsApp" uygulamasını kurup telefonunuzdaki WhatsApp ile QR kodunu okutarak oturum açabilirsiniz.

Ayrıntılı bilgi için istediğiniz zaman F1 tuşuna basarak Kullanım Kılavuzu'nu açabilirsiniz.
"""


# ================================================================
# HATIRLATMALAR (bildirim alanı, hatırlatma penceresi, ayarlar)
# ================================================================
class HatirlatmaDialog(wx.Dialog):
    """Görülmemiş hatırlatmalar. 'Gördüm' denen hatırlatma bir daha gösterilmez (işin bir sonraki
    hatırlatma zamanı gelirse yenisi çıkar)."""

    def __init__(self, parent, ana):
        super().__init__(parent, title="Hatırlatmalar - %s" % C.PROGRAM_ADI, size=(900, 520),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.STAY_ON_TOP)
        self.ana = ana
        self.veri = ana.veri
        self.liste_h = []
        s = wx.BoxSizer(wx.VERTICAL)
        self.ozet = wx.StaticText(self, label="")
        s.Add(self.ozet, 0, wx.ALL, 8)
        self.liste = liste_olustur(self, [("İş", 400), ("Durum", 190), ("Son tarih", 160), ("Kaynak", 110)])
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.ise_git)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 8)
        d = wx.WrapSizer()
        dugme(self, d, "Gördüm", self.gordum, "Seçili hatırlatmaları görüldü sayar")
        dugme(self, d, "Hepsini gördüm", self.hepsi)
        dugme(self, d, "Tamamlandı olarak işaretle", self.tamamlandi,
              "Takvim kaydını tamamlandı yapar; o iş bir daha hatırlatılmaz")
        dugme(self, d, "İşe git", self.ise_git, "Enter")
        dugme(self, d, "Hatırlatma ayarları", lambda e: self.ana.hatirlatma_ayarlari())
        kapat = wx.Button(self, wx.ID_CANCEL, "Kapat")
        d.Add(kapat, 0, wx.ALL, 3)
        s.Add(d, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.yenile()
        self.liste.SetFocus()

    def yenile(self):
        self.liste_h = H.bekleyenler(self.veri)[0]
        satir_doldur(self.liste, [(h["ad"], h["neden"], C.okunur_tarih(h["tarih"], saatli=False),
                                   YaklasanSayfasi.KAYNAK_ADI.get(h["satir"]["kaynak"], h["satir"]["kaynak"]))
                                  for h in self.liste_h])
        for i, h in enumerate(self.liste_h):
            self.liste.SetItemBackgroundColour(i, RENK_GECIKTI if h["kalan"] < 0 else RENK_BEKLIYOR)
        self.ozet.SetLabel("%d hatırlatma görülmeyi bekliyor." % len(self.liste_h) if self.liste_h
                           else "Bekleyen hatırlatma yok.")
        if self.liste_h:
            self.liste.Select(0)
            self.liste.Focus(0)

    def _secili(self):
        idx = secili_indeksler(self.liste)
        if not idx:
            hata(self, "Önce listeden bir hatırlatma seçin.")
        return [self.liste_h[i] for i in idx]

    def gordum(self, e):
        secili = self._secili()
        if secili:
            H.goruldu_isaretle(self.veri, [h["anahtar"] for h in secili])
            self._sonra()

    def hepsi(self, e):
        H.goruldu_isaretle(self.veri, [h["anahtar"] for h in self.liste_h])
        self._sonra()

    def tamamlandi(self, e):
        secili = self._secili()
        if not secili:
            return
        is_var = False
        for h in secili:
            if h["satir"]["tur"] == "takvim":
                self.veri.takvim_tamam(h["satir"]["id"], True)
            else:
                is_var = True
            H.goruldu_isaretle(self.veri, [h["anahtar"]])
        if is_var:
            mesaj(self, "İş Takibi'ndeki işler şubeler tamamladıkça kendiliğinden kapanır. Bu hatırlatma görüldü "
                        "sayıldı; işin durumunu İş Takibi sayfasında güncelleyebilirsiniz.")
        self._sonra()

    def ise_git(self, e):
        secili = self._secili()
        if not secili:
            return
        h = secili[0]
        H.goruldu_isaretle(self.veri, [h["anahtar"]])
        self.ana.goster()
        r = h["satir"]
        if r["kaynak"] == OZ.KAYNAK:
            self.ana.ogrenciye_git(r["id"])
        elif r["kaynak"] == TP.KAYNAK:
            self.ana.toplantiya_git(r["id"])
        elif r["kaynak"] == RD.KAYNAK:
            self.ana.randevuya_git(r["id"])
        elif r["toplama_id"]:
            self.ana.ise_git(r["toplama_id"])
        else:
            self.ana.nb.SetSelection(self.ana.nb.FindPage(self.ana.yaklasan))
            self.ana.yaklasan.secili_yap(r["tur"], r["id"])
        self.EndModal(wx.ID_OK)

    def _sonra(self):
        self.yenile()
        self.ana.hatirlatma_durumu()
        if not self.liste_h:
            self.EndModal(wx.ID_OK)


class HatirlatmaAyarDialog(wx.Dialog):
    def __init__(self, parent, ana):
        super().__init__(parent, title="Hatırlatma ayarları", size=(620, 720),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ana = ana
        self.veri = ana.veri
        ay = H.ayarlar(self.veri)
        s = wx.BoxSizer(wx.VERTICAL)
        self.acik = wx.CheckBox(self, label="Yaklaşan işleri bana hatırlat")
        self.acik.SetValue(ay["acik"])
        s.Add(self.acik, 0, wx.ALL, 8)
        s.Add(wx.StaticText(self, label="Ne zaman hatırlatılsın? (birden çok seçebilirsiniz)"), 0, wx.LEFT | wx.TOP, 8)
        self.gunler = wx.CheckListBox(self, choices=[ad for _, ad in H.GUN_SECENEKLERI])
        for i, (g, _) in enumerate(H.GUN_SECENEKLERI):
            self.gunler.Check(i, g in ay["gunler"])
        s.Add(self.gunler, 0, wx.EXPAND | wx.ALL, 8)
        saatler = ["%02d:%02d" % (h, m) for h in range(6, 23) for m in (0, 15, 30, 45)]
        self.saat = etiketli(self, s, "Günün hangi saatinde:", lambda: wx.Choice(self, choices=saatler))
        mevcut = ay["saat"].strftime("%H:%M")
        if mevcut not in saatler:
            saatler.append(mevcut)
            self.saat.Append(mevcut)
        self.saat.SetStringSelection(mevcut)
        self.gecikmis = wx.CheckBox(self, label="Tarihi geçen işleri, tamamlandı işaretleyene kadar her gün hatırlat")
        self.gecikmis.SetValue(ay["gecikmis"])
        s.Add(self.gecikmis, 0, wx.ALL, 8)
        s.Add(wx.StaticText(self, label="Hangi işler hatırlatılsın?"), 0, wx.LEFT | wx.TOP, 8)
        self.kaynaklar = wx.CheckListBox(self, choices=[ad for _, ad in H.KAYNAK_SECENEKLERI])
        for i, (k, _) in enumerate(H.KAYNAK_SECENEKLERI):
            self.kaynaklar.Check(i, k in ay["kaynaklar"])
        s.Add(self.kaynaklar, 0, wx.EXPAND | wx.ALL, 8)
        self.ozel = wx.CheckBox(self, label="Eğitsel Değerlendirme İsteği Formu hatırlatmaları (özel eğitim "
                                            "öğrencilerinin RAM randevuları; süreleri Özel Eğitim sayfasında)")
        self.ozel.SetValue(ay["ozel"])
        s.Add(self.ozel, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.toplanti = wx.CheckBox(self, label="Kurul toplantısı hatırlatmaları (RPD komisyonu, BEP birimi, "
                                                "psikososyal destek ekibi; toplantıdan %d gün önce başlar)" % TP.ON_GUN)
        self.toplanti.SetValue(ay["toplanti"])
        s.Add(self.toplanti, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.randevu = wx.CheckBox(self, label="Randevu hatırlatmaları (bir gün önce ve randevu günü)")
        self.randevu.SetValue(ay["randevu"])
        s.Add(self.randevu, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.oto = wx.CheckBox(self, label="Windows açılınca programı bildirim alanında başlat")
        self.oto.SetValue(ay["oto_baslat"])
        s.Add(self.oto, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.tepsi = wx.CheckBox(self, label="Pencere kapatılınca bildirim alanında çalışmaya devam et "
                                             "(kapalıyken hatırlatma yapılamaz)")
        self.tepsi.SetValue(ay["tepside_calis"])
        s.Add(self.tepsi, 0, wx.ALL, 8)
        self.wa = wx.CheckBox(self, label="Hatırlatmayı ayrıca kendi telefonuma WhatsApp mesajı olarak gönder")
        self.wa.SetValue(ay["whatsapp"])
        s.Add(self.wa, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.tel = etiketli(self, s, "Cep telefonum:", lambda: wx.TextCtrl(self), genislik=200)
        self.tel.SetValue(ay["whatsapp_tel"])
        st = wx.StaticText(self, label="WhatsApp mesajı yalnızca bilgisayarı birkaç dakikadır kullanmıyorsanız "
                                       "gönderilir; çünkü gönderim sırasında program fareyi ve klavyeyi kullanır.")
        st.Wrap(560)
        s.Add(st, 0, wx.ALL, 8)
        d = wx.BoxSizer(wx.HORIZONTAL)
        dugme(self, d, "Deneme bildirimi göster", self.deneme)
        s.Add(d, 0, wx.LEFT, 4)
        s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(s)
        self.Bind(wx.EVT_BUTTON, self.tamam, id=wx.ID_OK)
        self.acik.SetFocus()

    def deneme(self, e):
        wx.BeginBusyCursor()
        try:
            tamam, aciklama = H.windows_bildirimi("Rehberlik İş Takip - deneme",
                                                  ["Hatırlatmalar bu biçimde gelecek."], hatirlatma=False)
        finally:
            wx.EndBusyCursor()
        if tamam:
            mesaj(self, "Deneme bildirimi gönderildi. Ekranın sağ altında görmediyseniz Windows'un 'Rahatsız etmeyin' "
                        "(Odak yardımı) modunun kapalı olduğunu ve Ayarlar > Sistem > Bildirimler bölümünde "
                        "'Rehberlik İş Takip' bildirimlerinin açık olduğunu kontrol edin.")
        else:
            hata(self, aciklama)

    def tamam(self, e):
        if self.wa.GetValue() and not C.numara_temizle(self.tel.GetValue()):
            return hata(self, "WhatsApp hatırlatması için geçerli bir cep telefonu yazın.")
        if self.acik.GetValue() and not self.gunler.GetCheckedItems():
            return hata(self, "En az bir hatırlatma zamanı seçin.")
        e.Skip()

    def kaydet(self):
        v = self.veri
        v.ayar_yaz("hat_acik", "1" if self.acik.GetValue() else "0")
        v.ayar_yaz("hat_gunler", ",".join(str(H.GUN_SECENEKLERI[i][0]) for i in self.gunler.GetCheckedItems()))
        v.ayar_yaz("hat_saat", self.saat.GetStringSelection())
        v.ayar_yaz("hat_gecikmis", "1" if self.gecikmis.GetValue() else "0")
        v.ayar_yaz("hat_kaynaklar", ",".join(H.KAYNAK_SECENEKLERI[i][0] for i in self.kaynaklar.GetCheckedItems()))
        v.ayar_yaz("oto_baslat", "1" if self.oto.GetValue() else "0")
        v.ayar_yaz("hat_ozel", "1" if self.ozel.GetValue() else "0")
        v.ayar_yaz("hat_toplanti", "1" if self.toplanti.GetValue() else "0")
        v.ayar_yaz("hat_randevu", "1" if self.randevu.GetValue() else "0")
        v.ayar_yaz("tepside_calis", "1" if self.tepsi.GetValue() else "0")
        v.ayar_yaz("hat_whatsapp", "1" if self.wa.GetValue() else "0")
        v.ayar_yaz("hat_whatsapp_tel", self.tel.GetValue().strip())


class Tepsi(wx.adv.TaskBarIcon):
    """Bildirim alanındaki (saatin yanındaki) simge."""

    def __init__(self, ana):
        super().__init__()
        self.ana = ana
        self.ikon = wx.ArtProvider.GetIcon(wx.ART_INFORMATION, wx.ART_OTHER, (16, 16))
        if getattr(sys, "frozen", False):
            try:
                ik = wx.Icon(sys.executable, wx.BITMAP_TYPE_ICO)
                if ik.IsOk():
                    self.ikon = ik
            except Exception:
                pass
        self.ipucu(C.PROGRAM_ADI)
        self.Bind(wx.adv.EVT_TASKBAR_LEFT_DCLICK, lambda e: self.ana.goster())
        self.Bind(wx.adv.EVT_TASKBAR_LEFT_UP, lambda e: self.ana.goster())

    def ipucu(self, metin):
        self.SetIcon(self.ikon, metin)

    def CreatePopupMenu(self):
        m = wx.Menu()
        a = m.Append(wx.ID_ANY, "Programı aç")
        h = m.Append(wx.ID_ANY, "Hatırlatmalar")
        y = m.Append(wx.ID_ANY, "Hatırlatma ayarları...")
        m.AppendSeparator()
        c = m.Append(wx.ID_ANY, "Çıkış (hatırlatmalar durur)")
        self.Bind(wx.EVT_MENU, lambda e: self.ana.goster(), a)
        self.Bind(wx.EVT_MENU, lambda e: self.ana.hatirlatmalari_goster(), h)
        self.Bind(wx.EVT_MENU, lambda e: (self.ana.goster(), self.ana.hatirlatma_ayarlari()), y)
        self.Bind(wx.EVT_MENU, lambda e: self.ana.cikis(), c)
        return m


def istek_dosyasi():
    taban = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(taban, "RehberlikIsTakip", "istek.txt")


def istek_yaz(komut):
    """Açık olan programa istek bırakır (ikinci kez açılınca ya da bildirim düğmesine basılınca)."""
    try:
        os.makedirs(os.path.dirname(istek_dosyasi()), exist_ok=True)
        with open(istek_dosyasi(), "a", encoding="utf-8") as f:
            f.write(komut + "\n")
    except OSError:
        pass


def istekleri_al():
    yol = istek_dosyasi()
    if not os.path.exists(yol):
        return []
    try:
        with open(yol, encoding="utf-8") as f:
            satirlar = [x.strip() for x in f if x.strip()]
        os.remove(yol)
        return satirlar
    except OSError:
        return []


def protokol_komutu(argv):
    """'--protokol rehberlikistakip:gordum' -> 'gordum'; '--arkaplan' -> 'arkaplan'; yoksa 'ac'."""
    if "--protokol" in argv:
        i = argv.index("--protokol")
        deger = argv[i + 1] if i + 1 < len(argv) else ""
        deger = deger.split(":", 1)[-1].strip("/ ")
        return deger or "ac"
    if "--arkaplan" in argv:
        return "arkaplan"
    return "ac"


# ================================================================
# ANA PENCERE
# ================================================================
class AnaPencere(wx.Frame):
    def __init__(self, komut="ac"):
        super().__init__(None, title=C.PROGRAM_ADI, size=(1180, 780))
        C.YOLLAR.hazirla()
        self.veri = C.Veri(C.YOLLAR)
        self.komut = komut
        self.tepsi = None
        self._acilis_yapildi = False
        self._cikis = False
        H.hazirla(self.veri)
        try:
            H.temizle(self.veri)
            H.bildirim_kaydi()
            H.acilista_baslat(H.ayarlar(self.veri)["oto_baslat"])  # exe taşınırsa yolu da günceller
        except Exception as e:
            C.log_yaz("Hatırlatma hazırlığı: %s" % e, "UYARI")
        GN.eski_kopyayi_temizle()
        GN.veri_uygula(C.YOLLAR)  # önceden indirilmiş küçük veri güncellemesi (RİBA bağlantıları vb.)
        try:
            C.ram_takvimini_uygula(self.veri)  # RAM'in gönderdiği takvim (Yaklaşan İşler)
        except Exception as e:
            C.log_yaz("RAM takvimi işlenemedi: %s" % e, "UYARI")
        self.yedekleyici = C.Yedekleyici(self.veri)
        self._program_formu_hazirla()
        self.CreateStatusBar()
        self._menu()
        panel = wx.Panel(self)
        s = wx.BoxSizer(wx.VERTICAL)
        self.nb = wx.Notebook(panel)
        self.okul = OkulSayfasi(self.nb, self)
        self.formlar = FormSayfasi(self.nb, self)
        self.toplama = ToplamaSayfasi(self.nb, self)
        self.ozel = OzelEgitimSayfasi(self.nb, self)
        self.toplanti = ToplantiSayfasi(self.nb, self)
        self.randevular = RandevuSayfasi(self.nb, self)
        self.yaklasan = YaklasanSayfasi(self.nb, self)
        self.gecmis = GecmisSayfasi(self.nb, self)
        self.yedek = YedekSayfasi(self.nb, self)
        for sayfa, ad in ((self.yaklasan, "Yaklaşan İşler"), (self.randevular, "Randevular"), (self.toplama, "İş Takibi"), (self.ozel, "Özel Eğitim"),
                          (self.toplanti, "Toplantılar"),
                          (self.formlar, "Form Kütüphanesi"),
                          (self.okul, "Okul Bilgileri"), (self.gecmis, "Gönderim Geçmişi"),
                          (self.yedek, "Yedekleme")):
            self.nb.AddPage(sayfa, ad)
        self.nb.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.sayfa_degisti)
        s.Add(self.nb, 1, wx.EXPAND)
        panel.SetSizer(s)
        self.baslik_guncelle()
        self.Bind(wx.EVT_CLOSE, self.kapat)
        self.zamanlayici = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.saatlik, self.zamanlayici)
        self.zamanlayici.Start(60 * 60 * 1000)
        self.hat_zaman = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.hatirlatma_denetle, self.hat_zaman)
        self.hat_zaman.Start(60 * 1000)
        self.istek_zaman = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.istek_denetle, self.istek_zaman)
        self.istek_zaman.Start(1500)
        if H.ayarlar(self.veri)["tepside_calis"] or komut == "arkaplan":
            self.tepsi_olustur()
        self.Centre()
        if wx.Display().GetClientArea().GetWidth() < 1300:
            self.Maximize()
        if komut not in ("arkaplan", "gordum"):
            wx.CallLater(600, self.acilis_bir_kez)
        elif self.veri.ayar("son_guncelleme_denetimi") != datetime.date.today().isoformat():
            # Arka planda başlarken de günde bir kez güncelleme ve RAM takvimi denetlenir
            wx.CallLater(90 * 1000, lambda: self.guncelleme_denetle(sessiz=True))
        wx.CallLater(5000, self.hatirlatma_denetle)

    def _program_formu_hazirla(self):
        if not self.veri.tek("SELECT id FROM formlar WHERE veri_turu='risk_program'"):
            self.veri.calistir("""INSERT INTO formlar (ad, kod, kaynak, veri_turu, eklenme, tur)
                                  VALUES ('Sınıf Risk Haritası (veri girişli)', 'S.İ.4.a', 'Program',
                                  'risk_program', ?, 'pdf')""", (C.simdi_iso(),))
        try:
            n = C.ornekleri_yukle(self.veri)
            if n:
                C.log_yaz("%d örnek dosya kütüphaneye eklendi." % n)
        except Exception as e:  # örnekler olmasa da program çalışır
            C.log_yaz("Örnek dosyalar eklenemedi: %s" % e, "UYARI")

    def _menu(self):
        mb = wx.MenuBar()
        dosya = wx.Menu()
        yd = dosya.Append(wx.ID_ANY, "Şimdi &yedekle")
        zf = dosya.Append(wx.ID_ANY, "RAM okul &ziyaret formu...")
        tk1 = dosya.Append(wx.ID_ANY, "Taşıma dosyası oluştur (başka bilgisayarda çalışmak için)...")
        tk2 = dosya.Append(wx.ID_ANY, "Taşıma dosyasını yükle...")
        rb = dosya.Append(wx.ID_ANY, "&RİBA okul sonuç çizelgesi oluştur (dosyaları seçerek)...")
        rg = dosya.Append(wx.ID_ANY, "RİBA: &Google Forms yanıtlarını al...")
        rs = dosya.Append(wx.ID_ANY, "RİBA Google &Form şablonları...")
        dosya.AppendSeparator()
        yp = dosya.Append(wx.ID_ANY, "Yıllık rehberlik &planını yükle (takvime aktar)...")
        yk = dosya.Append(wx.ID_ANY, "Yıllık rehberlik planını &kontrol et...")
        dosya.AppendSeparator()
        ep = dosya.Append(wx.ID_ANY, "Bir dosyayı &e-postayla gönder (kişi ya da kurum)...")
        dosya.AppendSeparator()
        hm = dosya.Append(wx.ID_ANY, "&Hatırlatmalar...")
        ha = dosya.Append(wx.ID_ANY, "Hatırlatma &ayarları...")
        self.Bind(wx.EVT_MENU, lambda e: self.hatirlatmalari_goster(), hm)
        self.Bind(wx.EVT_MENU, lambda e: self.hatirlatma_ayarlari(), ha)
        dosya.AppendSeparator()
        cik = dosya.Append(wx.ID_EXIT, "Çı&kış (hatırlatmalar durur)")
        yardim = wx.Menu()
        kl = yardim.Append(wx.ID_HELP, "&Kullanım kılavuzu\tF1")
        hg = yardim.Append(wx.ID_ANY, "&Başlangıç adımları")
        wa = yardim.Append(wx.ID_ANY, "&WhatsApp hazırlığı")
        log = yardim.Append(wx.ID_ANY, "&Hata kayıtlarını (log) aç")
        vk = yardim.Append(wx.ID_ANY, "Programın &klasörünü aç")
        hb = yardim.Append(wx.ID_ANY, "&Hata ya da eksik bildir (program yöneticisine)...")
        gd = yardim.Append(wx.ID_ANY, "&Güncellemeleri denetle")
        yn = yardim.Append(wx.ID_ANY, "&Yenilikler (sürüm notları)")
        if GN.exe_mi() and not C.kurulu_mu():
            kg = yardim.Append(wx.ID_ANY, "Kurulumlu sürüme &geç...")
            self.Bind(wx.EVT_MENU, lambda e: self.kuruluma_gec(), kg)
        ya = None
        if YA.kullanilabilir_mi():
            yardim.AppendSeparator()
            ya = yardim.Append(wx.ID_ANY, "GitHub'a &yükle (yeni sürüm yayımla)...")
            yb = yardim.Append(wx.ID_ANY, "Program &yöneticisi bilgileri...")
            self.Bind(wx.EVT_MENU, lambda e: modal(YoneticiBilgiDialog(self)), yb)
        hk = yardim.Append(wx.ID_ABOUT, "&Hakkında")
        mb.Append(dosya, "&Dosya")
        mb.Append(yardim, "&Yardım")
        self.SetMenuBar(mb)
        self.Bind(wx.EVT_MENU, lambda e: self.yedek.simdi(None), yd)
        self.Bind(wx.EVT_MENU, lambda e: ziyaret_formu_ac(self, self), zf)
        self.Bind(wx.EVT_MENU, lambda e: tasima_dosyasi_olustur(self, self), tk1)
        self.Bind(wx.EVT_MENU, lambda e: tasima_dosyasini_yukle(self, self), tk2)
        self.Bind(wx.EVT_MENU, lambda e: riba_dosya_secerek(self, self), rb)
        self.Bind(wx.EVT_MENU, lambda e: riba_google_al(self, self), rg)
        self.Bind(wx.EVT_MENU, lambda e: modal(GoogleSablonDialog(self)), rs)
        self.Bind(wx.EVT_MENU, lambda e: plan_yukle(self, self), yp)
        self.Bind(wx.EVT_MENU, lambda e: plan_kontrol_et(self, self), yk)
        self.Bind(wx.EVT_MENU, lambda e: dosya_secip_eposta(self, self), ep)
        self.Bind(wx.EVT_MENU, lambda e: self.cikis(), cik)
        self.Bind(wx.EVT_MENU, self.kilavuz, kl)
        self.Bind(wx.EVT_MENU, lambda e: modal(MetinDialog(self, "Başlangıç adımları", HOSGELDIN)), hg)
        self.Bind(wx.EVT_MENU, lambda e: modal(MetinDialog(self, "WhatsApp hazırlığı", KILAVUZ[4][1])), wa)
        self.Bind(wx.EVT_MENU, lambda e: os.path.exists(C.YOLLAR.log) and C.dosyayi_ac(C.YOLLAR.log), log)
        self.Bind(wx.EVT_MENU, lambda e: C.dosyayi_ac(C.YOLLAR.kok), vk)
        self.Bind(wx.EVT_MENU, lambda e: hata_bildir(self, self), hb)
        self.Bind(wx.EVT_MENU, lambda e: self.guncelleme_denetle(sessiz=False), gd)
        self.Bind(wx.EVT_MENU, self.yenilikler, yn)
        if ya is not None:
            self.Bind(wx.EVT_MENU, self.github_yukle, ya)
        self.Bind(wx.EVT_MENU, lambda e: mesaj(self, "%s %s\n\nOkul rehber öğretmenleri için form, plan ve rapor "
                                                     "toplama, etkinlik takibi, iş takvimi ve WhatsApp hatırlatma programı.\n\nGeliştiren: Mustafa "
                                                     "Buzluk, rehber öğretmen (kişisel olarak geliştirilmektedir)."
                                                     "\nProgram test aşamasındadır." % (C.PROGRAM_ADI, C.SURUM),
                                     "Hakkında"), hk)
        tablo = wx.AcceleratorTable([(wx.ACCEL_NORMAL, wx.WXK_F1, wx.ID_HELP),
                                     (wx.ACCEL_NORMAL, wx.WXK_F5, wx.ID_REFRESH)])
        self.SetAcceleratorTable(tablo)
        self.Bind(wx.EVT_MENU, lambda e: self.tum_yenile(), id=wx.ID_REFRESH)

    def kilavuz(self, e=None):
        with KilavuzDialog(self) as d:
            d.ShowModal()

    def acilis(self):
        from oft_kilavuz import yenilikler_metni
        onceki = self.veri.ayar("son_gorulen_surum")
        ilk = not self.veri.ayar("ilk_acilis")
        if onceki != C.SURUM:
            self.veri.ayar_yaz("son_gorulen_surum", C.SURUM)
            if not ilk:
                metin = yenilikler_metni(onceki or None)
                if metin:
                    modal(MetinDialog(self, "Yenilikler - Rehberlik İş Takip %s" % C.SURUM,
                                      "Program güncellendi. Bu sürümde neler değişti:\n\n" + metin))
        if ilk:
            self.veri.ayar_yaz("ilk_acilis", C.simdi_iso())
            modal(MetinDialog(self, "Hoş geldiniz", HOSGELDIN, [("Kullanım kılavuzunu aç", lambda e: self.kilavuz())]))
            if getattr(sys, "frozen", False) and evet_mi(self, "Programı kolay açabilmek için masaüstüne kısayol "
                                                               "oluşturulsun mu?", "Masaüstü kısayolu"):
                if not C.masaustu_kisayolu_olustur():
                    hata(self, "Kısayol oluşturulamadı. Programı exe dosyasına çift tıklayarak açabilirsiniz.")
            self.nb.SetSelection(self.nb.FindPage(self.okul))
        else:
            uyari = self.yedekleyici.ikinci_yer_uyarisi()
            if uyari:
                hata(self, uyari)
        if self.yedekleyici.gun_yedegi_gerekli_mi():
            self.otomatik_yedek("günlük")
        if not ilk:
            self.durum(self.yaklasan.ozet_metni())
        # Günde bir kez, sessizce güncelleme denetimi
        if self.veri.ayar("son_guncelleme_denetimi") != datetime.date.today().isoformat():
            wx.CallLater(4000, lambda: self.guncelleme_denetle(sessiz=True))
        if self.veri.ayar("son_form_denetimi") != datetime.date.today().isoformat():
            wx.CallLater(15000, lambda: self.form_denetle(sessiz=True))

    def yenilikler(self, e=None):
        from oft_kilavuz import yenilikler_metni
        modal(MetinDialog(self, "Yenilikler - Rehberlik İş Takip %s" % C.SURUM, yenilikler_metni()))

    # ------------------------------------------------------------ ÖRGM formlarının güncelliği
    def form_denetle(self, sessiz=True):
        """ÖRGM'de değişen ya da yeni eklenen formları arka planda denetler."""
        if getattr(self, "_form_denetimi_suruyor", False):
            if not sessiz:
                mesaj(self, "Form denetimi zaten sürüyor; bitince sonucu göreceksiniz.")
            return
        self._form_denetimi_suruyor = True
        if not sessiz:
            self.durum("ÖRGM formları denetleniyor...")

        def is_():
            try:
                sonuc = C.form_denetimi(self.veri, lambda i, n, ad: wx.CallAfter(
                    self.durum, "ÖRGM formları denetleniyor (%d/%d)..." % (i, n)) if not sessiz else None)
                wx.CallAfter(self._form_denetim_sonucu, sonuc, None, sessiz)
            except Exception as e:
                wx.CallAfter(self._form_denetim_sonucu, None, e, sessiz)
        threading.Thread(target=is_, daemon=True).start()

    def _form_denetim_sonucu(self, s, hata_, sessiz):
        self._form_denetimi_suruyor = False
        if getattr(self, "_kapaniyor", False):
            return
        self.durum("")
        if hata_ is not None:
            C.log_yaz("Form denetimi yapılamadı: %s" % hata_, "UYARI")
            if not sessiz:
                hata(self, "Formlar denetlenemedi: %s" % C.indirme_hatasi_aciklamasi(hata_))
            return
        for h in s["hatalar"]:
            C.log_yaz(h, "UYARI")
        if not s["hatalar"] or s["denetlenen"]:
            self.veri.ayar_yaz("son_form_denetimi", datetime.date.today().isoformat())
        # Kullanıcının "şimdilik indirme" dediği değişiklikler her gün yeniden sorulmaz
        ertelenen = set(filter(None, (self.veri.ayar("ertelenen_form_degisiklikleri") or "").split("|")))
        def imza(k):
            return "%s#%s" % (k.get("url"), k.get("ad"))
        degisen = s["degisen"]
        yeni = s["yeni"]
        kaldirilan = s["kaldirilan"]
        if sessiz:
            degisen = [d for d in degisen if imza(d["kayit"]) not in ertelenen]
            yeni = [k for k in yeni if imza(k) not in ertelenen]
            kaldirilan = [f for f in kaldirilan if imza({"url": f["kaynak_url"], "ad": f["ad"]}) not in ertelenen]
        if not (degisen or yeni or kaldirilan):
            if not sessiz:
                m = "Kütüphanenizdeki ÖRGM formları güncel (%d form denetlendi)." % s["denetlenen"]
                if s["hatalar"]:
                    m += "\n\nBazı denetimler yapılamadı:\n" + "\n".join("- " + h for h in s["hatalar"][:8])
                mesaj(self, m, "Formlar güncel")
            return
        satirlar = []
        if s["harita_yeni"]:
            satirlar.append("ÖRGM yeni bir form haritası yayımladı.\n")
        if degisen:
            satirlar.append("YENİ HÂLİ YAYIMLANAN FORMLAR (%d):" % len(degisen))
            satirlar += ["- %s (%s)" % (("%s %s" % (d["form"].get("kod") or "", d["form"]["ad"])).strip(), d["neden"])
                         for d in degisen]
            satirlar.append("")
        if yeni:
            satirlar.append("FORM HARİTASINA YENİ EKLENEN FORMLAR (%d):" % len(yeni))
            satirlar += ["- " + ("%s %s" % (k.get("kod") or "", k["ad"])).strip() for k in yeni]
            satirlar.append("")
        if kaldirilan:
            satirlar.append("ÖRGM'DE ARTIK BULUNMAYAN FORMLAR (%d):" % len(kaldirilan))
            satirlar += ["- %s (adresi kaldırılmış; form haritası değişmiş olabilir)" % (
                ("%s %s" % (f.get("kod") or "", f["ad"])).strip()) for f in kaldirilan]
            satirlar.append("")
        idler = {d["form"]["id"] for d in degisen}
        suren = [t for t in self.veri.toplamalar(kapali_da=False) if t.get("form_id") in idler]
        if suren:
            satirlar.append("DİKKAT: Değişen formlarla süren işler var:")
            satirlar += ["- %s (%s)" % (t["ad"], t["form_adi"]) for t in suren]
            satirlar.append("Formun yeni hâlini indirdikten sonra İş Takibi sayfasında 'Formu WhatsApp'tan gönder' "
                            "ile öğretmenlere yeni hâlini gönderebilirsiniz.\n")
        satirlar.append("Yeni hâller indirilince eski hâller 'Silinen Formlar' klasöründe saklanır; isterseniz geri "
                        "alabilirsiniz. Bir formun dosyasını kendiniz düzenlediyseniz, düzenlediğiniz hâl de orada kalır.")
        modal(MetinDialog(self, "ÖRGM formlarında değişiklik var", "\n".join(satirlar)))
        indirilecek = [d["kayit"] for d in degisen] + list(yeni)
        if indirilecek and evet_mi(self, "Değişen ve yeni eklenen formlar (%d) şimdi indirilip kütüphaneye eklensin mi?"
                                         % len(indirilecek), "Formları güncelle"):
            def bitince(sonuclar, iptal):
                hatali = [(o, h) for o, r, h in sonuclar if h is not None]
                self.tum_yenile()
                m = "%d form güncellendi." % (len(sonuclar) - len(hatali))
                if hatali:
                    m += "\n\nİndirilemeyenler:\n" + "\n".join("- %s: %s" % (o["ad"], C.indirme_hatasi_aciklamasi(h))
                                                             for o, h in hatali)
                modal(MetinDialog(self, "Formlar güncellendi", m))
            ArkaPlanIsi(self, "Formlar güncelleniyor", indirilecek, lambda o: C.katalogdan_indir(self.veri, o),
                        lambda o: o["ad"], bitince)
        else:
            ertelenen |= {imza(d["kayit"]) for d in degisen} | {imza(k) for k in yeni} | \
                         {imza({"url": f["kaynak_url"], "ad": f["ad"]}) for f in kaldirilan}
            self.veri.ayar_yaz("ertelenen_form_degisiklikleri", "|".join(sorted(ertelenen)))
            mesaj(self, "Şimdilik indirilmedi. Bu değişiklikler bir daha kendiliğinden sorulmayacak; istediğiniz zaman "
                        "Form Kütüphanesi'ndeki 'Formlar güncel mi?' düğmesiyle görebilirsiniz.")

    # ------------------------------------------------------------ geliştirici: GitHub'a yükle
    def _arkaplanda(self, baslik, is_, bitince):
        """Uzun süren işi arka planda çalıştırır, bu sırada ilerleme penceresi gösterir."""
        ilerleme = wx.ProgressDialog(baslik, baslik + ", lütfen bekleyin...", parent=self,
                                     style=wx.PD_APP_MODAL | wx.PD_AUTO_HIDE)
        sonuc = {}

        def calis():
            try:
                sonuc["deger"] = is_()
            except Exception as e:
                sonuc["hata"] = e
            wx.CallAfter(son)

        def nabiz():
            if not sonuc:
                try:
                    ilerleme.Pulse()
                except RuntimeError:
                    return
                wx.CallLater(300, nabiz)

        def son():
            try:
                ilerleme.Destroy()
            except RuntimeError:
                pass
            bitince(sonuc.get("deger"), sonuc.get("hata"))
        threading.Thread(target=calis, daemon=True).start()
        nabiz()

    def github_yukle(self, e=None):
        if not YA.git_yolu():
            modal(MetinDialog(self, "GitHub'a yükle", (
                "Bu işlem için bilgisayarda Git for Windows kurulu olmalı.\n\n"
                "1) git-scm.com/download/win adresinden Git'i indirip kurun; kurulumda bütün sorulara varsayılanla "
                "'Next' demeniz yeterli.\n2) Programı kapatıp yeniden açın ve bu menüyü tekrar seçin.\n"
                "3) İlk yüklemede GitHub hesabınızla oturum açmanız için tarayıcı penceresi açılır; bir kez "
                "oturum açmanız yeterli."), [("İndirme sayfasını aç", lambda ev: C.dosyayi_ac("https://git-scm.com/download/win"))]))
            return

        def bitti(bilgi, hata_):
            if hata_ is not None:
                C.log_yaz("GitHub hazırlığı: %s" % hata_, "HATA")
                return modal(MetinDialog(self, "GitHub'a yükle", "GitHub ile bağlantı kurulamadı.\n\n%s" % hata_))
            self._yayimla_sor(bilgi)
        self._arkaplanda("GitHub'daki sürüm alınıyor ve değişiklikler karşılaştırılıyor", YA.hazirla, bitti)

    def _yayimla_sor(self, bilgi):
        if not bilgi["degisen"] and not evet_mi(self, "Program klasöründe GitHub'dakinden farklı bir dosya yok "
                                                      "(GitHub'daki sürüm %s).\n\nYine de yeni sürüm yayımlansın mı?"
                                                      % bilgi["github_surum"]):
            return
        with YayimlaDialog(self, bilgi) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            surum, maddeler = d.degerler()
        tarih = datetime.date.today().strftime("%d.%m.%Y")

        def bitti(sayfa, hata_):
            if hata_ is not None:
                C.log_yaz("GitHub'a gönderilemedi: %s" % hata_, "HATA")
                return modal(MetinDialog(self, "GitHub'a yükle", "Gönderilemedi.\n\n%s" % hata_))
            self._exe_bekle(surum)
            modal(MetinDialog(self, "GitHub'a yüklendi", (
                "Sürüm %s GitHub'a gönderildi.\n\nGitHub birkaç dakika içinde exe'yi oluşturup sürümü yayımlayacak. "
                "Ardından programlar açılışta güncellemeyi bulur.\n\nBu bilgisayardaki exe de, yeni sürüm hazır "
                "olunca arka planda kendiliğinden değiştirilecek; bitince haber vereceğim. Bu sırada exe'yi "
                "açmayın.\n\nYayının durumunu Actions sayfasında görebilirsiniz: yeşil işaret tamamlandı, "
                "kırmızı işaret bir hata olduğunu gösterir." % surum),
                [("Actions sayfasını aç", lambda ev: C.dosyayi_ac(YA.ACTIONS_SAYFASI)),
                 ("Sürümler sayfasını aç", lambda ev: C.dosyayi_ac(YA.SURUMLER_SAYFASI))]))
        self._arkaplanda("GitHub'a gönderiliyor (ilk seferde tarayıcıda oturum açmanız istenebilir)",
                         lambda: YA.yayimla(surum, maddeler, tarih), bitti)

    def _exe_bekle(self, surum):
        """GitHub yeni exe'yi yayımlayınca bu bilgisayardaki exe'yi arka planda değiştirir."""
        def is_():
            try:
                yol = YA.exe_hazir_olunca_degistir(surum, durum=lambda m: wx.CallAfter(self.durum, m))
                wx.CallAfter(son, yol, None)
            except Exception as e:
                wx.CallAfter(son, None, e)

        def son(yol, hata_):
            if getattr(self, "_kapaniyor", False):
                return
            self.durum("")
            if hata_ is not None:
                C.log_yaz("Exe değiştirilemedi: %s" % hata_, "UYARI")
                hata(self, "Bu bilgisayardaki exe güncellenemedi.\n\n%s" % hata_)
            else:
                C.log_yaz("Bu bilgisayardaki exe %s sürümüyle değiştirildi: %s" % (surum, yol))
                mesaj(self, "Sürüm %s GitHub'da yayımlandı ve bu bilgisayardaki exe de yenisiyle değiştirildi:\n%s"
                      % (surum, yol), "Exe güncellendi")
        threading.Thread(target=is_, daemon=True).start()

    # ------------------------------------------------------------ güncelleme
    def guncelleme_denetle(self, sessiz=True):
        """GitHub'daki son sürümü arka planda sorar. sessiz=True iken yalnız yeni sürüm varsa konuşur."""
        if getattr(self, "_guncelleme_suruyor", False):
            return
        self._guncelleme_suruyor = True
        if not sessiz:
            self.durum("Güncellemeler denetleniyor...")

        def is_():
            bilgi, hata_, veri_degisen = None, None, []
            try:
                try:
                    veri_degisen = GN.veri_guncelle(C.YOLLAR)
                except Exception as e:
                    C.log_yaz("Veri güncellemesi alınamadı: %s" % e, "UYARI")
                bilgi = GN.son_surum()
            except Exception as e:
                hata_ = e
            wx.CallAfter(self._guncelleme_sonucu, bilgi, hata_, veri_degisen, sessiz)
        threading.Thread(target=is_, daemon=True).start()

    def _guncelleme_sonucu(self, bilgi, hata_, veri_degisen, sessiz):
        self._guncelleme_suruyor = False
        if getattr(self, "_kapaniyor", False):
            return
        if veri_degisen:
            GN.veri_uygula(C.YOLLAR)
            C.log_yaz("Veri güncellemesi alındı: %s" % ", ".join(veri_degisen))
            if "takvim" in veri_degisen:
                try:
                    n = C.ram_takvimini_uygula(self.veri)
                    self.yaklasan.yenile()
                    if n:
                        self.durum("RAM takviminden %d yeni iş Yaklaşan İşler sayfasına eklendi." % n)
                except Exception as e:
                    C.log_yaz("RAM takvimi işlenemedi: %s" % e, "UYARI")
        if hata_ is not None:
            C.log_yaz("Güncelleme denetlenemedi: %s" % hata_, "UYARI")
            if not sessiz:
                hata(self, "Güncellemeler denetlenemedi: %s\n\nİnternet bağlantınızı kontrol edip yeniden deneyin."
                     % C.indirme_hatasi_aciklamasi(hata_))
            return
        self.veri.ayar_yaz("son_guncelleme_denetimi", datetime.date.today().isoformat())
        self.veri.ayar_yaz("son_guncelleme_saati", datetime.datetime.now().isoformat(timespec="seconds"))
        self.durum("")
        if not GN.yeni_mi(bilgi):
            if not sessiz:
                mesaj(self, "Programınız güncel (sürüm %s).%s" % (
                    C.SURUM, "\n\nRİBA bağlantıları gibi bilgiler de güncellendi." if veri_degisen else ""))
            return
        if sessiz:
            # Aynı sürüm için günde bir kez haber verilir; pencere kapalıysa (bildirim alanında) Windows bildirimi
            bugun_isareti = "%s|%s" % (bilgi["surum"], datetime.date.today().isoformat())
            if self.veri.ayar("son_guncelleme_haberi") == bugun_isareti:
                return
            self.veri.ayar_yaz("son_guncelleme_haberi", bugun_isareti)
            if not self.IsShown() or self.IsIconized():
                self._guncelleme_bildirimi(bilgi)
                return
        notlar = bilgi.get("notlar") or "(açıklama yok)"
        metin = ("Programın yeni bir sürümü var.\n\nKullandığınız sürüm: %s\nYeni sürüm: %s\n\nYenilikler:\n%s\n\n"
                 "Güncelleme sırasında program önce yedek alır, kapanır ve yeni sürümle yeniden açılır. "
                 "Bilgileriniz, formlarınız ve yedekleriniz olduğu gibi kalır." % (C.SURUM, bilgi["surum"], notlar))
        if not GN.exe_mi():
            modal(MetinDialog(self, "Yeni sürüm var", metin + "\n\nProgramı Python ile çalıştırıyorsunuz; yeni sürümü "
                                                              "sürümler sayfasından indirebilirsiniz.",
                              [("Sürümler sayfasını aç", lambda ev: C.dosyayi_ac(bilgi["sayfa"]))]))
            return
        modal(MetinDialog(self, "Yeni sürüm var", metin))
        if evet_mi(self, "Program şimdi güncellensin mi?", "Güncelleme"):
            self.guncelle(bilgi)

    def _guncelleme_bildirimi(self, bilgi):
        """Pencere kapalıyken yeni sürümü Windows bildirimiyle haber verir."""
        baslik = "%s: yeni sürüm var (%s)" % (C.PROGRAM_ADI, bilgi["surum"])
        satirlar = ["Kullandığınız sürüm %s. Güncellemek için 'Şimdi güncelle'ye basın." % C.SURUM]

        def is_():
            ok, neden = H.windows_bildirimi(baslik, satirlar, hatirlatma=False,
                                            eylemler=[("Şimdi güncelle", "guncelle"), ("Programı aç", "pencere")],
                                            acilis="guncelle")
            if not ok:
                C.log_yaz("Güncelleme bildirimi gösterilemedi: %s" % neden, "UYARI")
                wx.CallAfter(self._guncelleme_balonu, baslik, satirlar)
        threading.Thread(target=is_, daemon=True).start()

    def _guncelleme_balonu(self, baslik, satirlar):
        tepsi = getattr(self, "tepsi", None)
        if tepsi:
            try:
                tepsi.ShowBalloon(baslik, " ".join(satirlar))
            except Exception:
                pass

    def guncelle(self, bilgi):
        ilerleme = wx.ProgressDialog("Güncelleme", "Yeni sürüm indiriliyor, lütfen bekleyin...", parent=self,
                                     style=wx.PD_APP_MODAL | wx.PD_AUTO_HIDE)
        sonuc = {}

        def is_():
            try:
                sonuc["yol"] = GN.indir_ve_denetle(bilgi)
            except Exception as e:
                sonuc["hata"] = e
            wx.CallAfter(bitti)

        def nabiz():
            if "yol" not in sonuc and "hata" not in sonuc:
                try:
                    ilerleme.Pulse()
                except RuntimeError:
                    return
                wx.CallLater(300, nabiz)

        def bitti():
            try:
                ilerleme.Hide()  # Windows'ta ilerleme penceresi bazen kapanmadan ekranda kalıyordu
                ilerleme.Destroy()
            except RuntimeError:
                pass
            if "hata" in sonuc:
                C.log_yaz("Güncelleme indirilemedi: %s" % sonuc["hata"], "HATA")
                hata(self, "Güncelleme indirilemedi: %s\n\nProgramınız değişmedi; daha sonra Yardım menüsünden "
                           "'Güncellemeleri denetle' ile yeniden deneyebilirsiniz."
                     % C.indirme_hatasi_aciklamasi(sonuc["hata"]))
                return
            try:
                GN.degistir_ve_yeniden_baslat(sonuc["yol"])
            except Exception as e:
                C.log_yaz("Güncelleme başlatılamadı: %s" % e, "HATA")
                hata(self, "Güncelleme başlatılamadı: %s" % e)
                return
            C.log_yaz("Sürüm %s'e güncelleniyor." % bilgi["surum"])
            if not C.kurulu_mu():  # kurulu programda kurulum çoktan başladı; mesaj beklenmeden kapanılır
                mesaj(self, "Yeni sürüm indirildi. Program şimdi yedek alıp kapanacak ve birkaç saniye içinde yeni "
                            "sürümle yeniden açılacak.", "Güncelleme")
            else:
                self.SetStatusText("Yeni sürüm kuruluyor; program birkaç saniye içinde yeniden açılacak...")
            self._tasima_soruldu = True  # güncelleme kapanışında taşıma sorusu sorulmaz
            self._cikis = True
            self.kapat(None)
        threading.Thread(target=is_, daemon=True).start()
        nabiz()

    def otomatik_yedek(self, sebep):
        try:
            _, mesajlar = self.yedekleyici.yedek_al(sebep)
            self.durum("Otomatik yedek alındı: %s" % C.okunur_tarih())
            if mesajlar:
                self.durum(mesajlar[0])
        except Exception as e:
            C.log_yaz("Otomatik yedek alınamadı: %s" % e, "HATA")
            self.durum("Otomatik yedek alınamadı: %s" % e)
        self.yedek.yenile()

    def saatlik(self, e):
        if self.yedekleyici.gun_yedegi_gerekli_mi():
            self.otomatik_yedek("günlük")
        # Program günlerce açık kalsa da güncellemeler 4 saatte bir denetlenir
        try:
            son = datetime.datetime.fromisoformat(self.veri.ayar("son_guncelleme_saati") or "2000-01-01T00:00:00")
        except ValueError:
            son = datetime.datetime(2000, 1, 1)
        if datetime.datetime.now() - son >= datetime.timedelta(hours=4):
            self.guncelleme_denetle(sessiz=True)
        try:
            # Program günlerce açık kalırsa takvimdeki takipler güncel kalsın (yeni eğitim yılının toplantıları vb.)
            OZ.takvimi_esitle(self.veri)
            TP.takvimi_esitle(self.veri)
            RD.takvimi_esitle(self.veri)
        except Exception as h:
            C.log_yaz("Saatlik takvim eşitleme: %s" % h, "UYARI")

    def baslik_guncelle(self):
        okul = self.veri.ayar("okul_adi")
        self.SetTitle("%s %s%s" % (C.PROGRAM_ADI, C.SURUM, (" - " + okul) if okul else ""))

    def durum(self, metin):
        self.SetStatusText(metin)

    def sayfa_degisti(self, e):
        sayfa = self.nb.GetPage(e.GetSelection())
        if hasattr(sayfa, "yenile"):
            sayfa.yenile()
        e.Skip()

    def tum_yenile(self):
        for sayfa in (self.yaklasan, self.okul, self.formlar, self.toplama, self.ozel, self.toplanti, self.randevular,
                      self.gecmis, self.yedek):
            try:
                sayfa.yenile()
            except Exception:
                C.log_yaz(traceback.format_exc(), "HATA")
        self.baslik_guncelle()

    # ------------------------------------------------------------ bildirim alanı ve hatırlatmalar
    def tepsi_olustur(self):
        if self.tepsi is None:
            try:
                self.tepsi = Tepsi(self)
            except Exception as e:
                C.log_yaz("Bildirim alanı simgesi oluşturulamadı: %s" % e, "UYARI")
                self.tepsi = None

    def goster(self):
        if self.IsIconized():
            self.Iconize(False)
        self.Show()
        self.Raise()
        if not self._acilis_yapildi:
            wx.CallLater(300, self.acilis_bir_kez)

    def acilis_bir_kez(self):
        if self._acilis_yapildi:
            return
        self._acilis_yapildi = True
        self.acilis()
        bekleyen = H.bekleyenler(self.veri)[0]
        if bekleyen and self.IsShown():
            wx.CallLater(1500, self.hatirlatmalari_goster)
        elif GN.exe_mi() and not C.kurulu_mu() and self.veri.ayar("kurulum_onerisi") != "1" and self.IsShown():
            wx.CallLater(2500, self.kurulum_onerisi)

    KURULUM_ACIKLAMASI = (
        "Programın kurulumlu sürümü var. Kurulumlu sürüm bilgisayara diğer programlar gibi kurulur, masaüstüne ve "
        "Başlat menüsüne kısayol koyar. Tek exe dosyasına göre virüs programlarınca 'zararlı' sanılması çok daha "
        "azdır.\n\nGeçiş şöyle olur:\n"
        "1. Program kurulum dosyasını indirir, yedek alır ve kapanır.\n"
        "2. Kurulum penceresi açılır; 'İleri' ve 'Kur' düğmeleriyle kurulum tamamlanır (yönetici izni gerekmez).\n"
        "3. Kurulan program açılınca bilgilerinizi bu klasörden Belgeler\\Rehberlik İş Takip klasörüne taşımayı "
        "önerir; 'Bilgileri bu klasöre taşı' seçilir.\n\n"
        "Bu klasördeki exe dosyası silinmez; geçiş bitince isterseniz kendiniz silebilirsiniz.")

    def kurulum_onerisi(self):
        """Tek exe kullananlara kurulumlu sürümü bir kez önerir."""
        if self.veri.ayar("kurulum_onerisi") == "1":
            return
        self.veri.ayar_yaz("kurulum_onerisi", "1")
        if evet_mi(self, self.KURULUM_ACIKLAMASI + "\n\nŞimdi kurulumlu sürüme geçilsin mi? (Daha sonra Yardım "
                         "menüsündeki 'Kurulumlu sürüme geç' ile de geçebilirsiniz.)", "Kurulumlu sürüm"):
            self.kuruluma_gec(soru=False)

    def kuruluma_gec(self, soru=True):
        """Tek exe'den kurulumlu sürüme geçiş: kurulum dosyasını indirir, program kapanınca kurulumu açar."""
        if soru and not evet_mi(self, self.KURULUM_ACIKLAMASI + "\n\nKurulumlu sürüme geçilsin mi?",
                                "Kurulumlu sürüme geç"):
            return
        ilerleme = wx.ProgressDialog("Kurulumlu sürüm", "Kurulum dosyası indiriliyor, lütfen bekleyin...",
                                     parent=self, style=wx.PD_APP_MODAL | wx.PD_AUTO_HIDE)
        sonuc = {}

        def is_():
            try:
                bilgi = GN.son_surum()
                sonuc["yol"] = GN.indir_ve_denetle(bilgi, kurulum=True)
            except Exception as e:
                sonuc["hata"] = e
            wx.CallAfter(bitti)

        def nabiz():
            if "yol" not in sonuc and "hata" not in sonuc:
                try:
                    ilerleme.Pulse()
                except RuntimeError:
                    return
                wx.CallLater(300, nabiz)

        def bitti():
            try:
                ilerleme.Hide()
                ilerleme.Destroy()
            except RuntimeError:
                pass
            if "hata" in sonuc:
                C.log_yaz("Kurulum dosyası indirilemedi: %s" % sonuc["hata"], "HATA")
                hata(self, "Kurulum dosyası indirilemedi: %s\n\nDaha sonra Yardım menüsünden yeniden "
                           "deneyebilirsiniz." % C.indirme_hatasi_aciklamasi(sonuc["hata"]))
                return
            try:
                GN.kuruluma_gec(sonuc["yol"])
            except Exception as e:
                C.log_yaz("Kuruluma geçiş başlatılamadı: %s" % e, "HATA")
                hata(self, "Kurulum başlatılamadı: %s" % e)
                return
            C.log_yaz("Kurulumlu sürüme geçiliyor.")
            mesaj(self, "Kurulum dosyası indirildi. Program şimdi yedek alıp kapanacak ve kurulum penceresi açılacak.",
                  "Kurulumlu sürüm")
            self._tasima_soruldu = True
            self._cikis = True
            self.kapat(None)

        threading.Thread(target=is_, daemon=True).start()
        wx.CallLater(300, nabiz)

    def cikis(self):
        """Programı tamamen kapatır (hatırlatmalar durur)."""
        self._cikis = True
        self.Close()

    def hatirlatma_durumu(self):
        n = len(H.bekleyenler(self.veri)[0])
        metin = "%s - %s" % (C.PROGRAM_ADI, ("%d bekleyen hatırlatma" % n) if n else "bekleyen hatırlatma yok")
        if self.tepsi is not None:
            self.tepsi.ipucu(metin)
        return n

    def hatirlatmalari_goster(self):
        if getattr(self, "_hat_dialog", False):
            return
        self.goster()
        self._hat_dialog = True
        try:
            with HatirlatmaDialog(self, self) as d:
                d.ShowModal()
        finally:
            self._hat_dialog = False
        self.hatirlatma_durumu()
        self.yaklasan.yenile()

    def hatirlatma_ayarlari(self):
        with HatirlatmaAyarDialog(self, self) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            d.kaydet()
        ay = H.ayarlar(self.veri)
        if not H.acilista_baslat(ay["oto_baslat"]) and ay["oto_baslat"] and H.windows_mu() \
                and getattr(sys, "frozen", False):
            hata(self, "Windows açılışına eklenemedi. Ayrıntı hata kayıtlarında.")
        if ay["tepside_calis"]:
            self.tepsi_olustur()
        self.hatirlatma_denetle()
        self.durum("Hatırlatma ayarları kaydedildi.")

    def hatirlatma_denetle(self, e=None):
        """Dakikada bir: vadesi gelen hatırlatmaları Windows bildirimiyle gösterir."""
        if getattr(self, "_kapaniyor", False) or getattr(self, "_bildirim_suruyor", False):
            return
        try:
            bekleyen, yeni, tekrar = H.bekleyenler(self.veri)
        except Exception as ex:
            C.log_yaz("Hatırlatma denetlenemedi: %s" % ex, "HATA")
            return
        self.hatirlatma_durumu()
        if bekleyen:
            self.whatsapp_hatirlat(bekleyen)
        gosterilecek = yeni + [h for h in tekrar if h not in yeni]
        if not gosterilecek or getattr(self, "_hat_dialog", False):
            return
        baslik = ("Hatırlatma: %s" % bekleyen[0]["neden"]) if len(bekleyen) == 1 else \
            ("%d iş hatırlatması" % len(bekleyen))
        satirlar = H.ozet_metni(bekleyen) if len(bekleyen) > 1 else [bekleyen[0]["ad"]]
        self._bildirim_suruyor = True

        def is_():
            try:
                tamam, aciklama = H.windows_bildirimi(baslik, satirlar)
            except Exception as ex:
                tamam, aciklama = False, str(ex)
            wx.CallAfter(self._bildirim_sonucu, tamam, aciklama, baslik, satirlar, gosterilecek)
        threading.Thread(target=is_, daemon=True).start()

    def _bildirim_sonucu(self, tamam, aciklama, baslik, satirlar, gosterilecek):
        self._bildirim_suruyor = False
        if getattr(self, "_kapaniyor", False):
            return
        H.gosterildi_isaretle(self.veri, gosterilecek)
        if tamam:
            return
        C.log_yaz("Windows bildirimi yerine yedek yol kullanıldı: %s" % aciklama, "UYARI")
        # Yedek yol: bildirim alanı balonu ve program penceresi
        if self.tepsi is not None:
            try:
                self.tepsi.ShowBalloon(baslik, "\n".join(satirlar[:3]))
            except Exception:
                pass
        if "kapatmış" in aciklama and self.veri.ayar("bildirim_uyarisi") != datetime.date.today().isoformat():
            self.veri.ayar_yaz("bildirim_uyarisi", datetime.date.today().isoformat())
            self.goster()
            hata(self, aciklama)
        if self.IsShown() or H.windows_mu() is False:
            self.hatirlatmalari_goster()

    def whatsapp_hatirlat(self, bekleyen):
        """İsteğe bağlı: öğretmenin kendi telefonuna WhatsApp hatırlatması (yalnız bilgisayar boştayken)."""
        ay = H.ayarlar(self.veri)
        tel = C.numara_temizle(ay["whatsapp_tel"])
        if not (ay["whatsapp"] and tel) or getattr(self, "_wa_suruyor", False):
            return
        adaylar = [h for h in bekleyen if not h.get("whatsapp")]
        if not adaylar or H.bosta_dakika() < H.BOSTA_DAKIKA:
            return
        if any(isinstance(w, GonderDialog) and w.IsShown() for w in wx.GetTopLevelWindows()):
            return
        metin = H.whatsapp_metni(self.veri, adaylar)
        self._wa_suruyor = True
        kayit = C.gonderim_kaydi({"ad": "Kendime (hatırlatma)", "telefon": ay["whatsapp_tel"]},
                                 "Hatırlatma (kendime)", "Yaklaşan işler", metin, [])

        def is_():
            try:
                C.tek_gonderim(kayit, tel, metin, [])
            except Exception as ex:
                kayit.update(sonuc="HATALI", aciklama=str(ex))
            wx.CallAfter(bitti)

        def bitti():
            self._wa_suruyor = False
            try:
                C.rapor_yaz(self.veri, [kayit])
            except Exception as ex:
                C.log_yaz("Hatırlatma gönderimi rapora yazılamadı: %s" % ex, "UYARI")
            H.whatsapp_isaretle(self.veri, [h["anahtar"] for h in adaylar], kayit.get("sonuc") or "?")
        threading.Thread(target=is_, daemon=True).start()

    def istek_denetle(self, e=None):
        for k in istekleri_al():
            if k == "gordum":
                bekleyen = H.bekleyenler(self.veri)[0]
                H.goruldu_isaretle(self.veri, [h["anahtar"] for h in bekleyen])
                self.hatirlatma_durumu()
                self.yaklasan.yenile()
            elif k == "ac":
                self.hatirlatmalari_goster() if H.bekleyenler(self.veri)[0] else self.goster()
            elif k == "pencere":
                self.goster()
            elif k == "guncelle":
                self.goster()
                wx.CallLater(500, lambda: self.guncelleme_denetle(sessiz=False))

    def ogrenciye_git(self, takvim_id):
        """Takvimdeki form hatırlatmasından Özel Eğitim sayfasında ilgili öğrenciye gider."""
        k = self.veri.takvim_kaydi(takvim_id)
        self.nb.SetSelection(self.nb.FindPage(self.ozel))
        self.ozel.yenile()
        try:
            self.ozel.secili_yap(int(k["anahtar"].split("|")[1]))
        except (TypeError, ValueError, IndexError, KeyError):
            self.ozel.liste.SetFocus()

    def randevuya_git(self, takvim_id, duzenle=False):
        """Takvimdeki randevu kaydından Randevular sayfasında ilgili randevuya gider."""
        k = self.veri.takvim_kaydi(takvim_id)
        self.nb.SetSelection(self.nb.FindPage(self.randevular))
        self.randevular.yenile()
        try:
            rid = int(k["anahtar"].split("|")[1])
        except (TypeError, ValueError, IndexError, KeyError):
            return self.randevular.liste.SetFocus()
        self.randevular.secili_yap(rid)
        if duzenle:
            self.randevular.duzenle(None)

    def toplantiya_git(self, takvim_id, planla=False):
        """Takvimdeki toplantı kaydından Toplantılar sayfasında ilgili toplantıya gider."""
        k = self.veri.takvim_kaydi(takvim_id)
        self.nb.SetSelection(self.nb.FindPage(self.toplanti))
        self.toplanti.yenile()
        try:
            tid = int(k["anahtar"].split("|")[1])
        except (TypeError, ValueError, IndexError, KeyError):
            return self.toplanti.liste.SetFocus()
        self.toplanti.secili_yap(tid)
        if planla:
            self.toplanti.planla(None)

    def ise_git(self, tid):
        """İş Takibi sayfasını açıp verilen işi seçer."""
        self.nb.SetSelection(self.nb.FindPage(self.toplama))
        self.toplama.toplamayi_sec(tid)
        self.toplama.liste.SetFocus()

    def alici_listesi(self, toplama=None, sadece_bekleyen=False):
        """WhatsApp alıcıları: toplama verilirse şubelerin sınıf öğretmenleri, yoksa bütün öğretmenler."""
        if toplama:
            liste, gorulen = [], {}
            for r in self.veri.teslim_listesi(toplama["id"]):
                if sadece_bekleyen and r["durum"] == "teslim":
                    continue
                if r["ogretmen_id"] and r["ogretmen_id"] in gorulen:
                    gorulen[r["ogretmen_id"]]["sube"] += ", " + r["sube"]
                    continue
                a = {"ad": r["ogretmen"] or "", "telefon": r["telefon"] or "", "sube": r["sube"],
                     "ogretmen_id": r["ogretmen_id"], "secili": bool(r["ogretmen_id"]), "sube_id": r["sube_id"]}
                if r["ogretmen_id"]:
                    gorulen[r["ogretmen_id"]] = a
                liste.append(a)
            return liste
        subeleri = {}
        for s in self.veri.subeler_sirali():
            if s["ogretmen_id"]:
                subeleri.setdefault(s["ogretmen_id"], []).append(s["ad"])
        return [{"ad": o["ad_soyad"], "telefon": o["telefon"], "sube": ", ".join(subeleri.get(o["id"], [])),
                 "ogretmen_id": o["id"], "secili": False} for o in self.veri.ogretmenler()]

    def yazdir(self, yol, kopya, subeler):
        basliklar = ["%s - %s" % (s["ad"], s.get("ogretmen") or "") if s.get("ogretmen") else s["ad"] for s in subeler]
        wx.BeginBusyCursor()
        try:
            ok, aciklama, _ = C.yazdir(yol, kopya, basliklar)
        except Exception as e:
            ok, aciklama = False, "Yazdırma hazırlanamadı: %s" % e
            C.log_yaz(traceback.format_exc(), "HATA")
        finally:
            wx.EndBusyCursor()
        self.durum(aciklama)
        if not ok:
            hata(self, aciklama)

    def kapat(self, e):
        """Kapatma düğmesi: hatırlatmalar için bildirim alanında çalışmayı sürdürür (ayar açıksa).
        Gerçek kapanışta yedek alır ve programı kesin olarak kapatır."""
        if getattr(self, "_kapaniyor", False):
            return
        if (e is not None and e.CanVeto() and not self._cikis and self.tepsi is not None
                and H.ayarlar(self.veri)["tepside_calis"]):
            self.Hide()
            if self.veri.ayar("tepsi_bilgisi_verildi") != "1":
                self.veri.ayar_yaz("tepsi_bilgisi_verildi", "1")
                self.tepsi.ShowBalloon(C.PROGRAM_ADI, "Program hatırlatmalar için saatin yanındaki bildirim "
                                                      "alanında çalışmaya devam ediyor. Tamamen kapatmak için "
                                                      "simgeye sağ tıklayıp Çıkış'ı seçin.")
            return
        if (e is None or e.CanVeto()) and not getattr(self, "_tasima_soruldu", False):
            self._tasima_soruldu = True
            d = self.yedekleyici.tasima_durumu()
            if (d["son_paket"] and d["degisiklik"] and self.veri.ayar("tasima_cikis_hatirlat", "1") == "1"):
                self.goster()
                c = wx.MessageBox("Son taşıma dosyasından sonra bu bilgisayarda değişiklik yaptınız. Diğer "
                                  "bilgisayarda (ör. evde ya da okulda) çalışacaksanız şimdi taşıma dosyası "
                                  "oluşturulsun mu?\n\n(Bu soruyu Yedekleme sayfasından kapatabilirsiniz.)",
                                  "Taşıma dosyası", wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION, self)
                if c == wx.CANCEL:
                    self._tasima_soruldu = False
                    self._cikis = False
                    if e is not None:
                        e.Veto()
                    return
                if c == wx.YES:
                    tasima_dosyasi_olustur(self, self)
        self._kapaniyor = True
        try:
            for z in (getattr(self, "hat_zaman", None), getattr(self, "istek_zaman", None)):
                if z:
                    z.Stop()
            if self.tepsi is not None:
                self.tepsi.RemoveIcon()
                self.tepsi.Destroy()
                self.tepsi = None
        except Exception:
            pass
        try:
            self.zamanlayici.Stop()
            self.durum("Kapatılıyor, yedek alınıyor...")
            wx.BeginBusyCursor()
            self.yedekleyici.yedek_al("kapanış")
        except Exception as ex:
            C.log_yaz("Kapanış yedeği alınamadı: %s" % ex, "HATA")
        finally:
            if wx.IsBusy():
                wx.EndBusyCursor()
        self.veri.kapat()
        # Açık kalmış bir pencere varsa onları da kapat
        for w in wx.GetTopLevelWindows():
            if w is not self:
                try:
                    w.Destroy()
                except Exception:
                    pass
        self.Hide()
        self.Destroy()
        wx.CallAfter(wx.GetApp().ExitMainLoop)


def hata_yakala(tur, deger, iz):
    metin = "".join(traceback.format_exception(tur, deger, iz))
    C.log_yaz(metin, "HATA")
    try:
        cevap = wx.MessageBox("Beklenmeyen bir hata oluştu. Ayrıntılar programın klasöründeki Veriler\\log.txt dosyasına "
                              "yazıldı.\n\n%s\n\nBu hatayı program yöneticisine bildirmek ister misiniz?" % deger,
                              "Hata", wx.YES_NO | wx.ICON_ERROR)
        ana = wx.GetApp().GetTopWindow() if wx.GetApp() else None
        if cevap == wx.YES and ana is not None and hasattr(ana, "veri"):
            hata_bildir(ana, ana, "Beklenmeyen hata: %s\n\nO sırada şunu yapıyordum: " % deger)
    except Exception:
        pass


def main():
    sys.excepthook = hata_yakala
    app = wx.App(False)
    komut = protokol_komutu(sys.argv[1:])
    tekil = wx.SingleInstanceChecker("RehberlikIsTakip-%s" % wx.GetUserId())
    if tekil.IsAnotherRunning():
        # Açık olan programa ilet: pencereyi öne getir ya da bildirimdeki düğmenin isteğini yap
        if komut != "arkaplan":
            istek_yaz({"ac": "ac", "gordum": "gordum", "guncelle": "guncelle"}.get(komut, "pencere")
                      if "--protokol" in sys.argv else "pencere")
        return
    tasima = ""
    onceki = C.onceki_konum_bilgisi(C.YOLLAR)
    if onceki:
        if C.kurulu_mu():
            soru = ("Kurulumlu sürüm açıldı. Programı daha önce tek exe olarak kullanmışsınız; bilgileriniz şu klasörde "
                    "duruyor:\n%s\n\nKurulumlu sürüm bilgileri şu klasörde tutar:\n%s\n\nBilgileriniz bu klasöre "
                    "kopyalansın mı? (Önerilen: 'Bilgileri bu klasöre taşı'. Eski klasördeki exe ve diğer dosyalar "
                    "silinmez.)" % (onceki, C.YOLLAR.kok))
        else:
            soru = ("Program daha önce başka bir klasörde kullanılmış ve bilgileriniz orada duruyor:\n%s\n\n"
                    "Program şimdi şu klasörde çalışıyor:\n%s\n\nNe yapılsın?" % (onceki, C.YOLLAR.kok))
        d = wx.MessageDialog(None, soru,
                             C.PROGRAM_ADI, wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
        d.SetYesNoCancelLabels("Bilgileri bu klasöre taşı", "Eski klasörü kullanmaya devam et", "Boş başla")
        cevap = d.ShowModal()
        d.Destroy()
        if cevap == wx.ID_YES:
            try:
                C.klasoru_tasi(onceki, C.YOLLAR)
                tasima = "Bilgileriniz bu klasöre taşındı:\n%s" % C.YOLLAR.kok
            except Exception as e:
                C.log_yaz("Klasör taşınamadı: %s" % e, "HATA")
                wx.MessageBox("Bilgiler taşınamadı (%s). Program eski klasörle açılacak." % e, C.PROGRAM_ADI)
                C.YOLLAR = C.Yollar(onceki)
        elif cevap == wx.ID_NO:
            C.YOLLAR = C.Yollar(onceki)
    else:
        try:
            tasima = C.eski_konumdan_tasi(C.YOLLAR)
        except Exception as e:
            C.log_yaz("Eski konumdan taşınamadı: %s" % e, "HATA")
    C.son_konum_yaz(C.YOLLAR.kok)
    pencere = AnaPencere(komut)
    app.SetTopWindow(pencere)
    if tasima:
        wx.CallLater(1500, lambda: mesaj(pencere, tasima))
    if komut == "gordum":
        istek_yaz("gordum")  # program kapalıyken bildirimdeki 'Gördüm'e basıldı; arka planda başlar
    elif komut == "ac" and "--protokol" in sys.argv:
        istek_yaz("ac")
    elif komut == "guncelle":
        istek_yaz("guncelle")  # program kapalıyken bildirimdeki 'Şimdi güncelle'ye basıldı
    if komut not in ("arkaplan", "gordum"):
        pencere.Show()
    app.MainLoop()
    del tekil
    sys.exit(0)


if __name__ == "__main__":
    main()
