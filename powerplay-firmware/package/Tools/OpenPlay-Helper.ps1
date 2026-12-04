<#
  OpenPlay card helper: prepares the PowerPlay's microSD card for each step in START-HERE.html.

  It only touches the files it manages in the root of the card:
    powerplay.bin  DumpNor2SD.bin  usercfg.txt  DONE.TXT  LOOKS.TXT  NOFX.TXT  OPENPLAY.LOG
  Your recordings are never touched. Every firmware copy is verified by SHA-256 after writing.

  Usage: double-click OpenPlay-Helper.cmd, or
         powershell -ExecutionPolicy Bypass -File OpenPlay-Helper.ps1 [-Card E:\] [-Action 1]
  Compatible with Windows PowerShell 5.1 and PowerShell 7.
#>
param([string]$Card = "", [string]$Action = "", [string[]]$Files = @(), [switch]$Yes)

$ErrorActionPreference = "Stop"
$Pkg = Split-Path -Parent $PSScriptRoot
$Backups = Join-Path $Pkg "My-Backups"
. (Join-Path $PSScriptRoot "Common.ps1")

function Expected-Sha([string]$rel) {
    $sums = Join-Path $Pkg "SHA256SUMS.txt"
    foreach ($line in Get-Content -LiteralPath $sums) {
        $parts = $line -split "\s+\*?", 2
        if ($parts.Count -eq 2 -and ($parts[1] -replace "\\", "/") -eq $rel) { return $parts[0].ToLower() }
    }
    throw "No checksum for $rel in SHA256SUMS.txt"
}

function Copy-Firmware([string]$rel, [string]$label) {
    $src = Join-Path $Pkg $rel
    $want = Expected-Sha $rel
    if ((Get-Sha $src) -ne $want) { throw "$rel in the package is damaged (checksum mismatch). Re-download the ZIP." }
    Remove-CardFiles @("powerplay.bin", "DumpNor2SD.bin", "usercfg.txt")
    $dst = CardFile "powerplay.bin"
    Copy-Item -LiteralPath $src -Destination $dst -Force
    if ((Get-Sha $dst) -ne $want) { Remove-Item -LiteralPath $dst -Force; throw "Copy to the card failed verification. Try another card." }
    Ok "$label copied to the card as powerplay.bin and verified (SHA-256 $($want.Substring(0,12))...)"
}

# ------------------------------------------------------------------ steps

function Step-Backup {
    Say "STEP 1 - prepare the backup card" "Cyan"
    Select-Card; Check-Card
    Remove-CardFiles @("powerplay.bin", "usercfg.txt")
    $p = CardFile "DumpNor2SD.bin"
    [System.IO.File]::WriteAllBytes($p, (New-Object byte[] 0))
    Ok "created empty DumpNor2SD.bin"
    Say "Next: eject the card, put it in the PowerPlay, power on, wait 2 minutes, power off." "Yellow"
}

function Step-SaveBackup {
    Say "STEP 2 - save the backup and prepare the picture test" "Cyan"
    Select-Card; Check-Card
    $p = CardFile "DumpNor2SD.bin"
    if (-not (Test-Path -LiteralPath $p)) { throw "DumpNor2SD.bin is not on the card. Run step 1 first." }
    $len = (Get-Item -LiteralPath $p).Length
    if ($len -eq 0) {
        Bad "DumpNor2SD.bin is still empty: your firmware did not make a backup."
        Info "That is OK. The SPI-programmer read in step 6 becomes your backup."
    } else {
        $problems = Test-NorImage $p
        if ($problems.Count) { Bad ("The backup looks wrong: " + ($problems -join "; ")); throw "Backup not usable. Keep the card as it is and ask for help." }
        New-Item -ItemType Directory -Force -Path $Backups | Out-Null
        $name = "PowerPlay-original-NOR-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".bin"
        $dst = Join-Path $Backups $name
        Copy-Item -LiteralPath $p -Destination $dst
        $h = Get-Sha $dst
        if ($h -ne (Get-Sha $p)) { throw "Backup copy failed verification" }
        Set-Content -LiteralPath ($dst + ".sha256") -Value ($h + " *" + $name) -Encoding ASCII
        Ok "backup saved: My-Backups\$name"
        Ok "SHA-256 $h"
        [void](Report-Layout $dst)
        Say "       Also copy the My-Backups folder somewhere else (USB stick or cloud)." "Yellow"
    }
    Remove-CardFiles @("DumpNor2SD.bin")
    Step-PictureTest -Inline
}

function Step-PictureTest([switch]$Inline) {
    if (-not $Inline) { Say "Picture test (stock firmware)" "Cyan"; Select-Card; Check-Card }
    Remove-CardFiles @("powerplay.bin", "DONE.TXT")
    Write-CardText "usercfg.txt" @("PQSaturation=1", "PQContrast=100", "rename")
    Say "Next: insert the card, power on, power off, power on again, record 20 seconds, power off." "Yellow"
}

