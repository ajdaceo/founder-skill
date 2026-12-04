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
$NorSize = 8388608

function Say([string]$m, [string]$c = "Gray") { Write-Host $m -ForegroundColor $c }
function Ok([string]$m) { Say ("  OK   " + $m) "Green" }
function Bad([string]$m) { Say ("  !!   " + $m) "Red" }
function Info([string]$m) { Say ("       " + $m) "Gray" }

function Confirm-Step([string]$q) {
    if ($Yes) { return $true }
    $a = Read-Host ($q + " [y/N]")
    return ($a -match "^(y|yes)$")
}

function Get-Sha([string]$p) { return (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLower() }

function Expected-Sha([string]$rel) {
    $sums = Join-Path $Pkg "SHA256SUMS.txt"
    foreach ($line in Get-Content -LiteralPath $sums) {
        $parts = $line -split "\s+\*?", 2
        if ($parts.Count -eq 2 -and ($parts[1] -replace "\\", "/") -eq $rel) { return $parts[0].ToLower() }
    }
    throw "No checksum for $rel in SHA256SUMS.txt"
}

function Select-Card {
    if ($script:Card) { return }
    $isWin = ($env:OS -eq "Windows_NT")
    if ($isWin) {
        $disks = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=2")
        if ($disks.Count -gt 0) {
            Say "Removable drives found:" "Cyan"
            foreach ($d in $disks) {
                $gb = [math]::Round($d.Size / 1GB, 1)
                Info ("{0}  {1,-10} {2} GB  {3}" -f $d.DeviceID, $d.FileSystem, $gb, $d.VolumeName)
            }
        }
    }
    $l = Read-Host "Drive letter of the PowerPlay's microSD card (e.g. E)"
    $l = $l.Trim().TrimEnd(":", "\")
    if ($l.Length -eq 1) { $script:Card = $l + ":\" } else { $script:Card = $l }
}

function Check-Card {
    if (-not (Test-Path -LiteralPath $script:Card -PathType Container)) { throw "Card not found at $script:Card" }
    if ($env:OS -eq "Windows_NT") {
        $id = $script:Card.Substring(0, 2)
        $d = Get-CimInstance Win32_LogicalDisk -Filter ("DeviceID='" + $id + "'")
        if ($d -and $d.DriveType -ne 2) {
            if (-not (Confirm-Step "$id is not a removable drive. Are you sure it is the PowerPlay's card?")) { throw "Cancelled" }
        }
        if ($d -and $d.FileSystem -ne "FAT32") { Bad ("Card is " + $d.FileSystem + ", not FAT32. Format it in the PowerPlay first (32 GB or smaller).") ; throw "Wrong file system" }
        if ($d -and $d.FreeSpace -lt 64MB) { throw "Less than 64 MB free on the card" }
    }
    Ok ("Card: " + $script:Card)
}

function CardFile([string]$n) { return Join-Path $script:Card $n }

function Remove-CardFiles([string[]]$names) {
    foreach ($n in $names) {
        $p = CardFile $n
        if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force; Info "removed $n from the card" }
    }
}

function Write-CardText([string]$name, [string[]]$lines) {
    $p = CardFile $name
    [System.IO.File]::WriteAllText($p, (($lines -join "`r`n") + "`r`n"), (New-Object System.Text.ASCIIEncoding))
    Ok "wrote $name"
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

function Test-NorImage([string]$p) {
    # returns a list of problems; empty list = plausible full PowerPlay NOR image
    $problems = @()
    $len = (Get-Item -LiteralPath $p).Length
    if ($len -ne $NorSize) { $problems += "size is $len bytes, expected $NorSize" }
    if ($len -ge 4) {
        $fs = [System.IO.File]::OpenRead($p)
        try {
            $buf = New-Object byte[] 0xD000
            $n = $fs.Read($buf, 0, $buf.Length)
            $tag = [System.Text.Encoding]::ASCII.GetString($buf, 0, 4)
            if ($tag -ne "MCR5") { $problems += "does not start with MCR5 (found '$tag')" }
            if ($n -ge 0xC004 -and [System.Text.Encoding]::ASCII.GetString($buf, 0xC000, 4) -ne "MCR5") { $problems += "no application header at 0xC000" }
            $ff = 0; foreach ($b in $buf) { if ($b -eq 0xFF) { $ff++ } }
            if ($ff -eq $n) { $problems += "first 52 KB are all 0xFF (blank or failed read)" }
        } finally { $fs.Close() }
    }
    return ,$problems
}

function Read-Bytes([string]$p, [int]$offset, [int]$count) {
    $fs = [System.IO.File]::OpenRead($p)
    try {
        $buf = New-Object byte[] $count
        [void]$fs.Seek($offset, [System.IO.SeekOrigin]::Begin)
        $n = $fs.Read($buf, 0, $count)
        if ($n -ne $count) { return $null }
        return ,$buf
    } finally { $fs.Close() }
}

function Test-Layout([string]$img) {
    # The SD updater keeps the partition table already on the device and lays the
    # new image out by it, so the device's table must equal the one v2 was built for.
    # Table: NOR 0xC0..0x13F; in powerplay.bin the NOR starts after a 32-byte header.
    $mine = Read-Bytes $img 0xC0 0x80
    $v2 = Read-Bytes (Join-Path $Pkg "Firmware-Stock/powerplay.bin") (0x20 + 0xC0) 0x80
    if (-not $mine -or -not $v2) { return $false }
    for ($i = 0; $i -lt 0x80; $i++) { if ($mine[$i] -ne $v2[$i]) { return $false } }
    return $true
}

function Report-Layout([string]$img) {
    if (Test-Layout $img) { Ok "flash layout (partition table) is identical to stock v2"; return $true }
    Bad "flash layout (partition table) DIFFERS from stock v2."
    Info "Installing v2 or OpenPlay could then write parts of the image to the wrong place."
    Info "Do not install anything. Send the backup file for checking first."
    return $false
}

function Compare-Images([string]$a, [string]$b) {
    # returns "" when identical, otherwise a short description of where they differ
    if ((Get-Item -LiteralPath $a).Length -ne (Get-Item -LiteralPath $b).Length) { return "different sizes" }
    if ((Get-Sha $a) -eq (Get-Sha $b)) { return "" }
    if (-not ("OpenPlayDiff" -as [type])) {
        Add-Type -TypeDefinition @"
public static class OpenPlayDiff {
    public static long[] Diff(byte[] x, byte[] y) {
        long n = 0, first = -1, last = -1;
        for (long i = 0; i < x.Length; i++) if (x[i] != y[i]) { n++; if (first < 0) first = i; last = i; }
        return new long[] { n, first, last };
    }
}
"@
    }
    $r = [OpenPlayDiff]::Diff([System.IO.File]::ReadAllBytes($a), [System.IO.File]::ReadAllBytes($b))
    return ("{0} bytes differ, between 0x{1:X6} and 0x{2:X6}" -f $r[0], $r[1], $r[2])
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
