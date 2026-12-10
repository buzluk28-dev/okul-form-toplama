@echo off
chcp 65001 >nul
setlocal
title Rehberlik Is Takip - EXE olusturucu
rem ============================================================
rem  Rehberlik Is Takip programini tek bir EXE dosyasina cevirir.
rem  Bu dosya Program klasorunde, rehberlik_is_takip.py ile birlikte durmalidir.
rem  Olusan RehberlikIsTakip.exe bir ust klasore (programin klasoru) kaydedilir.
rem  Ogretmenlerin bilgisayarinda Python gerekmez; yalnizca EXE dosyasi verilir.
rem  Ayrintili cikti exe_olustur_log.txt dosyasina yazilir.
rem ============================================================
cd /d "%~dp0"
for %%I in ("%~dp0..") do set "ANA=%%~fI\"
set "LOG=%~dp0exe_olustur_log.txt"
echo EXE olusturma basladi: %date% %time% > "%LOG%"

if not exist "rehberlik_is_takip.py" (
  echo rehberlik_is_takip.py bulunamadi: %~dp0
  pause
  exit /b 1
)
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python bulunamadi. Lutfen python.org adresinden Python kurun.
  echo Kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause
  exit /b 1
)
echo [1/3] Gerekli paketler kuruluyor, internet baglantisi gerekir...
%PY% -m pip install --upgrade pyinstaller wxPython openpyxl pypdf pdfplumber reportlab pyzipper truststore pyautogui pyperclip pywin32 xlrd >> "%LOG%" 2>&1
if errorlevel 1 (
  echo Paketler kurulamadi. Internet baglantisini kontrol edin. Ayrintilar: %LOG%
  pause
  exit /b 1
)
echo       Tamam.
echo.
set EKVERI=
if exist "%~dp0yonetici.json" set EKVERI=--add-data "%~dp0yonetici.json;."
echo [2/3] EXE olusturuluyor, bu islem birkac dakika surebilir...
echo       Program aciksa once kapatin.
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name RehberlikIsTakip ^
  --distpath "%ANA%." --workpath "%TEMP%\rit_derleme" --specpath "%TEMP%\rit_derleme" ^
  --hidden-import oft_cekirdek --hidden-import oft_katalog --hidden-import oft_kilavuz --hidden-import oft_riba --hidden-import oft_riba_maddeler --hidden-import oft_guncelle --hidden-import oft_yayimla --hidden-import oft_plan --hidden-import oft_hatirlatma --hidden-import oft_ozel --hidden-import oft_toplanti --hidden-import oft_plan_denetim --hidden-import oft_randevu --hidden-import oft_ziyaret --hidden-import xlrd ^
  --add-data "%~dp0Ornekler;Ornekler" %EKVERI% ^
  --hidden-import win32gui --hidden-import win32con --hidden-import win32process --hidden-import pywintypes --hidden-import win32com.client --hidden-import pythoncom ^
  --hidden-import pyzipper --hidden-import truststore --hidden-import pdfplumber --collect-submodules reportlab --collect-data pdfminer ^
  --exclude-module matplotlib --exclude-module PyQt6 --exclude-module PyQt5 --exclude-module scipy ^
  --exclude-module pandas --exclude-module tkinter --exclude-module IPython ^
  rehberlik_is_takip.py >> "%LOG%" 2>&1
if errorlevel 1 (
  echo EXE olusturulamadi. Program aciksa kapatip tekrar deneyin. Ayrintilar: %LOG%
  pause
  exit /b 1
)
echo       Tamam.
echo.
echo [3/3] Gecici dosyalar siliniyor...
rmdir /s /q "%TEMP%\rit_derleme" >nul 2>nul
echo TAMAMLANDI >> "%LOG%"
echo.
echo ============================================================
echo  TAMAMLANDI
echo  Olusturulan dosya: %ANA%RehberlikIsTakip.exe
echo.
echo  Ogretmenlere yalnizca RehberlikIsTakip.exe dosyasini verin.
echo  Python kurmalari gerekmez; exe dosyasina cift tiklamalari yeterlidir.
echo ============================================================
pause
exit /b 0
