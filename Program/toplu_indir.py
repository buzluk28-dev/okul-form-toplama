# -*- coding: utf-8 -*-
"""Form haritasındaki okulları ilgilendiren bütün formları (kodu a veya c ile bitenler)
ÖRGM sitesinden indirip Form Kütüphanesi'ne ekler. Programın kendi indirme kodunu kullanır.
Kütüphanede zaten aynı sürümü olan formlar atlanır."""
import os
import sys
import time

PROGRAM = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROGRAM)
import oft_cekirdek as C  # noqa: E402


def calistir():
    kok = os.path.dirname(PROGRAM) if os.path.basename(PROGRAM).lower() == "program" else PROGRAM
    yollar = C.Yollar(kok)
    yollar.hazirla()
    veri = C.Veri(yollar)
    katalog = C.okul_katalogu(C.gomulu_katalog())
    farklar = C.katalog_farklari(katalog, veri.formlar() + veri.formlar(silinmis=True))
    yapilacak = [k for k in farklar if k["durum"] != "ayni"]
    print("Form haritasında okulları ilgilendiren %d form var; %d tanesi indirilecek." % (len(farklar), len(yapilacak)))
    basarili, hatali = [], []
    for i, k in enumerate(yapilacak, 1):
        etiket = ("%s %s" % (k["kod"], k["ad"])).strip()
        print("[%d/%d] %s ... " % (i, len(yapilacak), etiket), end="", flush=True)
        for deneme in range(2):
            try:
                C.katalogdan_indir(veri, k)
                basarili.append(etiket)
                print("tamam")
                break
            except Exception as e:  # noqa: BLE001
                if deneme == 1:
                    hatali.append("%s: %s" % (etiket, C.indirme_hatasi_aciklamasi(e)))
                    print("HATA: %s" % C.indirme_hatasi_aciklamasi(e))
                else:
                    time.sleep(2)
    rapor = os.path.join(yollar.veri, "Toplu indirme sonucu.txt")
    with open(rapor, "w", encoding="utf-8") as f:
        f.write("Toplu form indirme - %s\n\n" % time.strftime("%d.%m.%Y %H:%M"))
        f.write("Katalogdaki okul formu: %d\nİndirilen/güncellenen: %d\nZaten güncel olan: %d\nHata: %d\n\n" % (
            len(farklar), len(basarili), len(farklar) - len(yapilacak), len(hatali)))
        if hatali:
            f.write("İNDİRİLEMEYENLER:\n" + "\n".join(hatali) + "\n\n")
        f.write("İNDİRİLENLER:\n" + "\n".join(basarili) + "\n")
    print("\nBitti. %d form indirildi, %d hata. Ayrıntı: %s" % (len(basarili), len(hatali), rapor))
    return len(basarili), hatali


if __name__ == "__main__":
    calistir()
