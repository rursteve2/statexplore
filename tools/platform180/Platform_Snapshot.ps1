# Snapshot of a StatExplore installation for the attended installer checks (44E / 44F, MA-041 / MA-042). It only reads; the one file it writes is -Out.
#   powershell -NoProfile -ExecutionPolicy Bypass -File Platform_Snapshot.ps1 -Program <folder> -Documents <folder> -Out before.json
#   powershell -NoProfile -ExecutionPolicy Bypass -File Platform_Snapshot.ps1 -Compare before.json,after.json
# Run it in the separate test account, before and after every step. Windows PowerShell 5.1 is enough (no Python).
param([string]$Program, [string]$Documents, [string]$Out, [string[]]$Compare)
$ErrorActionPreference = 'Stop'

function Get-Tree([string]$Folder) {
  $t = [ordered]@{}
  if ($Folder -and (Test-Path -LiteralPath $Folder)) {
    $root = (Resolve-Path -LiteralPath $Folder).ProviderPath.TrimEnd('\')
    Get-ChildItem -LiteralPath $root -Recurse -File -Force | Sort-Object FullName | ForEach-Object {
      $t[$_.FullName.Substring($root.Length + 1).Replace('\', '/')] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower() }
  }
  $t
}

function Get-Values([string]$Key, [string]$Prefix = '') {
  $v = [ordered]@{}
  if (Test-Path -LiteralPath $Key) {
    $k = Get-Item -LiteralPath $Key
    foreach ($n in ($k.GetValueNames() | Sort-Object)) { $v["$Prefix$n"] = [string]($k.GetValue($n) -join '|') }
    foreach ($s in ($k.GetSubKeyNames() | Sort-Object)) { $sub = Get-Values "$Key\$s" "$Prefix$s/"; foreach ($n in $sub.Keys) { $v[$n] = $sub[$n] } }
  }
  $v
}

if ($Compare) {
  if ($Compare.Count -eq 1) { $Compare = $Compare[0].Split(',') }      # -File passes "a,b" as one text
  $a, $b = $Compare | ForEach-Object { Get-Content -LiteralPath $_ -Raw -Encoding UTF8 | ConvertFrom-Json }
  $changes = 0
  foreach ($part in 'program', 'documents', 'settings', 'data_folder', 'shortcuts', 'installed', 'processes') {
    $x = @{}; $y = @{}
    if ($a.$part) { $a.$part.PSObject.Properties | ForEach-Object { $x[$_.Name] = $_.Value } }
    if ($b.$part) { $b.$part.PSObject.Properties | ForEach-Object { $y[$_.Name] = $_.Value } }
    $gone = @($x.Keys | Where-Object { -not $y.ContainsKey($_) } | Sort-Object)
    $new = @($y.Keys | Where-Object { -not $x.ContainsKey($_) } | Sort-Object)
    $other = @($x.Keys | Where-Object { $y.ContainsKey($_) -and $x[$_] -cne $y[$_] } | Sort-Object)
    $changes += $gone.Count + $new.Count + $other.Count
    '{0}: {1} before, {2} after; gone {3}, new {4}, changed {5}' -f $part, $x.Count, $y.Count, $gone.Count, $new.Count, $other.Count
    foreach ($s in @(@('gone', $gone), @('new', $new), @('changed', $other))) { $s[1] | Select-Object -First 8 | ForEach-Object { "    $($s[0]): $_" } }
  }
  if ($changes) { exit 1 } else { 'NO DIFFERENCE'; exit 0 }
}

if (-not $Out) { throw 'give -Out <file>' }
if (Test-Path -LiteralPath $Out) { throw "$Out exists; every snapshot gets its own file" }
$links = [ordered]@{}
$places = [Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('CommonPrograms'), [Environment]::GetFolderPath('Desktop'),
          [Environment]::GetFolderPath('CommonDesktopDirectory')
$places | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | ForEach-Object {
  Get-ChildItem -LiteralPath $_ -Recurse -Filter '*StatExplore*.lnk' -ErrorAction SilentlyContinue } | ForEach-Object {
  $links[$_.FullName] = (New-Object -ComObject WScript.Shell).CreateShortcut($_.FullName).TargetPath }
$entries = [ordered]@{}
foreach ($k in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall', 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall',
               'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall') {
  if (Test-Path $k) { Get-ChildItem $k | Where-Object { [string]$_.GetValue('DisplayName') -like 'StatExplore*' } | ForEach-Object {
    $entries[$_.Name] = "$($_.GetValue('DisplayName')) | $($_.GetValue('DisplayVersion')) | $($_.GetValue('InstallLocation'))" } }
}
$procs = [ordered]@{}
if ($Program) { Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($Program.TrimEnd('\') + '\', 'OrdinalIgnoreCase') } | ForEach-Object { $procs["$($_.Id)"] = $_.ProcessName } }
$snap = [ordered]@{ schema = 'sx-platform-snapshot/1'; taken = (Get-Date).ToString('s'); program = Get-Tree $Program; documents = Get-Tree $Documents
  settings = Get-Values 'HKCU:\Software\StatExplore'; data_folder = Get-Tree (Join-Path $env:LOCALAPPDATA 'StatExplore'); shortcuts = $links; installed = $entries; processes = $procs }
[IO.File]::WriteAllText($Out, ($snap | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding $false))
'{0}: program {1} files, documents {2}, settings {3}, shortcuts {4}, installed entries {5}, processes {6}' -f $Out, $snap.program.Count, $snap.documents.Count,
  $snap.settings.Count, $links.Count, $entries.Count, $procs.Count
