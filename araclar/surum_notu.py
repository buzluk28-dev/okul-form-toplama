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
with open(sys.argv[2], "w", encoding="utf-8") as f:
    f.write(metin + "\n")

