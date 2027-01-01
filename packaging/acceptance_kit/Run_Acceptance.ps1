# StatExplore consolidated acceptance launcher (v1.9.0, contract SX-ACC-1.9.0-1 = SX-ACC-1.8.1-1 + X190; v1.8.1, contract SX-ACC-1.8.1-1 = SX-ACC-1.8.0-1 + X181; v1.8.0, contract SX-ACC-1.8.0-1 = SX-ACC-1.7.1-1 + X180 + P180; v1.7.1, contract SX-ACC-1.7.1-1 = SX-ACC-1.7.0-1 + X171; v1.7.0, contract SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 + S170; v1.6.3, contract SX-ACC-1.6.3-1 = SX-ACC-1.6.2-1 + X163; v1.6.2, contract SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 + X162; v1.6.1, contract SX-ACC-1.6.1-1 = SX-ACC-1.6.0-1 + X161; v1.6.0, contract SX-ACC-1.6.0-1 = SX-ACC-1.5.1-1 + V16, fixtures 50S / 52S; v1.5.1 contract SX-ACC-1.5.1-1 = SX-ACC-1.5.0-1 + X151; v1.5.0 contract SX-ACC-1.5.0-1 = SX-ACC-1.4.0-1 (the beta.3 contract + case F1) + C15, P15, R15, T15, M15, N1; AUD136-03).
# - Runs EXACTLY the executable given (or picked in the dialog): an invalid path is an error, never a fallback to an
#   installed or other copy.
# - Refuses an executable whose SHA-256 is not the one this kit was built for (expected_build.json), so a result
#   always belongs to the build named in it; the runner checks the build id, the SHA-256 and the bundled R again.
# - Works with paths that contain spaces or non-ASCII letters (PowerShell literal paths).
# - v1.5 (A10, F140-QUAL-04): -RealDisplay runs the cases on the real Windows display (native file dialogs, operated
#   from a separate UI Automation process); -NativeDialogs runs the native file-dialog checks (N1, real display only).
param([string]$Exe = "", [switch]$Quick, [string]$Only = "", [switch]$RealDisplay, [switch]$NativeDialogs)
$ErrorActionPreference = "Stop"
$kit = Split-Path -Parent $MyInvocation.MyCommand.Path
$expect = Get-Content -LiteralPath (Join-Path $kit "expected_build.json") -Raw -Encoding UTF8 | ConvertFrom-Json
Write-Host "StatExplore acceptance kit for $($expect.version) (build $($expect.build))"
if ($Exe -eq "") {
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Title = "Select StatExplore.exe inside the extracted portable folder"
    $dlg.Filter = "StatExplore.exe|StatExplore.exe"
    if ($dlg.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { Write-Host "No executable selected."; exit 2 }
    $Exe = $dlg.FileName
}
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) {
    Write-Host "ERROR: '$Exe' is not a file. Give the exact path of StatExplore.exe (no other copy is searched)."
    exit 2
}
$Exe = (Resolve-Path -LiteralPath $Exe).ProviderPath
if ((Split-Path -Leaf $Exe) -ne "StatExplore.exe") { Write-Host "ERROR: '$Exe' is not StatExplore.exe."; exit 2 }
$sha = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLower()
Write-Host "Executable: $Exe"
Write-Host "SHA-256:    $sha"
if ($sha -ne $expect.exe_sha256.ToLower()) {
    Write-Host "ERROR: this is not the executable of build $($expect.build) (expected SHA-256 $($expect.exe_sha256))."
    Write-Host "Use the StatExplore.exe from StatExplore-$($expect.version)-portable.zip."
    exit 3
}
$home_ = Split-Path -Parent $Exe
$rs = Join-Path $home_ "R\bin\x64\Rscript.exe"
if (-not (Test-Path -LiteralPath $rs -PathType Leaf)) { Write-Host "ERROR: the bundled R is missing ($rs)."; exit 4 }
$out = Join-Path $kit "results"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$fx = Join-Path $kit "fixtures"
$args_ = @("--acceptance", "--fixtures", "`"$fx`"", "--out", "`"$out`"", "--expect-build", $expect.build,
           "--expect-sha256", $expect.exe_sha256)
if ($Quick) { $args_ += "--quick" }
if ($NativeDialogs) { $args_ = @("--acceptance", "--native-dialogs", "--out", "`"$out`""); $RealDisplay = $true }
if ($RealDisplay) { $env:QT_QPA_PLATFORM = "windows"; Write-Host "Real Windows display: file dialogs are the native dialogs." }
if ($Only -ne "") { $args_ += @("--only", $Only) }
Write-Host "Fixtures:   $fx"
Write-Host "Results:    $out"
Write-Host ""
Write-Host "Running about 15 minutes (quick: about 8). Progress: results\acceptance_live_*.log (Notepad, F5 to refresh)."
Write-Host "Do not close this window."
$p = Start-Process -FilePath $Exe -ArgumentList $args_ -Wait -PassThru
$rc = $p.ExitCode
Write-Host ""
Write-Host "Finished with exit code $rc (0 = the complete contract passed; 1 = not passed: see the summary)."
$last = Get-ChildItem -LiteralPath $out -Filter "Acceptance_Summary_*.md" | Sort-Object LastWriteTime | Select-Object -Last 1
if ($last) { Get-Content -LiteralPath $last.FullName -Encoding UTF8 | Select-Object -First 40 | Write-Host }
Write-Host ""
Write-Host "Upload the newest StatExplore_v$($expect.version)_Acceptance_Results_*.zip from $out"
exit $rc
