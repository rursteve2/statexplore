# StatExplore ATA v0.13.1 (v1.8.1 kit, ATA-CONTRACT-1.11.0 unchanged = 1.10.0 + ATA-228 ... ATA-233 CFA / SEM; the QA program is the candidate portable 1.8.1; candidate runtime inventory 1.8.0 (+ metafor, metadat, mathjaxr, pbapply, digest), unchanged) - frozen QA pilot launcher. Runs the self-contained controller (its own Python runtime)
# against the separately labelled QA StatExplore.exe, then the independent review of the returned evidence ZIP.
# Nothing is installed or downloaded. Exit code 2 = run completed (never an acceptance verdict); 1 = blocked;
# 3 = review found a summary that differs from the recomputed result. The review's last line (REVIEW: ...) states
# whether every case passed; exit 2 alone is not a pass.
# Written for Windows PowerShell 5.1 (the .cmd starts powershell.exe). Under PowerShell 7 a native exit code 2 must
# not be turned into an error:
$PSNativeCommandUseErrorActionPreference = $false
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'                       # frozen controller prints UTF-8 (paths with any characters)
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$kit = $PSScriptRoot
$ctl = Join-Path $kit 'controller\ATA_Controller\ATA_Controller.exe'
$results = Join-Path $kit 'results'
$DotSourced = $MyInvocation.InvocationName -eq '.'
if (-not $DotSourced) {
New-Item -ItemType Directory -Force -Path $results | Out-Null
$log = Join-Path $results ('launcher_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.log')
$transcript = $false
try { Start-Transcript -LiteralPath $log | Out-Null; $transcript = $true } catch { Write-Host "Note: no transcript ($_)" }
}
function Stop-Log { if ($script:transcript) { Stop-Transcript | Out-Null; $script:transcript = $false } }
function Blocked($msg) { Write-Host "BLOCKED: $msg" -ForegroundColor Red; Stop-Log; if ($script:DotSourced) { throw "BLOCKED: $msg" }; exit 1 }
function Pick($title, $filter) {
  Add-Type -AssemblyName System.Windows.Forms
  $d = New-Object System.Windows.Forms.OpenFileDialog
  $d.Title = $title; $d.Filter = $filter; $d.CheckFileExists = $true
  if ($d.ShowDialog() -ne 'OK') { return $null }
  $d.FileName
}
# Ask for a pinned archive until the selection matches its pin (checked by the controller: SHA-256, never by name).
# A wrong file is explained (what it is, which file is expected) and the dialog opens again; Cancel stops the run
# before anything is executed. $picker is the dialog; tests pass a scripted one.
$MaxPicks = 5
function Select-Archive([string]$role, [string]$label, [scriptblock]$picker) {
  for ($i = 1; $i -le $script:MaxPicks; $i++) {
    $f = & $picker ("Select the $label") 'ZIP archives|*.zip'
    if (-not $f) { Blocked "cancelled while selecting the $label; no test executed." }
    $r = Invoke-Controller @('check', $role, $f)
    $j = $null; try { $j = ($r.lines | Select-Object -Last 1) | ConvertFrom-Json } catch {}
    if ($r.rc -eq 0 -and $j -and $j.ok) { return $f }
    if (-not $j) { Blocked "archive check failed (controller exit $($r.rc))" }
    Write-Host ("Not accepted: {0}`n  {1}`n  Expected: {2}`n  SHA-256:  {3}" -f $f, $j.message, $j.expected_name, $j.expected_sha256) -ForegroundColor Yellow
    if ($i -lt $script:MaxPicks) { Write-Host "Please select the $label again (attempt $($i + 1) of $($script:MaxPicks))." }
  }
  Blocked "no matching $label selected after $($script:MaxPicks) attempts; no test executed."
}
# Run the controller and echo every line (stdout and stderr) so it is in the console AND the transcript.
function Invoke-Controller([string[]]$argv) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  $lines = New-Object System.Collections.Generic.List[string]
  & $ctl @argv 2>&1 | ForEach-Object { $s = "$_"; $lines.Add($s); Write-Host $s }
  $rc = $LASTEXITCODE
  $ErrorActionPreference = $old
  return @{ rc = $rc; lines = $lines }
}
if ($DotSourced) { return }
try {
  if (-not (Test-Path -LiteralPath $ctl)) { Blocked "controller not found: $ctl" }
  $qaSha = ((Get-Content -LiteralPath (Join-Path $kit 'QA_EXE_SHA256.txt') | Select-Object -First 1) -split '\s+')[0].ToLower()
  $tree = Join-Path $kit 'QA_BUILD_SHA256SUMS.txt'
  $treeSha = (Get-FileHash -Algorithm SHA256 -LiteralPath $tree).Hash.ToLower()
  Write-Host "QA StatExplore.exe SHA-256 expected by this kit: $qaSha"
  Write-Host "QA build manifest SHA-256 in this kit:          $treeSha"
  Write-Host "(Both must equal the release notes. They only prove something if you checked the kit ZIP's SHA-256"
  Write-Host " against the release notes before extracting it - see README.txt step 0.)"
  # 1. Pinned archives: looked up by size + SHA-256 in this folder, its parents and Downloads; otherwise you are asked.
  $found = @{}
  $dirs = @($kit, (Split-Path $kit -Parent), (Split-Path (Split-Path $kit -Parent) -Parent), (Join-Path $env:USERPROFILE 'Downloads')) |
    Where-Object { $_ -and (Test-Path -LiteralPath $_) } | ForEach-Object { (Resolve-Path -LiteralPath $_).ProviderPath } | Select-Object -Unique
  foreach ($dir in $dirs) {
    $r = Invoke-Controller @('find', $dir)
    if ($r.rc -ne 0) { Blocked "archive search failed in $dir" }
    $j = ($r.lines | Select-Object -Last 1) | ConvertFrom-Json
    foreach ($p in $j.found.PSObject.Properties) { if (-not $found.ContainsKey($p.Name)) { $found[$p.Name] = $p.Value } }
    foreach ($sk in $j.skipped) { Write-Host "Note: could not read $($sk.path) ($($sk.error)); skipped" }
  }
  $labels = @{ source = 'accepted statexplore-1.4.0-alpha.2-source.zip'; portable = 'accepted StatExplore-1.4.0-alpha.2-portable.zip'; fixtures = 'StatExplore_Permanent_Fixtures_v0.16.0.zip' }
  foreach ($role in 'source', 'portable', 'fixtures') {
    if (-not $found.ContainsKey($role)) { $found[$role] = Select-Archive $role $labels[$role] ${function:Pick} }
    Write-Host ("{0,-9} {1}" -f $role, $found[$role])
  }
  # 2. QA executable: the extracted QA portable next to this kit (also when Explorer's "Extract All" added one more
  #    folder level), otherwise you are asked.
  # Alpha.6 (as Alpha.3): the candidate portable ZIP holds the folder StatExplore\ ("Extract All" adds one more level named after the ZIP).
  # Only a file whose SHA-256 equals QA_EXE_SHA256.txt is used; any other StatExplore.exe found here is skipped.
  $qaZip = 'StatExplore-1.8.1-portable'
  $exe = $null
  foreach ($base in @((Split-Path $kit -Parent), (Split-Path (Split-Path $kit -Parent) -Parent))) {
    foreach ($cand in @((Join-Path $base 'StatExplore\StatExplore.exe'), (Join-Path $base "$qaZip\StatExplore\StatExplore.exe"))) {
      if (-not $exe -and (Test-Path -LiteralPath $cand) -and ((Get-FileHash -Algorithm SHA256 -LiteralPath $cand).Hash.ToLower() -eq $qaSha)) { $exe = $cand }
    }
  }
  if (-not $exe) { $exe = Pick 'Select StatExplore.exe in the extracted StatExplore 1.8.1 (candidate) portable folder' 'StatExplore.exe|StatExplore.exe' }
  if (-not $exe) { Blocked 'cancelled; no test executed.' }
  $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $exe).Hash.ToLower()
  if ($actual -ne $qaSha) { Blocked "QA executable hash $actual does not match $qaSha" }
  $base = Split-Path $exe -Parent
  Write-Host "QA exe    $exe"
  # Preflight: the QA exe must start and answer an argument error (exit 2) within 60 s; a missing runtime would
  # otherwise show a dialog and stall every case until the time limit.
  $pp = Start-Process -FilePath $exe -ArgumentList '--ata-pilot' -PassThru -WindowStyle Hidden
  if (-not $pp.WaitForExit(60000)) { try { $pp.Kill() } catch {}; Blocked 'QA executable did not respond within 60 s (missing runtime?)' }
  if ($pp.ExitCode -ne 2) { Blocked "QA executable preflight returned $($pp.ExitCode), expected 2" }
  # 3. Fresh pilot (the controller verifies every archive pin, every QA build file and every bundled R / rlib file:
  #    adapter 0.13.1 --candidate-runtime = the pinned candidate inventory, proved against the Alpha.2 portable).
  $r = Invoke-Controller @('run', '--source', $found.source, '--portable', $found.portable, '--fixtures', $found.fixtures,
      '--rscript', (Join-Path $base 'R\bin\x64\Rscript.exe'), '--rlib', (Join-Path $base 'rlib'),
      '--out', $results, '--worker-exe', $exe, '--worker-sha', $qaSha, '--worker-tree', $tree, '--candidate-runtime', '--gui')
  $ret = $r.lines | Where-Object { $_ -like 'Returned evidence: *' } | Select-Object -Last 1
  if ($r.rc -ne 2 -or -not $ret) { Blocked "controller ended with exit $($r.rc) (messages above and in $log); no evidence archive to review." }
  $zip = $ret.Substring('Returned evidence: '.Length).Trim()
  if (-not (Test-Path -LiteralPath $zip)) { Blocked "evidence archive not found: $zip" }
  # 4. Independent replay of the returned archive (recomputes from raw evidence, executes no returned script).
  Write-Host "`nIndependent review of $(Split-Path $zip -Leaf):"
  $v = Invoke-Controller @('review', $zip, $found.fixtures, '--worker-sha', $qaSha, '--worker-tree-sha', $treeSha)
  $v.lines | Out-File -Encoding utf8 -LiteralPath ($zip + '.review.txt')
  # AUD-ATA4-01: state the outcome explicitly; only a consistent review whose last line says all cases pass is reported so
  $verdict = $v.lines | Where-Object { $_ -clike 'REVIEW*' } | Select-Object -Last 1
  if ($v.rc -eq 2 -and $verdict -clike '*. All cases pass. Not an acceptance verdict.') {
    Write-Host "`nPILOT OUTCOME: all cases pass and the review reproduced every claim (not an acceptance verdict)." -ForegroundColor Green
  } else {
    Write-Host "`nPILOT OUTCOME: NOT all cases pass, or the review did not reproduce the claims (review exit $($v.rc)). See the REVIEW line above." -ForegroundColor Yellow
  }
  Write-Host "`nReturn these files to the developer: $zip, $zip.review.txt, $log"
  Stop-Log
  if ($v.rc -eq 2) { exit 2 } elseif ($v.rc -eq 3) { exit 3 } else { exit 1 }
} catch { Blocked "$_" }
