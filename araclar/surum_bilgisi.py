"""PyInstaller için Windows sürüm bilgisi dosyası üretir.

Exe'nin Özellikler > Ayrıntılar bölümünde ürün adı, sürüm, açıklama ve
geliştirici görünür. Sürüm bilgisi olmayan imzasız exe'ler virüs
programlarınca daha sık şüpheli sayılır.

Kullanım: python araclar/surum_bilgisi.py Program/oft_cekirdek.py surum_bilgisi.txt
"""
import re
import sys

kaynak, hedef = sys.argv[1], sys.argv[2]
surum = re.search(r'^SURUM = "(.+)"', open(kaynak, encoding="utf-8").read(), re.M).group(1)
parca = [int(x) for x in re.findall(r"\d+", surum)][:4]
parca += [0] * (4 - len(parca))
dortlu = tuple(parca)

metin = f'''# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(filevers={dortlu}, prodvers={dortlu}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041F04B0', [
      StringStruct('CompanyName', 'Mustafa Buzluk'),
      StringStruct('FileDescription', 'Rehberlik İş Takip - okul rehber öğretmenleri için iş takip programı'),
      StringStruct('FileVersion', '{surum}'),
      StringStruct('InternalName', 'RehberlikIsTakip'),
      StringStruct('LegalCopyright', '© Mustafa Buzluk'),
      StringStruct('OriginalFilename', 'RehberlikIsTakip.exe'),
      StringStruct('ProductName', 'Rehberlik İş Takip'),
      StringStruct('ProductVersion', '{surum}'),
      StringStruct('Comments', 'https://github.com/buzluk28-dev/okul-form-toplama')])]),
    VarFileInfo([VarStruct('Translation', [0x041F, 1200])])
  ]
)
'''
open(hedef, "w", encoding="utf-8").write(metin)
print(f"Sürüm bilgisi yazıldı: {surum} -> {hedef}")
