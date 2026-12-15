# -*- coding: utf-8 -*-
"""GitHub sürüm açıklamasını programdaki sürüm notlarından (oft_kilavuz.YENILIKLER) üretir."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Program"))
from oft_kilavuz import YENILIKLER  # noqa: E402

surum = sys.argv[1].lstrip("vV")
for s, tarih, maddeler in YENILIKLER:
    if s == surum:
        metin = "\n".join("- " + m for m in maddeler)
        break
else:
    metin = "- Sürüm %s" % surum
indirme = (
    "\n\n**Hangi dosyayı indirmeliyim?**\n"
    "- **RehberlikIsTakip_Kurulum.exe** (önerilen): Programı bilgisayara kurar; masaüstüne ve Başlat menüsüne "
    "kısayol koyar. Yönetici izni gerekmez. Bilgiler Belgeler\\Rehberlik İş Takip klasöründe tutulur.\n"
    "- **RehberlikIsTakip.exe**: Kurulum gerektirmeyen tek dosyalık sürüm. Bilgiler exe'nin bulunduğu klasörde tutulur.\n"
    "\n**Gereken Windows sürümü:** Windows 10 ya da Windows 11. Program Windows 7 ve 8'de çalışmaz.\n"
    "\nProgramı zaten kullanıyorsanız yeni sürümü program içinden (Yardım > Güncellemeleri denetle) alabilirsiniz.")
with open(sys.argv[2], "w", encoding="utf-8") as f:
    f.write(metin + indirme + "\n")

