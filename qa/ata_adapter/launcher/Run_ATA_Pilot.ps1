# StatExplore ATA v0.2.1 - frozen QA pilot launcher. Runs the self-contained controller (its own Python runtime)
# against the separately labelled QA StatExplore.exe, then the independent review of the returned evidence ZIP.
# Nothing is installed or downloaded. Exit code 2 = run completed (never an acceptance verdict); 1 = blocked.
$ErrorActionPreference = 'Stop'
$kit = $PSScriptRoot
$ctl = Join-Path $kit 'controller\ATA_Controller\ATA_Controller.exe'
$results = Join-Path $kit 'results'
New-Item -ItemType Directory -Force -Path $results | Out-Null
$log = Join-Path $results ('launcher_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.log')
Start-Transcript -Path $log | Out-Null
function Blocked($msg) { Write-Host "BLOCKED: $msg" -ForegroundColor Red; Stop-Transcript | Out-Null; exit 1 }
function Pick($title, $filter) {
  Add-Type -AssemblyName System.Windows.Forms
  $d = New-Object System.Windows.Forms.OpenFileDialog
  $d.Title = $title; $d.Filter = $filter; $d.CheckFileExists = $true
  if ($d.ShowDialog() -ne 'OK') { Blocked 'cancelled; no test executed.' }
  $d.FileName
}
try {
  if (-not (Test-Path $ctl)) { Blocked "controller not found: $ctl" }
  $qaSha = ((Get-Content (Join-Path $kit 'QA_EXE_SHA256.txt') | Select-Object -First 1) -split '\s+')[0].ToLower()
  $tree = Join-Path $kit 'QA_BUILD_SHA256SUMS.txt'
  $treeSha = (Get-FileHash -Algorithm SHA256 $tree).Hash.ToLower()
  Write-Host "Expected QA StatExplore.exe SHA-256 (compare with the release notes): $qaSha"
  Write-Host "QA build manifest SHA-256 (compare with the release notes):           $treeSha"
  # 1. Pinned archives: looked up by SHA-256 in this folder, then in Downloads; otherwise you are asked.
  $found = @{}
  foreach ($dir in @($kit, (Split-Path $kit -Parent), (Join-Path $env:USERPROFILE 'Downloads'))) {
    if (-not (Test-Path $dir)) { continue }
    $j = & $ctl find $dir | ConvertFrom-Json
    foreach ($p in $j.PSObject.Properties) { if (-not $found.ContainsKey($p.Name)) { $found[$p.Name] = $p.Value } }
  }
  $labels = @{ source = 'accepted statexplore-1.4.0-alpha.2-source.zip'; portable = 'accepted StatExplore-1.4.0-alpha.2-portable.zip'; fixtures = 'StatExplore_Permanent_Fixtures_v0.16.0.zip' }
  foreach ($role in 'source', 'portable', 'fixtures') {
    if (-not $found.ContainsKey($role)) { $found[$role] = Pick ('Select the ' + $labels[$role]) 'ZIP archives|*.zip' }
    Write-Host ("{0,-9} {1}" -f $role, $found[$role])
  }
  # 2. QA executable: the extracted QA portable next to this kit, otherwise you are asked.
  $exe = Join-Path (Split-Path $kit -Parent) 'StatExplore-1.4.0-alpha.2-QA-ATA\StatExplore.exe'
  if (-not (Test-Path $exe)) { $exe = Pick 'Select StatExplore.exe in the extracted QA-ATA portable folder' 'StatExplore.exe|StatExplore.exe' }
  $actual = (Get-FileHash -Algorithm SHA256 $exe).Hash.ToLower()
  if ($actual -ne $qaSha) { Blocked "QA executable hash $actual does not match $qaSha" }
  $base = Split-Path $exe -Parent
  Write-Host "QA exe    $exe"
  # 3. Fresh pilot (the controller verifies every archive pin and every bundled R / rlib file first).
  & $ctl run --source $found.source --portable $found.portable --fixtures $found.fixtures `
      --rscript (Join-Path $base 'R\bin\x64\Rscript.exe') --rlib (Join-Path $base 'rlib') `
      --out $results --worker-exe $exe --worker-sha $qaSha --worker-tree $tree
  $runRc = $LASTEXITCODE
  if ($runRc -ne 2) { Blocked "controller ended with exit $runRc (see messages above); no evidence archive to review." }
  $zip = Get-ChildItem $results -Filter 'ATA_Pilot_*.zip' | Sort-Object LastWriteTime | Select-Object -Last 1
  # 4. Independent replay of the returned archive (recomputes from raw evidence, executes no returned script).
  Write-Host "`nIndependent review of $($zip.Name):"
  & $ctl review $zip.FullName $found.fixtures --worker-sha $qaSha --worker-tree-sha $treeSha | Tee-Object -FilePath ($zip.FullName + '.review.json')
  $revRc = $LASTEXITCODE
  Write-Host "`nReturn these files to the developer: $($zip.FullName), $($zip.FullName).review.json, $log"
  Stop-Transcript | Out-Null
  if ($revRc -ne 2) { exit 1 } else { exit 2 }
} catch { Blocked "$_" }