function Step-PictureRestore {
    Say "STEP 4 - restore the normal picture" "Cyan"
    Select-Card; Check-Card
    $done = Test-Path -LiteralPath (CardFile "DONE.TXT")
    $still = Test-Path -LiteralPath (CardFile "usercfg.txt")
    if ($done) { Ok "DONE.TXT found: the PowerPlay read the test settings" }
    elseif ($still) { Bad "usercfg.txt was not renamed: your firmware ignored it. Note this down; the test will be repeated after step 7." }
    Remove-CardFiles @("DONE.TXT", "usercfg.txt")
    Write-CardText "usercfg.txt" @("PQSaturation=50", "PQContrast=50", "PQBrightness=50", "rename")
    Say "Next: insert the card, power on, power off, power on again: colour should be back to normal." "Yellow"
}

function Require-RecoveryProven {
    # Flashing is only offered once step 6 has saved a verified programmer read.
    $proof = @()
    if (Test-Path -LiteralPath $Backups) { $proof = @(Get-ChildItem -LiteralPath $Backups -Filter "PowerPlay-programmer-read-*.bin") }
    if ($proof.Count -gt 0) {
        Ok ("recovery proven earlier: My-Backups\" + $proof[0].Name)
        if (Report-Layout $proof[0].FullName) { return }
        $a = Read-Host "To continue anyway, type exactly: I ACCEPT THE RISK"
        if ($a -ne "I ACCEPT THE RISK") { throw "Stopped. Nothing was copied to the card." }
        return
    }
    Bad "Recovery has not been proven yet (step 6 has not saved a programmer read)."
    Info "If this update stops the PowerPlay booting, the SD-card updater may not work any more."
    Info "Only an SPI programmer can then repair it. Do step 6 first."
    $a = Read-Host "To continue anyway, type exactly: I ACCEPT THE RISK"
    if ($a -ne "I ACCEPT THE RISK") { throw "Stopped. Nothing was copied to the card." }
}

function Step-Stock {
    Say "Install OFFICIAL stock firmware 0002.0032.0001" "Cyan"
    Require-RecoveryProven
    Select-Card; Check-Card
    Copy-Firmware "Firmware-Stock/powerplay.bin" "ImmersionRC stock v2"
    Say "Next: insert the card, power on, and wait for the update to finish (up to 10 minutes). Do not power off during the update." "Yellow"
}

function Step-OpenPlay {
    Say "Install OpenPlay" "Cyan"
    Require-RecoveryProven
    Select-Card; Check-Card
    Remove-CardFiles @("LOOKS.TXT", "NOFX.TXT", "OPENPLAY.LOG", "DONE.TXT")
    Copy-Firmware "Firmware-OpenPlay/powerplay.bin" "OpenPlay"
    Say "Next: insert the card, power on, and wait for the update to finish (up to 10 minutes). Do not power off during the update." "Yellow"
}

function Step-Looks {
    Say "Put looks on the card" "Cyan"
    Select-Card; Check-Card
    $src = Join-Path $Pkg "Looks/LOOKS.TXT"
    if ($Files.Count -gt 0) { $src = $Files[0] }
    Remove-CardFiles @("powerplay.bin", "NOFX.TXT", "usercfg.txt", "DONE.TXT")
    Copy-Item -LiteralPath $src -Destination (CardFile "LOOKS.TXT") -Force
    $active = (Select-String -LiteralPath $src -Pattern "^\s*active\s*=\s*(\S+)" | Select-Object -First 1)
    if ($active) { Ok ("LOOKS.TXT copied, active look: " + $active.Matches[0].Groups[1].Value) } else { Ok "LOOKS.TXT copied" }
}

function Step-NoFx {
    Say "Turn all OpenPlay effects off" "Cyan"
    Select-Card; Check-Card
    [System.IO.File]::WriteAllBytes((CardFile "NOFX.TXT"), (New-Object byte[] 0))
    Ok "created NOFX.TXT (delete it to turn looks back on)"
}

function Step-Clean {
    Say "Remove all OpenPlay/test control files from the card" "Cyan"
    Select-Card; Check-Card
    Remove-CardFiles @("powerplay.bin", "DumpNor2SD.bin", "usercfg.txt", "DONE.TXT", "NOFX.TXT", "LOOKS.TXT", "OPENPLAY.LOG")
    Ok "card is clean (recordings untouched)"
}

function Step-Status {
    Say "Card status" "Cyan"
    Select-Card; Check-Card
    foreach ($n in @("powerplay.bin", "DumpNor2SD.bin", "usercfg.txt", "DONE.TXT", "LOOKS.TXT", "NOFX.TXT", "OPENPLAY.LOG")) {
        $p = CardFile $n
        if (Test-Path -LiteralPath $p) { Info ("{0,-16} {1,10} bytes" -f $n, (Get-Item -LiteralPath $p).Length) }
    }
    $log = CardFile "OPENPLAY.LOG"
    if (Test-Path -LiteralPath $log) { Say "--- OPENPLAY.LOG ---" "Cyan"; Get-Content -LiteralPath $log | ForEach-Object { Info $_ } }
    else { Info "No OPENPLAY.LOG (normal before OpenPlay is installed, and whenever LOOKS.TXT is absent)" }
}

function Step-CheckReads {
    Say "STEP 6 - check SPI-programmer reads" "Cyan"
    # -File mode passes "a,b" as one string: split it
    $reads = @($Files | ForEach-Object { $_ -split "," } | Where-Object { $_ } | ForEach-Object { $_.Trim().Trim('"') })
    if ($reads.Count -lt 2) {
        Info "Give the paths of two separate reads of the flash chip (drag each file into this window, then press Enter)."
        $r1 = Read-Host "First read"; $r2 = Read-Host "Second read"
        if (-not $r1 -or -not $r2) { Bad "two file paths are needed"; return }
        $reads = @($r1.Trim().Trim('"'), $r2.Trim().Trim('"'))
    }
    $okAll = $true
    foreach ($r in $reads) {
        $problems = Test-NorImage $r
        if ($problems.Count) { Bad ("{0}: {1}" -f (Split-Path -Leaf $r), ($problems -join "; ")); $okAll = $false }
        else { Ok ("{0}: valid PowerPlay flash image" -f (Split-Path -Leaf $r)) }
    }
    $d = Compare-Images $reads[0] $reads[1]
    if ($d) { Bad "the two reads differ ($d): the clip connection is unreliable"; $okAll = $false }
    else { Ok "the two reads are identical" }
    $prev = @()
    if (Test-Path $Backups) { $prev = @(Get-ChildItem -LiteralPath $Backups -Filter "PowerPlay-original-NOR-*.bin") }
    if ($prev.Count -gt 0) {
        $d2 = Compare-Images $prev[0].FullName $reads[0]
        if ($d2) { Info "differs from the SD-card backup: $d2 (small differences in the settings area at 0x738000-0x7B8000 are normal)" }
        else { Ok "identical to the SD-card backup" }
    }
    $layoutOk = $true
    if ($okAll) { $layoutOk = Report-Layout $reads[0] }
    if ($okAll) {
        New-Item -ItemType Directory -Force -Path $Backups | Out-Null
        $name = "PowerPlay-programmer-read-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".bin"
        Copy-Item -LiteralPath $reads[0] -Destination (Join-Path $Backups $name)
        Ok "saved as My-Backups\$name"
        if ($layoutOk) { Say "RECOVERY PROVEN: your programmer can read this chip reliably. You may continue to step 7." "Green" }
        else { Say "RECOVERY PROVEN, but STOP: the flash layout differs from v2. Send the read for checking before step 7." "Yellow" }
    } else {
        Say "Recovery is NOT proven yet. Do not flash anything. See RECOVERY.html, 'If the reads fail'." "Red"
    }
}

$menu = [ordered]@{
    "1" = @("Backup: prepare card (creates DumpNor2SD.bin)", { Step-Backup })
    "2" = @("Backup: save it to this PC + prepare picture test", { Step-SaveBackup })
    "3" = @("Picture test: put the test file on the card again", { Step-PictureTest })
    "4" = @("Picture test: restore normal picture", { Step-PictureRestore })
    "6" = @("Recovery: check two SPI-programmer reads", { Step-CheckReads })
    "7" = @("Install OFFICIAL stock firmware v2", { Step-Stock })
    "8" = @("Install OpenPlay firmware", { Step-OpenPlay })
    "9" = @("Looks: copy LOOKS.TXT to the card", { Step-Looks })
    "N" = @("Looks: turn all effects off (NOFX.TXT)", { Step-NoFx })
    "S" = @("Show card status and OPENPLAY.LOG", { Step-Status })
    "C" = @("Clean the card (remove all control files)", { Step-Clean })
}

function Run([string]$k) {
    $k = $k.ToUpper()
    if (-not $menu.Contains($k)) { Bad "Unknown choice '$k'"; return }
    try { & $menu[$k][1] } catch { Bad $_.Exception.Message }
}

if ($Action) { Run $Action; exit 0 }
while ($true) {
    Say ""
    Say "OpenPlay helper - choose the step from START-HERE.html" "Cyan"
    foreach ($k in $menu.Keys) { Info ("[{0}] {1}" -f $k, $menu[$k][0]) }
    Info "[Q] Quit"
    $c = Read-Host "Choice"
    if ($c -match "^[qQ]$") { break }
    Run $c
}
