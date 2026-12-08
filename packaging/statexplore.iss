; Inno Setup script: compile after packaging\build.py has produced dist\StatExplore
; build.py passes /DDistDir=<build dir>\dist (STATEXPLORE_BUILD_DIR); default: the repo's dist folder
#ifndef DistDir
  #define DistDir "..\dist"
#endif
[Setup]
LicenseFile=..\LICENSE
AppName=StatExplore
AppVersion=1.4.0-alpha.7
AppPublisher=Stephen
AppPublisherURL=https://github.com/rursteve2/statexplore
OutputBaseFilename=StatExplore-1.4.0-alpha.7-Setup
DefaultDirName={autopf}\StatExplore
DefaultGroupName=StatExplore
OutputDir=..\dist\installer
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog

[InstallDelete]
; an upgrade replaces the bundled program, Python runtime, R and R library completely (no stale files from
; an earlier version; the candidate runtime inventory must match exactly). User projects, settings and recovery
; copies are never under {app}.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\R"
Type: filesandordirs; Name: "{app}\rlib"

[Files]
Source: "{#DistDir}\StatExplore\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{group}\StatExplore"; Filename: "{app}\StatExplore.exe"
Name: "{autodesktop}\StatExplore"; Filename: "{app}\StatExplore.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\StatExplore.exe"; Description: "Launch StatExplore"; Flags: nowait postinstall skipifsilent
