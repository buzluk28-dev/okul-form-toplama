# -*- coding: utf-8 -*-
"""
Okul Form Toplama 1.0
Okul rehber öğretmenlerinin sınıf öğretmenlerinden form toplamasını kolaylaştırır:
form kütüphanesi (ÖRGM form haritası), teslim takibi, WhatsApp hatırlatması, risk haritası veri girişi,
gönderim raporu ve otomatik yedekleme.
Hazırlayan: Çubuk Rehberlik ve Araştırma Merkezi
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
                                     ("ram_eposta", "RAM'in e-posta adresi:", 260)):
            ust.Add(wx.StaticText(k, label=etiket), 0, wx.ALIGN_CENTER_VERTICAL)
            t = wx.TextCtrl(k, size=(gen, -1))
            ust.Add(t, 0)
            self.alanlar[anahtar] = t
        kutu.Add(ust, 0, wx.ALL, 4)
        dugme(k, kutu, "Okul bilgilerini kaydet", self.okul_kaydet)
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
            t.SetValue(self.veri.ayar(a))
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
            self.veri.ayar_yaz(a, t.GetValue().strip())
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
            hata(parent, "Gönderilecek öğretmen yok. Bu toplamadaki şubelere Okul Bilgileri sayfasında sınıf "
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
        s.Add(wx.StaticText(self, label="Mesaj metni. Kendiliğinden doldurulanlar: " +
                            ", ".join("%s %s" % (k, v.lower()) for k, v in C.SABLON_ANAHTARLARI.items())), 0, wx.ALL, 8)
        self.metin = wx.TextCtrl(self, value=sablon, style=wx.TE_MULTILINE, size=(-1, 120))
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
        alanlar = dict(self.alanlar, ad=a["ad"], sube=a.get("sube", ""))
        if self.son_tarih is not None:
            alanlar["son_tarih"] = self.son_tarih.GetValue().strip()
        return C.mesaj_olustur(self.metin.GetValue(), alanlar)

    def onizle(self, e):
        secili = list(self.liste.GetCheckedItems())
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
# FORM TOPLAMA SAYFASI
# ================================================================
class YeniToplamaDialog(wx.Dialog):
    def __init__(self, parent, formlar, subeler):
        super().__init__(parent, title="Yeni form toplama", size=(560, 600),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.formlar = formlar
        self.subeler = subeler
        s = wx.BoxSizer(wx.VERTICAL)
        self.form = etiketli(self, s, "Toplanacak form:", lambda: wx.Choice(self, choices=[
            ("%s %s" % (f["kod"], f["ad"])).strip() for f in formlar]))
        self.form.Bind(wx.EVT_CHOICE, self.form_secildi)
        self.ad = etiketli(self, s, "Toplamanın adı:", lambda: wx.TextCtrl(self), genislik=320)
        self.tarih = etiketli(self, s, "Son teslim tarihi:", lambda: wx.adv.DatePickerCtrl(
            self, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY))
        self.tarih.SetValue(wx.DateTime.Now().Add(wx.DateSpan(days=7)))
        s.Add(wx.StaticText(self, label="Formu verecek şubeler:"), 0, wx.LEFT | wx.TOP, 8)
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
        if formlar:
            self.form.SetSelection(0)
            self.form_secildi(None)
        self.form.SetFocus()

    def form_secildi(self, e):
        f = self.formlar[self.form.GetSelection()]
        self.ad.SetValue("%s %s" % (f["ad"].replace(" (veri girişli)", ""), C.egitim_yili()))

    def tamam(self, e):
        if self.form.GetSelection() < 0:
            return hata(self, "Bir form seçin.")
        if not self.liste.GetCheckedItems():
            return hata(self, "En az bir şube işaretleyin.")
        e.Skip()

    def degerler(self):
        t = self.tarih.GetValue()
        tarih = datetime.date(t.GetYear(), t.GetMonth() + 1, t.GetDay()).isoformat()
        return (self.formlar[self.form.GetSelection()]["id"], self.ad.GetValue().strip(), tarih,
                [self.subeler[i]["id"] for i in self.liste.GetCheckedItems()])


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
            mesaj(self, "%s kaydedildi. Bütün şubelerin bilgileri girildi. Form Toplama sayfasında "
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
                                       "Bu toplamaya ait olmayan dosyaları boş bırakın.")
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
        ust.Add(wx.StaticText(self, label="Form toplama:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 4)
        self.secim = wx.Choice(self, size=(420, -1))
        self.secim.Bind(wx.EVT_CHOICE, lambda e: self.liste_yenile())
        ust.Add(self.secim, 0, wx.ALL, 4)
        dugme(self, ust, "Yeni toplama", self.yeni)
        dugme(self, ust, "Toplamayı sil", self.sil)
        s.Add(ust, 0, wx.EXPAND | wx.ALL, 4)
        self.ozet = wx.StaticText(self, label="")
        f = self.ozet.GetFont()
        f.SetWeight(wx.FONTWEIGHT_BOLD)
        self.ozet.SetFont(f)
        s.Add(self.ozet, 0, wx.ALL, 8)
        self.liste = liste_olustur(self, [("Şube", 70), ("Sınıf öğretmeni", 170), ("Durum", 150),
                                          ("Teslim tarihi", 170), ("Nasıl", 90), ("Hatırlatma", 80),
                                          ("Son hatırlatma", 170)])
        self.liste.Bind(wx.EVT_KEY_DOWN, self.tus)
        self.liste.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.veri_gir(None) if self._risk_mi() else None)
        s.Add(self.liste, 1, wx.EXPAND | wx.ALL, 6)
        d = wx.WrapSizer()
        dugme(self, d, "Teslim alındı", self.teslim, "Kâğıtla gelen form (Boşluk tuşu)")
        dugme(self, d, "Teslimi geri al", self.geri_al)
        self.veri_b = dugme(self, d, "Veri gir", self.veri_gir, "Risk haritası kâğıtlarındaki sayıları girin")
        dugme(self, d, "Gelen dosyaları al", self.gelen)
        dugme(self, d, "Şube formlarını yazdır", self.yazdir)
        dugme(self, d, "Formu WhatsApp'tan gönder", self.form_gonder)
        dugme(self, d, "Hatırlatma gönder", self.hatirlat)
        self.sablon_b = dugme(self, d, "Excel şablonlarını oluştur", self.sablonlar,
                              "Bilgisayarda dolduracak öğretmenler için kilitli Excel dosyaları")
        self.sonuc_b = dugme(self, d, "RAM'e gönderilecek dosyayı oluştur", self.sonuc_dosyasi,
                             "Risk haritası ya da RİBA okul sonuç çizelgesi; RAM'e e-postayla gönderilebilir")
        dugme(self, d, "Çıktılar klasörünü aç", lambda e: C.dosyayi_ac(self.veri.yollar.ciktilar))
        s.Add(d, 0, wx.ALL, 4)
        self.SetSizer(s)
        self.yenile()

    def yenile(self):
        eski = self._toplama()
        self.toplamalar = self.veri.toplamalar()
        self.secim.Set(["%s (son teslim %s)" % (t["ad"], C.okunur_tarih(t["son_tarih"], saatli=False))
                        for t in self.toplamalar] or ["Henüz toplama yok - 'Yeni toplama' düğmesine basın"])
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
            "Teslim edildi" if r["durum"] == "teslim" else ("Bekliyor - süresi geçti" if gecti else "Bekliyor"),
            C.okunur_tarih(r["teslim_tarihi"]) if r["teslim_tarihi"] else "", r["yol"],
            r["hatirlatma_sayisi"] or "", C.okunur_tarih(r["son_hatirlatma"]) if r["son_hatirlatma"] else "")
            for r in self.satirlar])
        for i, r in enumerate(self.satirlar):
            self.liste.SetItemBackgroundColour(i, RENK_TESLIM if r["durum"] == "teslim" else
                                               (RENK_GECIKTI if gecti else RENK_BEKLIYOR))
        teslim = sum(1 for r in self.satirlar if r["durum"] == "teslim")
        self.ozet.SetLabel("%s: %d şubeden %d tanesi teslim etti, %d tanesi bekliyor. Son teslim tarihi %s."
                           % (t["form_adi"] or t["ad"], len(self.satirlar), teslim, len(self.satirlar) - teslim,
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
                    self.veri.teslim_isaretle(t["id"], r["sube_id"], yeni)
                self.liste_yenile()
                self.ana.durum("%s: %s" % (", ".join(r["sube"] for r in secili),
                                           "teslim alındı" if yeni else "bekliyor olarak işaretlendi"))
        else:
            e.Skip()

    def yeni(self, e):
        subeler = self.veri.subeler_sirali()
        if not subeler:
            return hata(self, "Önce Okul Bilgileri sayfasında şubeleri ekleyin.")
        formlar = [f for f in self.veri.formlar() if f["veri_turu"] == "risk_program"] + \
                  [f for f in self.veri.formlar() if f["veri_turu"] != "risk_program"]
        with YeniToplamaDialog(self, formlar, subeler) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            fid, ad, tarih, sube_idleri = d.degerler()
        tid = self.veri.toplama_olustur(fid, ad, tarih, sube_idleri)
        self.yenile()
        for i, t in enumerate(self.toplamalar):
            if t["id"] == tid:
                self.secim.SetSelection(i)
        self.liste_yenile()
        self.ana.durum("Yeni toplama oluşturuldu: %s" % ad)

    def sil(self, e):
        t = self._toplama()
        if t and evet_mi(self, "'%s' toplaması silinsin mi? Teslim kayıtları ve girilen veriler silinir "
                               "(silmeden önce yedek alınır)." % t["ad"]):
            self.ana.yedekleyici.yedek_al("toplama silme öncesi")
            self.veri.toplama_sil(t["id"])
            self.yenile()

    def teslim(self, e):
        t = self._toplama()
        for r in self._secili():
            self.veri.teslim_isaretle(t["id"], r["sube_id"], True, "kağıt")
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
            return hata(self, "Bu toplamada şube kalmamış. Okul Bilgileri sayfasından şubeleri kontrol edin.")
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
        f = self.veri.form(t["form_id"])
        yol = self.veri.form_dosya_yolu(f) if f else ""
        if not yol or not os.path.exists(yol):
            return hata(self, "Bu toplamanın formunun dosyası kütüphanede bulunamadı.")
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
        else:
            f = self.veri.form(t["form_id"])
            yol = self.veri.form_dosya_yolu(f) if f else ""
            if not yol or not os.path.exists(yol):
                return hata(self, "Bu toplamanın formunun dosyası kütüphanede bulunamadı.")
            dosyalar = [yol]
        alicilar = self._alicilar(True)
        if not alici_yok_uyarisi(self, alicilar, True):
            return
        modal(GonderDialog(self, "Formu gönder: %s" % t["ad"], alicilar, C.VARSAYILAN_FORM_MESAJI,
                     {"form": t["form_adi"] or t["ad"], "son_tarih": C.okunur_tarih(t["son_tarih"], saatli=False)},
                     dosyalar, "Form gönderimi", t["id"], self.ana))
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
                         {"form": t["form_adi"] or t["ad"], "son_tarih": C.okunur_tarih(t["son_tarih"], saatli=False)},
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
            return mesaj(self, "Bütün şubeler formu teslim etmiş. Hatırlatma gerekmiyor.")
        if not alici_yok_uyarisi(self, alicilar, True):
            return
        modal(GonderDialog(self, "Hatırlatma gönder: %s" % t["ad"], alicilar, C.VARSAYILAN_HATIRLATMA,
                     {"form": t["form_adi"] or t["ad"], "son_tarih": C.okunur_tarih(t["son_tarih"], saatli=False)},
                     [], "Hatırlatma", t["id"], self.ana))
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
        m += "\n\nAşağıdaki düğmelerle dosyayı açabilir ya da RAM'e e-postayla gönderebilirsiniz."
        modal(MetinDialog(self, "RAM'e gönderilecek dosya", m, [
            ("Dosyayı aç", lambda ev: C.dosyayi_ac(hedef)),
            ("Klasörü aç", lambda ev: C.dosyayi_ac(os.path.dirname(hedef))),
            ("RAM'e e-postayla gönder", lambda ev: self.rama_eposta(t, hedef, eksik)),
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
            if not evet_mi(self, "Bu toplamada dosyayla (Excel) teslim edilmiş RİBA sınıf sonuç çizelgesi yok.\n"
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
        adres = self.veri.ayar("ram_eposta")
        if not adres:
            with wx.TextEntryDialog(self, "RAM'in e-posta adresini yazın (bir kez yazmanız yeterli, program hatırlar):",
                                    "RAM e-posta adresi") as td:
                if td.ShowModal() != wx.ID_OK:
                    return
                adres = td.GetValue().strip()
            if not C.eposta_gecerli_mi(adres):
                return hata(self, "E-posta adresi hatalı görünüyor: %s" % adres)
            self.veri.ayar_yaz("ram_eposta", adres)
            self.ana.okul.yenile()
        if eksik and not evet_mi(self, "Şu şubelerin bilgileri girilmedi: %s\nYine de gönderilsin mi?" % ", ".join(eksik)):
            return
        okul = self.veri.ayar("okul_adi") or "Okulumuz"
        dosyalar = dosya if isinstance(dosya, (list, tuple)) else [dosya]
        if konu is None:
            konu = "%s Okul Risk Haritası %s" % (okul, C.egitim_yili())
        if govde is None:
            govde = ("Sayın Yetkili,\n\n%s %s eğitim öğretim yılı okul risk haritası ektedir.\n\nBilgilerinize arz ederim."
                     "\n\n%s\nRehber Öğretmen\n%s" % (okul, C.egitim_yili(), self.veri.ayar("rehber_adi"), okul))
        ok, aciklama = C.outlook_taslak(adres, konu, govde, dosyalar)
        kayit = C.gonderim_kaydi({"ad": "RAM (%s)" % adres, "telefon": "", "sube": ""}, "RAM'e e-posta",
                                 t["ad"] if t else konu, konu, dosyalar, t["id"] if t else None)
        if ok:
            kayit.update(mesaj_durumu="E-POSTA HAZIRLANDI (Outlook'ta)", dosya_durumu="EKLENDİ",
                         sonuc="DOĞRULANAMADI", aciklama="Outlook'ta Gönder'e basılması gerekir")
            C.rapor_yaz(self.veri, [kayit])
            mesaj(self, "E-posta Outlook'ta hazırlandı: alıcı, konu, metin ve dosya ekli.\n\nOutlook penceresinde "
                        "kontrol edip Gönder düğmesine basın.")
        else:
            try:
                if wx.TheClipboard.Open():
                    wx.TheClipboard.SetData(wx.TextDataObject(adres))
                    wx.TheClipboard.Close()
            except Exception:
                pass
            C.dosyayi_ac(os.path.dirname(dosyalar[0]))
            mesaj(self, "Bu bilgisayarda Outlook ile e-posta hazırlanamadı (%s).\n\nKendi e-posta hesabınızdan "
                        "(ör. MEB e-posta) yeni bir e-posta açın:\n- Alıcı: %s (adres panoya kopyalandı, yapıştırabilirsiniz)\n"
                        "- Konu: %s\n- Ek: açılan klasördeki %s" % (
                            aciklama, adres, konu, ", ".join("'%s'" % os.path.basename(d) for d in dosyalar)))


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
          "düğmelerle dosyayı açabilir ya da RAM'e e-postayla gönderebilirsiniz.")
    konu = "%s RİBA Okul Sonuç Çizelgesi %s" % (okul, C.egitim_yili())
    govde = ("Sayın Yetkili,\n\n%s %s eğitim öğretim yılı RİBA okul sonuç çizelgesi ektedir.\n\nBilgilerinize arz "
             "ederim.\n\n%s\nRehber Öğretmen\n%s" % (okul, C.egitim_yili(), veri.ayar("rehber_adi"), okul))
    modal(MetinDialog(parent, "RİBA okul sonuç çizelgesi", m, [
        ("Dosyayı aç", lambda ev: [C.dosyayi_ac(y) for y in olusan]),
        ("Klasörü aç", lambda ev: C.dosyayi_ac(os.path.dirname(olusan[0]))),
        ("RAM'e e-postayla gönder", lambda ev: ana.toplama.rama_eposta(toplama, olusan, [], konu, govde)),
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
        self.f_ogr = self._secim(ust, "Öğretmen:", ["Tümü"])
        self.f_tur = self._secim(ust, "Mesaj türü:", ["Tümü", "Hatırlatma", "Form gönderimi"])
        self.f_sonuc = self._secim(ust, "Sonuç:", ["Tümü", "Başarılı olanlar", "Sorunlu olanlar"])
        dugme(self, ust, "Raporu Excel'de aç", self.rapor)
        s.Add(ust, 0, wx.ALL, 4)
        self.liste = liste_olustur(self, [("Tarih", 170), ("Öğretmen", 150), ("Şube", 60), ("Form", 180),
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
class YedekSayfasi(wx.Panel):
    def __init__(self, parent, ana):
        super().__init__(parent)
        self.ana = ana
        self.veri = ana.veri
        self.y = ana.yedekleyici
        s = wx.BoxSizer(wx.VERTICAL)
        self.durum_metin = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 170))
        s.Add(wx.StaticText(self, label="Yedekleme durumu:"), 0, wx.LEFT | wx.TOP, 8)
        s.Add(self.durum_metin, 0, wx.EXPAND | wx.ALL, 8)
        d = wx.WrapSizer()
        dugme(self, d, "Şimdi yedekle", self.simdi)
        dugme(self, d, "İkinci yedek yerini seç", self.ikinci_sec)
        dugme(self, d, "Şifre koy / değiştir", self.sifre_koy)
        dugme(self, d, "Şifreyi kaldır", self.sifre_kaldir)
        dugme(self, d, "Yedekten geri yükle", self.geri_yukle)
        dugme(self, d, "Başka bilgisayara taşı", self.tasi)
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
            secenekler = [os.path.join(b, "Okul Form Toplama Yedekleri") for b in bulut] + ["Başka bir klasör seç..."]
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
        ad = C.dosya_adi_temizle("Okul Form Toplama Taşıma - %s - %s.zip" % (
            self.veri.ayar("okul_adi") or "okul", C.okunur_tarih()))
        with wx.FileDialog(self, "Taşıma dosyasını nereye kaydedeyim? (ör. flash bellek)", defaultFile=ad,
                           wildcard="Yedek (*.zip)|*.zip", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
            if fd.ShowModal() != wx.ID_OK:
                return
            hedef = fd.GetPath()
        mesajlar = self.y.disa_aktar(hedef)
        self.yenile()
        mesaj(self, "Bütün bilgiler tek dosyaya kaydedildi:\n%s\n\nYeni bilgisayarda programı açıp Yedekleme sayfasında "
                    "'Yedekten geri yükle' ile bu dosyayı seçin.%s" % (hedef, ("\n\n" + "\n".join(mesajlar)) if mesajlar else ""))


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
        hedef = os.path.join(C.YOLLAR.ciktilar, "Okul Form Toplama Kullanım Kılavuzu.pdf")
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
    parcalar = [Paragraph("Okul Form Toplama %s - Kullanım Kılavuzu" % C.SURUM, ana), Spacer(1, 8)]
    for b, m in KILAVUZ:
        parcalar.append(Paragraph(escape(b), baslik))
        for p in m.split("\n\n"):
            parcalar.append(Paragraph(escape(p).replace("\n", "<br/>"), normal))
            parcalar.append(Spacer(1, 5))
    SimpleDocTemplate(hedef, pagesize=A4, leftMargin=50, rightMargin=50, topMargin=45, bottomMargin=45,
                      title="Okul Form Toplama Kullanım Kılavuzu").build(parcalar)
    return hedef


HOSGELDIN = """\
Okul Form Toplama programına hoş geldiniz.

