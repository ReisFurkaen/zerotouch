#define ProjectRoot ExtractFilePath(__PATHFILENAME__)
#define AppVersion "1.3.0"
#ifndef DistDir
#define DistDir ProjectRoot + "build\pyinstaller\dist\ZeroTouch"
#endif
[Setup]


AppId={{37BA9D65-1A3E-4C38-9A1B-1D4F2C4D6158}
AppName=ZeroTouch
AppVersion={#AppVersion}
AppPublisher=ZeroTouch
AppPublisherURL=https://getzerotouch.com
DefaultDirName={autopf}\ZeroTouch
DefaultGroupName=ZeroTouch
UninstallDisplayIcon={app}\ZeroTouch.exe
SetupIconFile=zerotouch.ico
OutputDir=release
OutputBaseFilename=ZeroTouch_Setup
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#AppVersion}.0
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "C:\Windows\System32\msvcp140.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Windows\System32\concrt140.dll"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\ZeroTouch"; Filename: "{app}\ZeroTouch.exe"; WorkingDir: "{app}"; IconFilename: "{app}\zerotouch.ico"
Name: "{autodesktop}\ZeroTouch"; Filename: "{app}\ZeroTouch.exe"; Tasks: desktopicon; IconFilename: "{app}\zerotouch.ico"
[Run]
Filename: "{app}\ZeroTouch.exe"; Description: "{cm:LaunchProgram,ZeroTouch}"; Flags: nowait postinstall skipifsilent
; User data is intentionally retained on uninstall. No AppData deletion rules.
