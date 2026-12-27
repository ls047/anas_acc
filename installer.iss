#define AppExe "AnasAccounts.exe"
#define SourceDir "c:/Users/aliki/OneDrive/Desktop/anas_acc"

[Setup]
AppId={{7E4C1A90-2B58-4F13-9A6D-5C8E0B71D4A2}
AppName=حسابات أنس
AppVersion=1.0
AppPublisher=حسابات أنس
DefaultDirName={localappdata}\AnasAccounts\App
DefaultGroupName=حسابات أنس
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#SourceDir}
OutputBaseFilename=AnasAccounts-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[Messages]
arabic.WelcomeLabel2=يثبّت هذا المعالج حسابات أنس على جهازك%n%nلا تحتاج إلى تثبيت بايثون. الدفاتر تُحفظ على هذا الجهاز، وتظهر بيانات متجر تجريبية عند أول تشغيل حتى تبدأ بإدخال قيودك.

[Tasks]
Name: "desktopicon"; Description: "إنشاء اختصار على سطح المكتب"; GroupDescription: "اختصارات:"

[Files]
Source: "{#SourceDir}\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\حسابات أنس"; Filename: "{app}\{#AppExe}"
Name: "{userdesktop}\حسابات أنس"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "تشغيل حسابات أنس"; Flags: nowait postinstall skipifsilent
