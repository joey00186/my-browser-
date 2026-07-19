; My Browser - Windows installer
#define MyAppName "My Browser"
#define MyAppVersion "1.2.0"
#define MyAppPublisher "My Browser"
#define MyAppURL "https://cash.app/$joey6286"
#define MyAppExeName "MyBrowser.exe"
#define MyAppId "{{A7B3C9E1-4D2F-4A8B-9C1E-8F6D5A2B0E33}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName={autopf}\MyBrowser
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist_installer
OutputBaseFilename=MyBrowserSetup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
VersionInfoVersion=1.2.0.0
VersionInfoProductName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
Source: "..\dist\MyBrowser\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist_defaults\monetization.json"; DestDir: "{userdocs}\MyBrowser"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\dist_defaults\analytics_settings.json"; DestDir: "{userdocs}\MyBrowser"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\dist_defaults\CASHAPP_SETUP.md"; DestDir: "{userdocs}\MyBrowser"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\dist_defaults\README.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"