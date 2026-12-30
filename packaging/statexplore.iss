; Inno Setup script: compile after packaging\build.py has produced dist\StatExplore
; build.py passes /DDistDir=<build dir>\dist (STATEXPLORE_BUILD_DIR); default: the repo's dist folder
#ifndef DistDir
  #define DistDir "..\dist"
#endif
; IsolatedTest (tools/platform180/installer_trial.py only, never for a release): no entry in the list of installed programs, no
; shortcuts, no compression. Such a Setup can be tried in a temporary folder without touching the user's installation.
[Setup]
LicenseFile=..\LICENSE
AppName=StatExplore
AppVersion=1.8.1
AppPublisher=Stephen
AppPublisherURL=https://github.com/rursteve2/statexplore
OutputBaseFilename=StatExplore-1.8.1-Setup
DefaultDirName={autopf}\StatExplore
DefaultGroupName=StatExplore
OutputDir=..\dist\installer
#ifdef IsolatedTest
Compression=none
#else
Compression=lzma2
SolidCompression=yes
#endif
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
#ifdef IsolatedTest
CreateUninstallRegKey=no
CloseApplications=no
#endif

[InstallDelete]
; an upgrade replaces the bundled program, Python runtime, R and R library completely (no stale files from
; an earlier version; the candidate runtime inventory must match exactly). User projects, settings and recovery
; copies are never under {app}.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\R"
Type: filesandordirs; Name: "{app}\rlib"

[Files]
Source: "{#DistDir}\StatExplore\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

#ifndef IsolatedTest
[Icons]
Name: "{group}\StatExplore"; Filename: "{app}\StatExplore.exe"
Name: "{autodesktop}\StatExplore"; Filename: "{app}\StatExplore.exe"; Tasks: desktopicon
#endif

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\StatExplore.exe"; Description: "Launch StatExplore"; Flags: nowait postinstall skipifsilent

[Code]
// MA-041 row 5, MA-042 row 6: while StatExplore or its R runs, nothing is replaced or removed. Windows does not let a running
// program file be opened for writing; this is asked before the first change.
function InUse(FileName: String): Boolean;
var
  S: TFileStream;
begin
  Result := False;
  if FileExists(FileName) then
    try
      S := TFileStream.Create(FileName, fmOpenReadWrite or fmShareExclusive);
      S.Free;
    except
      Result := True;
    end;
end;

function ProgramRuns(Dir: String): Boolean;
begin
  Result := InUse(Dir + '\StatExplore.exe') or InUse(Dir + '\R\bin\x64\Rscript.exe') or InUse(Dir + '\R\bin\x64\Rterm.exe');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  if ProgramRuns(ExpandConstant('{app}')) then
    Result := 'StatExplore is running. Save your work, close StatExplore and start this installation again. Nothing was changed.';
end;

function InitializeUninstall(): Boolean;
begin
  Result := not ProgramRuns(ExpandConstant('{app}'));
  if not Result then
    SuppressibleMsgBox('StatExplore is running. Save your work, close StatExplore and start the removal again. Nothing was removed.',
      mbError, MB_OK, IDOK);
end;
