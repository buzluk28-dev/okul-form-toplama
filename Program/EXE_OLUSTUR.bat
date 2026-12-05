@echo off
chcp 65001 >nul
setlocal
title Okul Form Toplama - EXE olusturucu
rem ============================================================
rem  Okul Form Toplama programini tek bir EXE dosyasina cevirir.
rem  Bu dosya Program klasorunde, okul_form_toplama.py ile birlikte durmalidir.
rem  Olusan OkulFormToplama.exe bir ust klasore (OKUL FORM TOPLAMA) kaydedilir.
rem  Ogretmenlerin bilgisayarinda Python gerekmez; yalnizca EXE dosyasi verilir.
rem  Ayrintili cikti exe_olustur_log.txt dosyasina yazilir.
rem ============================================================
cd /d "%~dp0"
for %%I in ("%~dp0..") do set "ANA=%%~fI\"
set "LOG=%~dp0exe_olustur_log.txt"
echo EXE olusturma basladi: %date% %time% > "%LOG%"

if not exist "okul_form_toplama.py" (
  echo okul_form_toplama.py bulunamadi: %~dp0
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
%PY% -m pip install --upgrade pyinstaller wxPython openpyxl pypdf pdfplumber reportlab pyzipper truststore pyautogui pyperclip pywin32 >> "%LOG%" 2>&1
if errorlevel 1 (
  echo Paketler kurulamadi. Internet baglantisini kontrol edin. Ayrintilar: %LOG%
  pause
  exit /b 1
)
echo       Tamam.
echo.
echo [2/3] EXE olusturuluyor, bu islem birkac dakika surebilir...
echo       Program aciksa once kapatin.
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name OkulFormToplama ^
  --distpath "%ANA%." --workpath "%TEMP%\oft_derleme" --specpath "%TEMP%\oft_derleme" ^
  --hidden-import oft_cekirdek --hidden-import oft_katalog --hidden-import oft_kilavuz --hidden-import oft_riba --hidden-import oft_riba_maddeler --hidden-import oft_guncelle --hidden-import oft_yayimla ^
  --add-data "%~dp0Ornekler;Ornekler" ^
  --hidden-import win32gui --hidden-import win32con --hidden-import win32process --hidden-import pywintypes --hidden-import win32com.client --hidden-import pythoncom ^
  --hidden-import pyzipper --hidden-import truststore --hidden-import pdfplumber --collect-submodules reportlab --collect-data pdfminer ^
  --exclude-module matplotlib --exclude-module PyQt6 --exclude-module PyQt5 --exclude-module scipy ^
  --exclude-module pandas --exclude-module tkinter --exclude-module IPython ^
  okul_form_toplama.py >> "%LOG%" 2>&1
if errorlevel 1 (
  echo EXE olusturulamadi. Program aciksa kapatip tekrar deneyin. Ayrintilar: %LOG%
  pause
  exit /b 1
)
echo       Tamam.
echo.
echo [3/3] Gecici dosyalar siliniyor...
rmdir /s /q "%TEMP%\oft_derleme" >nul 2>nul
echo TAMAMLANDI >> "%LOG%"
echo.
echo ============================================================
echo  TAMAMLANDI
echo  Olusturulan dosya: %ANA%OkulFormToplama.exe
echo.
echo  Ogretmenlere yalnizca OkulFormToplama.exe dosyasini verin.
echo  Python kurmalari gerekmez; exe dosyasina cift tiklamalari yeterlidir.
echo ============================================================
pause
exit /b 0
