$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
function Pick($title,$filter){
  $d=New-Object System.Windows.Forms.OpenFileDialog
  $d.Title=$title; $d.Filter=$filter; $d.CheckFileExists=$true
  if($d.ShowDialog() -ne 'OK'){throw 'Cancelled; no test executed.'}
  $d.FileName
}
try {
  $source=Pick 'Select accepted alpha.2 source ZIP' 'ZIP archives|*.zip'
  $portable=Pick 'Select accepted alpha.2 portable ZIP' 'ZIP archives|*.zip'
  $fixtures=Pick 'Select Permanent Fixtures v0.16.0 ZIP' 'ZIP archives|*.zip'
  $exe=Pick 'Select StatExplore.exe from extracted accepted alpha.2 portable' 'Executables|StatExplore.exe'
  $base=Split-Path -Parent $exe
  & py -3 "$PSScriptRoot\controller\adapter.py" --source $source --portable $portable --fixtures $fixtures --rscript "$base\R\bin\x64\Rscript.exe" --rlib "$base\rlib" --out "$PSScriptRoot\results"
  Write-Host 'Source pilot complete or blocked. Exit code 2 is deliberately not an acceptance verdict. Check the console and returned ZIP.'
} catch {Write-Host "BLOCKED: $_"; exit 2}
