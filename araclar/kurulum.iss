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

[UninstallRun]
Filename: "{cmd}"; Parameters: "/c taskkill /f /im RehberlikIsTakip.exe"; Flags: runhidden; RunOnceId: "ProgramiKapat"
