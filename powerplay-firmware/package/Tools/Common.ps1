<#
  Shared functions for the OpenPlay Windows scripts (dot-sourced).
  Expects $Pkg (package folder) and optionally $Card / $Yes in the caller's scope.
  Compatible with Windows PowerShell 5.1 and PowerShell 7.
#>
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
        if ($d -and $d.FileSystem -ne "FAT32") { Info ("Card is " + $d.FileSystem + ". If the PowerPlay has trouble with it, format it in the PowerPlay (32 GB or smaller cards are safest).") }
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

# Partition table of stock v2 0002.0032.0001 (NOR 0xC0..0x13F), checked against the vendor
# file by tests/test_package.py. Embedded so the check also works in the test kit.
$V2PartitionTable = "802b0000c005000003000000c005000040310000800800000300000080080000c0390000000200000300000000020000c03b0000000200000300000000020000c03d0000400000000100000040000000003e00000e000000010000000e0000000000000000000000000000000000000000000000000000000000000000000000"

function Test-Layout([string]$img) {
    # The SD updater keeps the partition table already on the device and lays the
    # new image out by it, so the device's table must equal the one v2 was built for.
    $mine = Read-Bytes $img 0xC0 0x80
    if (-not $mine) { return $false }
    $hex = -join ($mine | ForEach-Object { $_.ToString("x2") })
    return ($hex -eq $V2PartitionTable)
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
