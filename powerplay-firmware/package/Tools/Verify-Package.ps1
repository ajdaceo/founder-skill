<#
  Checks every file in this package against SHA256SUMS.txt, and the official ImmersionRC
  file against the vendor's known SHA-256. Windows PowerShell 5.1 or PowerShell 7.
#>
$ErrorActionPreference = "Stop"
$Pkg = Split-Path -Parent $PSScriptRoot
$bad = 0; $n = 0
foreach ($line in Get-Content -LiteralPath (Join-Path $Pkg "SHA256SUMS.txt")) {
    if (-not $line.Trim() -or $line.StartsWith("#")) { continue }
    $parts = $line -split "\s+\*?", 2
    $p = Join-Path $Pkg ($parts[1] -replace "/", [System.IO.Path]::DirectorySeparatorChar)
    $n++
    if (-not (Test-Path -LiteralPath $p)) { Write-Host "  MISSING  $($parts[1])" -ForegroundColor Red; $bad++; continue }
    $h = (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLower()
    if ($h -eq $parts[0].ToLower()) { Write-Host "  OK       $($parts[1])" -ForegroundColor Green }
    else { Write-Host "  DAMAGED  $($parts[1])" -ForegroundColor Red; $bad++ }
}
$stock = Join-Path $Pkg "Firmware-Stock/powerplay.bin"
$vendor = "efea521a9413a7db880700b5e6173b7d390c046be023580fdceeccae04475c54"
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $stock).Hash.ToLower() -eq $vendor) {
    Write-Host "  OK       stock firmware is the genuine ImmersionRC 0002.0032.0001 file" -ForegroundColor Green
} else { Write-Host "  !!       stock firmware does not match ImmersionRC's file" -ForegroundColor Red; $bad++ }
Write-Host ""
if ($bad -eq 0) { Write-Host "ALL $n FILES VERIFIED" -ForegroundColor Green; exit 0 }
Write-Host "$bad PROBLEM(S): re-download the ZIP before using it" -ForegroundColor Red; exit 1
