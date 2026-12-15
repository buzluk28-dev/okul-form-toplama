; Rehberlik İş Takip kurulum betiği (Inno Setup 6)
; GitHub Actions derlemesinde şöyle çağrılır:  ISCC /DSurum=1.8.0 araclar\kurulum.iss
; Kaynak: PyInstaller'ın klasörlü (onedir) çıktısı  Program\dist\RehberlikIsTakip\
; Program yönetici izni istemeden kullanıcının kendi klasörüne kurulur (%LOCALAPPDATA%\Programs).
; Bilgiler Belgeler\Rehberlik İş Takip klasöründe tutulur; kaldırma işlemi bu klasöre dokunmaz.

#ifndef Surum
  #define Surum "0.0.0"
#endif

[Setup]
AppId={{6F0B7C2E-3A4D-4F7B-9C1E-52A8D3B4E7F1}
AppName=Rehberlik İş Takip
AppVersion={#Surum}
AppVerName=Rehberlik İş Takip {#Surum}
AppPublisher=Mustafa Buzluk
AppPublisherURL=https://github.com/buzluk28-dev/okul-form-toplama
AppSupportURL=https://github.com/buzluk28-dev/okul-form-toplama
AppUpdatesURL=https://github.com/buzluk28-dev/okul-form-toplama/releases
AppComments=Okul rehber öğretmenleri için iş takip programı
DefaultDirName={autopf}\Rehberlik İş Takip
DefaultGroupName=Rehberlik İş Takip
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\Program\dist
OutputBaseFilename=RehberlikIsTakip_Kurulum
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no
UninstallDisplayName=Rehberlik İş Takip
UninstallDisplayIcon={app}\RehberlikIsTakip.exe
VersionInfoVersion={#Surum}
VersionInfoCompany=Mustafa Buzluk
VersionInfoDescription=Rehberlik İş Takip kurulumu
VersionInfoProductName=Rehberlik İş Takip
VersionInfoProductVersion={#Surum}
VersionInfoCopyright=© Mustafa Buzluk

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne kısayol koy"; GroupDescription: "Kısayollar:"

[Files]
Source: "..\Program\dist\RehberlikIsTakip\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[INI]
; Programın kurulu olduğunu bu dosyadan anlar ve bilgileri Belgeler\Rehberlik İş Takip klasöründe tutar
Filename: "{app}\kurulum.ini"; Section: "Kurulum"; Key: "Surum"; String: "{#Surum}"

[InstallDelete]
; Eski sürümden kalan program dosyaları (bilgiler başka klasörde olduğu için silinebilir)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Rehberlik İş Takip"; Filename: "{app}\RehberlikIsTakip.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Rehberlik İş Takip"; Filename: "{app}\RehberlikIsTakip.exe"; WorkingDir: "{app}"; Tasks: masaustu

[Registry]
; Programın kendi yazdığı kayıtlar kaldırma sırasında silinir (Windows açılışında başlatma, bildirim kimliği)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "RehberlikIsTakip"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\rehberlikistakip"; ValueType: none; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\CubukRAM.RehberlikIsTakip"; ValueType: none; Flags: uninsdeletekey

[Run]
Filename: "{app}\RehberlikIsTakip.exe"; Description: "Rehberlik İş Takip'i şimdi aç"; Flags: nowait postinstall skipifsilent
; Program içinden yapılan güncellemede (sessiz kurulum, /GUNCELLEME) program kurulum bitince yeniden açılır
Filename: "{app}\RehberlikIsTakip.exe"; Flags: nowait runasoriginaluser; Check: GuncellemeMi

[UninstallRun]
Filename: "{cmd}"; Parameters: "/c taskkill /f /im RehberlikIsTakip.exe"; Flags: runhidden; RunOnceId: "ProgramiKapat"

[Code]
// Program Windows 10 ya da 11 ister (Python 3.12 ve WhatsApp masaüstü uygulaması Windows 7/8'de çalışmaz).
// Eski Windows'ta kurulum hiç başlamadan açıklama gösterilir ve kurulum durur.
function GuncellemeMi(): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/GUNCELLEME') = 0 then
      Result := True;
end;

function InitializeSetup(): Boolean;
var
  V: TWindowsVersion;
begin
  // Güncellemede program kendini kapatırken kısa bir süre (yedek alma) beklenir
  if GuncellemeMi() then
    Sleep(4000);
  GetWindowsVersionEx(V);
  if V.Major < 10 then
  begin
    SuppressibleMsgBox(
      'Rehberlik İş Takip bu bilgisayara kurulamaz.' + #13#10 + #13#10 +
      'Bu bilgisayarda Windows ' + IntToStr(V.Major) + '.' + IntToStr(V.Minor) + ' (Windows 7 ya da 8) kurulu. ' +
      'Program Windows 10 ya da Windows 11 gerektirir; eski Windows sürümlerinde açılamaz. ' +
      'WhatsApp''ın bilgisayar uygulaması da eski Windows sürümlerinde çalışmaz.' + #13#10 + #13#10 +
      'Ne yapabilirsiniz?' + #13#10 +
      '- Bilgisayarı Windows 10 ya da 11''e yükseltmek için okulun bilişim sorumlusundan destek isteyin.' + #13#10 +
      '- Programı Windows 10 ya da 11 kurulu başka bir bilgisayarda kullanın.' + #13#10 + #13#10 +
      'Kurulum yapılmadan kapatılacak.',
      mbCriticalError, MB_OK, IDOK);
    Result := False;
  end
  else
    Result := True;
end;