Programı kullanmaya başlamak için şu adımları bir kez yapın:

1) Okul Bilgileri sayfasında okulunuzun bilgilerini yazın; öğretmenleri (ad soyad ve cep telefonu) ve şubeleri ekleyin. Excel'den toplu alabilirsiniz.

2) Yedekleme sayfasında "İkinci yedek yerini seç" ile flash bellek ya da OneDrive / Google Drive klasörü seçin. Program bilgilerinizi her gün kendiliğinden yedekler.

3) Form Kütüphanesi sayfasında "ÖRGM formlarını indir" düğmesine basın.

ÖNEMLİ: Öğretmenlere WhatsApp mesajı gönderebilmek için bu bilgisayarda WhatsApp masaüstü uygulaması kurulu ve oturumu açık olmalıdır. Microsoft Store'dan "WhatsApp" uygulamasını kurup telefonunuzdaki WhatsApp ile QR kodunu okutarak oturum açabilirsiniz.

Ayrıntılı bilgi için istediğiniz zaman F1 tuşuna basarak Kullanım Kılavuzu'nu açabilirsiniz.
"""


# ================================================================
# ANA PENCERE
# ================================================================
class AnaPencere(wx.Frame):
    def __init__(self):
        super().__init__(None, title=C.PROGRAM_ADI, size=(1180, 780))
        C.YOLLAR.hazirla()
        self.veri = C.Veri(C.YOLLAR)
        GN.eski_kopyayi_temizle()
        GN.veri_uygula(C.YOLLAR)  # önceden indirilmiş küçük veri güncellemesi (RİBA bağlantıları vb.)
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
        self.gecmis = GecmisSayfasi(self.nb, self)
        self.yedek = YedekSayfasi(self.nb, self)
        for sayfa, ad in ((self.toplama, "Form Toplama"), (self.formlar, "Form Kütüphanesi"),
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
        self.Centre()
        if wx.Display().GetClientArea().GetWidth() < 1300:
            self.Maximize()
        wx.CallLater(600, self.acilis)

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
        rb = dosya.Append(wx.ID_ANY, "&RİBA okul sonuç çizelgesi oluştur (dosyaları seçerek)...")
        rg = dosya.Append(wx.ID_ANY, "RİBA: &Google Forms yanıtlarını al...")
        rs = dosya.Append(wx.ID_ANY, "RİBA Google &Form şablonları...")
        dosya.AppendSeparator()
        cik = dosya.Append(wx.ID_EXIT, "Çı&kış")
        yardim = wx.Menu()
        kl = yardim.Append(wx.ID_HELP, "&Kullanım kılavuzu\tF1")
        hg = yardim.Append(wx.ID_ANY, "&Başlangıç adımları")
        wa = yardim.Append(wx.ID_ANY, "&WhatsApp hazırlığı")
        log = yardim.Append(wx.ID_ANY, "&Hata kayıtlarını (log) aç")
        vk = yardim.Append(wx.ID_ANY, "Programın &klasörünü aç")
        gd = yardim.Append(wx.ID_ANY, "&Güncellemeleri denetle")
        yn = yardim.Append(wx.ID_ANY, "&Yenilikler (sürüm notları)")
        ya = None
        if YA.kullanilabilir_mi():
            yardim.AppendSeparator()
            ya = yardim.Append(wx.ID_ANY, "GitHub'a &yükle (yeni sürüm yayımla)...")
        hk = yardim.Append(wx.ID_ABOUT, "&Hakkında")
        mb.Append(dosya, "&Dosya")
        mb.Append(yardim, "&Yardım")
        self.SetMenuBar(mb)
        self.Bind(wx.EVT_MENU, lambda e: self.yedek.simdi(None), yd)
        self.Bind(wx.EVT_MENU, lambda e: riba_dosya_secerek(self, self), rb)
        self.Bind(wx.EVT_MENU, lambda e: riba_google_al(self, self), rg)
        self.Bind(wx.EVT_MENU, lambda e: modal(GoogleSablonDialog(self)), rs)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), cik)
        self.Bind(wx.EVT_MENU, self.kilavuz, kl)
        self.Bind(wx.EVT_MENU, lambda e: modal(MetinDialog(self, "Başlangıç adımları", HOSGELDIN)), hg)
        self.Bind(wx.EVT_MENU, lambda e: modal(MetinDialog(self, "WhatsApp hazırlığı", KILAVUZ[4][1])), wa)
        self.Bind(wx.EVT_MENU, lambda e: os.path.exists(C.YOLLAR.log) and C.dosyayi_ac(C.YOLLAR.log), log)
        self.Bind(wx.EVT_MENU, lambda e: C.dosyayi_ac(C.YOLLAR.kok), vk)
        self.Bind(wx.EVT_MENU, lambda e: self.guncelleme_denetle(sessiz=False), gd)
        self.Bind(wx.EVT_MENU, self.yenilikler, yn)
        if ya is not None:
            self.Bind(wx.EVT_MENU, self.github_yukle, ya)
        self.Bind(wx.EVT_MENU, lambda e: mesaj(self, "%s %s\n\nOkul rehber öğretmenleri için form toplama, teslim "
                                                     "takibi ve WhatsApp hatırlatma programı.\n\nÇubuk Rehberlik ve "
                                                     "Araştırma Merkezi" % (C.PROGRAM_ADI, C.SURUM), "Hakkında"), hk)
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
                    modal(MetinDialog(self, "Yenilikler - Okul Form Toplama %s" % C.SURUM,
                                      "Program güncellendi. Bu sürümde neler değişti:\n\n" + metin))
        if ilk:
            self.veri.ayar_yaz("ilk_acilis", C.simdi_iso())
            modal(MetinDialog(self, "Hoş geldiniz", HOSGELDIN, [("Kullanım kılavuzunu aç", lambda e: self.kilavuz())]))
            if getattr(sys, "frozen", False) and evet_mi(self, "Programı kolay açabilmek için masaüstüne kısayol "
                                                               "oluşturulsun mu?", "Masaüstü kısayolu"):
                if not C.masaustu_kisayolu_olustur():
                    hata(self, "Kısayol oluşturulamadı. Programı exe dosyasına çift tıklayarak açabilirsiniz.")
            self.nb.SetSelection(2)
        else:
            uyari = self.yedekleyici.ikinci_yer_uyarisi()
            if uyari:
                hata(self, uyari)
        if self.yedekleyici.gun_yedegi_gerekli_mi():
            self.otomatik_yedek("günlük")
        # Günde bir kez, sessizce güncelleme denetimi
        if self.veri.ayar("son_guncelleme_denetimi") != datetime.date.today().isoformat():
            wx.CallLater(4000, lambda: self.guncelleme_denetle(sessiz=True))
        if self.veri.ayar("son_form_denetimi") != datetime.date.today().isoformat():
            wx.CallLater(15000, lambda: self.form_denetle(sessiz=True))

    def yenilikler(self, e=None):
        from oft_kilavuz import yenilikler_metni
        modal(MetinDialog(self, "Yenilikler - Okul Form Toplama %s" % C.SURUM, yenilikler_metni()))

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
            satirlar.append("DİKKAT: Değişen formlarla süren toplamalar var:")
            satirlar += ["- %s (%s)" % (t["ad"], t["form_adi"]) for t in suren]
            satirlar.append("Formun yeni hâlini indirdikten sonra Form Toplama sayfasında 'Formu WhatsApp'tan gönder' "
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
        if hata_ is not None:
            C.log_yaz("Güncelleme denetlenemedi: %s" % hata_, "UYARI")
            if not sessiz:
                hata(self, "Güncellemeler denetlenemedi: %s\n\nİnternet bağlantınızı kontrol edip yeniden deneyin."
                     % C.indirme_hatasi_aciklamasi(hata_))
            return
        self.veri.ayar_yaz("son_guncelleme_denetimi", datetime.date.today().isoformat())
        self.durum("")
        if not GN.yeni_mi(bilgi):
            if not sessiz:
                mesaj(self, "Programınız güncel (sürüm %s).%s" % (
                    C.SURUM, "\n\nRİBA bağlantıları gibi bilgiler de güncellendi." if veri_degisen else ""))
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
            mesaj(self, "Yeni sürüm indirildi. Program şimdi yedek alıp kapanacak ve birkaç saniye içinde yeni "
                        "sürümle yeniden açılacak.", "Güncelleme")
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
        for sayfa in (self.okul, self.formlar, self.toplama, self.gecmis, self.yedek):
            try:
                sayfa.yenile()
            except Exception:
                C.log_yaz(traceback.format_exc(), "HATA")
        self.baslik_guncelle()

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
        """Kapanırken yedek alır ve programı kesin olarak kapatır (pencerenin kapanması Windows'a bırakılmaz)."""
        if getattr(self, "_kapaniyor", False):
            return
        self._kapaniyor = True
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
        wx.MessageBox("Beklenmeyen bir hata oluştu. Ayrıntılar programın klasöründeki Veriler\\log.txt dosyasına yazıldı.\n\n%s" % deger,
                      "Hata", wx.OK | wx.ICON_ERROR)
    except Exception:
        pass


def main():
    sys.excepthook = hata_yakala
    app = wx.App(False)
    tekil = wx.SingleInstanceChecker("OkulFormToplama-%s" % wx.GetUserId())
    if tekil.IsAnotherRunning():
        wx.MessageBox("Program zaten açık.", C.PROGRAM_ADI)
        return
    tasima = ""
    onceki = C.onceki_konum_bilgisi(C.YOLLAR)
    if onceki:
        d = wx.MessageDialog(None, "Program daha önce başka bir klasörde kullanılmış ve bilgileriniz orada duruyor:\n%s\n\n"
                                   "Program şimdi şu klasörde çalışıyor:\n%s\n\nNe yapılsın?" % (onceki, C.YOLLAR.kok),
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
    pencere = AnaPencere()
    app.SetTopWindow(pencere)
    if tasima:
        wx.CallLater(1500, lambda: mesaj(pencere, tasima))
    pencere.Show()
    app.MainLoop()
    del tekil
    sys.exit(0)


if __name__ == "__main__":
    main()
