<#
  OpenPlay hardware test (no flashing). Guided: run it every time the card is in the PC.

  It works out which step you are on, prepares the card for the next one, and records
  your answers in My-Results\OpenPlay-Test-Results.txt (send that file back).

  Steps:  A  backup      - the stock firmware copies its flash memory to the card
          B  picture     - stock settings file: colour almost off, contrast maximum
          C  restore     - stock settings file: colour and contrast back to 50
  Nothing here installs or changes firmware. powerplay.bin is removed from the card
  if present, so no update can start by accident.

  Usage: double-click "OpenPlay-Test.cmd", or
         powershell -ExecutionPolicy Bypass -File OpenPlay-Test.ps1 [-Card E:\] [-Answers y,n,...] [-Reset]
  Compatible with Windows PowerShell 5.1 and PowerShell 7.
#>
param([string]$Card = "", [string[]]$Answers = @(), [switch]$Yes, [switch]$Reset)

$ErrorActionPreference = "Stop"
$Pkg = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "Common.ps1")

$Results = Join-Path $Pkg "My-Results"
$StateFile = Join-Path $Results "state.txt"
$Report = Join-Path $Results "OpenPlay-Test-Results.txt"
$Managed = @("powerplay.bin", "DumpNor2SD.bin", "usercfg.txt", "DONE.TXT", "LOOKS.TXT", "NOFX.TXT", "OPENPLAY.LOG")

# -Answers lets the tests (and impatient users) pre-answer the questions in order
$script:AnswerQueue = New-Object System.Collections.Queue
foreach ($a in @($Answers | ForEach-Object { $_ -split "," })) { if ($a) { $script:AnswerQueue.Enqueue($a.Trim()) } }

function Ask([string]$q, [string[]]$choices) {
    while ($true) {
        if ($script:AnswerQueue.Count -gt 0) { $a = [string]$script:AnswerQueue.Dequeue(); Say ("$q " + $a) "White" }
        else { $a = Read-Host ($q + " [" + ($choices -join "/") + "]") }
        $a = ("" + $a).Trim().ToUpper()
        foreach ($c in $choices) { if ($a -eq $c.ToUpper()) { return $c.ToUpper() } }
        Bad ("Please type one of: " + ($choices -join ", "))
        if ($script:AnswerQueue.Count -eq 0 -and $env:OPENPLAY_NONINTERACTIVE) { throw "no answer" }
    }
}

function Get-State {
    if (Test-Path -LiteralPath $StateFile) { return (Get-Content -LiteralPath $StateFile -TotalCount 1).Trim() }
    return "start"
}
function Set-State([string]$s) {
    New-Item -ItemType Directory -Force -Path $Results | Out-Null
    Set-Content -LiteralPath $StateFile -Value $s -Encoding ASCII
}
function Note([string]$line) {
    New-Item -ItemType Directory -Force -Path $Results | Out-Null
    Add-Content -LiteralPath $Report -Value ((Get-Date -Format "yyyy-MM-dd HH:mm") + "  " + $line) -Encoding ASCII
}

function Newest-Recording {
    $exts = @(".mp4", ".mov", ".avi", ".ts")
    $files = @(Get-ChildItem -LiteralPath $script:Card -Recurse -File -ErrorAction SilentlyContinue |
               Where-Object { $exts -contains $_.Extension.ToLower() } | Sort-Object LastWriteTime -Descending)
    if ($files.Count -gt 0) { return $files[0] }
    return $null
}

function Say-Do([string[]]$lines) {
    Say ""
    Say "NOW DO THIS:" "Yellow"
    $i = 1
    foreach ($l in $lines) { Say ("  " + $i + ". " + $l) "Yellow"; $i++ }
    Say "  Then put the card back in this PC and run OpenPlay-Test again." "Yellow"
}

$VideoSource = "Connect your video source as you normally do when recording (goggles/receiver AV cable, FPV camera powered)."

function Instructions-Backup {
    Say-Do @(
        "Put the card in the PowerPlay.",
        "Hold the power button to switch it on.",
        "Wait 3 minutes. The PowerPlay is copying its memory to the card; it may freeze. That is expected.",
        "Switch it off by holding the power button. If it does not respond, pop out both batteries.")
}

function Instructions-Picture {
    Say-Do @(
        "Put the card in the PowerPlay. $VideoSource",
        "Switch on. Wait 20 seconds. Switch off. (The first start reads the test settings.)",
        "Switch on again. (The second start uses them.)",
        "Point the FPV camera at something colourful. If the PowerPlay's screen shows the picture, note whether it looks almost grey and harsh.",
        "Press the rocker once to start recording. Record about 20 seconds. Press the rocker again to stop.",
        "Switch off.")
}

function Instructions-Restore {
    Say-Do @(
        "Put the card in the PowerPlay.",
        "Switch on. Wait 20 seconds. Switch off.",
        "Switch on again: colour and contrast are back to normal. Switch off.")
}

function Prepare-Backup {
    Remove-CardFiles $Managed
    [System.IO.File]::WriteAllBytes((CardFile "DumpNor2SD.bin"), (New-Object byte[] 0))
    Ok "card prepared for the backup (empty DumpNor2SD.bin)"
    Set-State "backup"
    Instructions-Backup
}

function Prepare-Picture {
    Remove-CardFiles @("powerplay.bin", "DumpNor2SD.bin", "DONE.TXT", "usercfg.txt", "LOOKS.TXT", "NOFX.TXT")
    $rec = Newest-Recording
    if ($rec) { Set-State ("picture`t" + $rec.FullName.Substring($script:Card.Length)) } else { Set-State "picture" }
    Write-CardText "usercfg.txt" @("PQSaturation=1", "PQContrast=100", "rename")
    Ok "card prepared for the picture test"
    Instructions-Picture
}

function Prepare-Restore {
    Remove-CardFiles @("powerplay.bin", "DONE.TXT", "usercfg.txt")
    Write-CardText "usercfg.txt" @("PQSaturation=50", "PQContrast=50", "PQBrightness=50", "rename")
    Set-State "restore"
    Instructions-Restore
}

function Save-Backup([string]$p) {
    $problems = Test-NorImage $p
    if ($problems.Count) {
        Bad ("The backup is incomplete or damaged: " + ($problems -join "; "))
        Info "Usually the PowerPlay was switched off too early."
        Note ("BACKUP: present but invalid (" + ($problems -join "; ") + ")")
        return $false
    }
    $dir = Join-Path $Results "Backup"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $name = "PowerPlay-original-NOR-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".bin"
    $dst = Join-Path $dir $name
    Copy-Item -LiteralPath $p -Destination $dst
    $h = Get-Sha $dst
    if ($h -ne (Get-Sha $p)) { throw "Backup copy failed verification. Run OpenPlay-Test again." }
    Set-Content -LiteralPath ($dst + ".sha256") -Value ($h + " *" + $name) -Encoding ASCII
    Ok "backup saved: My-Results\Backup\$name"
    Note ("BACKUP: saved $name, SHA-256 $h")
    if (Test-Layout $dst) { Note "LAYOUT: partition table identical to stock v2" ; Ok "flash layout is identical to stock v2" }
    else { Note "LAYOUT: partition table DIFFERS from stock v2"; Bad "flash layout differs from stock v2 (noted for later; it does not affect this test)" }
    Say "       Copy the My-Results folder somewhere safe too (USB stick or cloud)." "Yellow"
    return $true
}

# ---------------------------------------------------------------------------------

Say "OpenPlay hardware test (nothing is flashed)" "Cyan"
if ($Reset) { Remove-Item -LiteralPath $StateFile -ErrorAction SilentlyContinue; Ok "test restarted" }
Select-Card
Check-Card
if (Test-Path -LiteralPath (CardFile "powerplay.bin")) {
    Remove-CardFiles @("powerplay.bin")
    Info "(a firmware update file was on the card; it was removed so nothing can be flashed)"
}

$stateLine = Get-State
$state = ($stateLine -split "`t")[0]
switch ($state) {
    "start" {
        Note "TEST STARTED"
        Prepare-Backup
    }
    "backup" {
        $p = CardFile "DumpNor2SD.bin"
        $len = 0
        if (Test-Path -LiteralPath $p) { $len = (Get-Item -LiteralPath $p).Length }
        if ($len -gt 0) {
            if (Save-Backup $p) { Prepare-Picture }
            else {
                $a = Ask "Try the backup again (wait the full 3 minutes)?" @("Y", "N")
                if ($a -eq "Y") { Prepare-Backup } else { Note "BACKUP: skipped after a failed attempt"; Prepare-Picture }
            }
        } else {
            $a = Ask "Did you switch the PowerPlay on with this card and wait 3 minutes?" @("Y", "N")
            if ($a -eq "N") { Prepare-Backup }
            else {
                Bad "No backup was written: this firmware has no built-in backup feature."
                Info "That is fine for this test. A backup can be made later in another way."
                Note "BACKUP: not supported by the installed firmware (file stayed empty)"
                Prepare-Picture
            }
        }
    }
    "picture" {
        if (Test-Path -LiteralPath (CardFile "DONE.TXT")) {
            Ok "the PowerPlay read the test settings (it renamed usercfg.txt to DONE.TXT)"
            Note "SETTINGS FILE: read by the firmware (DONE.TXT present)"
            $before = ""
            if (($stateLine -split "`t").Count -gt 1) { $before = ($stateLine -split "`t")[1] }
            $rec = Newest-Recording
            if (-not $rec -or ($before -and $rec.FullName.Substring($script:Card.Length) -eq $before)) {
                Bad "No new recording found on the card."
                $a = Ask "Record now? (N = I recorded nothing, finish without it)" @("Y", "N")
                if ($a -eq "Y") {
                    Say-Do @("Put the card in the PowerPlay. $VideoSource", "Switch on (once is enough now).",
                             "Point the FPV camera at something colourful and record about 20 seconds with the rocker.", "Switch off.")
                    exit 0
                }
                Note "RECORDING: none made"
            } else {
                Ok ("newest recording: " + $rec.FullName.Substring($script:Card.Length) + "  (" + $rec.LastWriteTime + ")")
                Note ("RECORDING: " + $rec.FullName.Substring($script:Card.Length) + ", " + $rec.Length + " bytes, " + $rec.LastWriteTime)
                $a = Ask "Open it now to watch?" @("Y", "N")
                if ($a -eq "Y" -and $env:OS -eq "Windows_NT") { Start-Process -FilePath $rec.FullName }
                $rq = Ask "In the RECORDING, is the colour almost gone (nearly black and white) with harsh contrast?" @("Y", "N", "UNSURE")
                Note "ANSWER recording grey/harsh: $rq"
            }
            $sq = Ask "On the PowerPlay's own SCREEN during the test, was the picture almost grey and harsh? (NA = no live picture on the screen)" @("Y", "N", "NA")
            Note "ANSWER screen grey/harsh: $sq"
            Prepare-Restore
        } elseif (Test-Path -LiteralPath (CardFile "usercfg.txt")) {
            $a = Ask "Did you switch the PowerPlay on, off and on again with this card?" @("Y", "N")
            if ($a -eq "N") { Instructions-Picture }
            else {
                Bad "The firmware did not read the test file (usercfg.txt is unchanged)."
                Info "Your installed firmware does not support this test. Nothing was changed on the PowerPlay."
                Note "SETTINGS FILE: NOT read by the firmware (usercfg.txt unchanged)"
                Remove-CardFiles @("usercfg.txt")
                Set-State "done"
            }
        } else {
            Bad "The test file is missing from the card; putting it back."
            Prepare-Picture
        }
    }
    "restore" {
        if (Test-Path -LiteralPath (CardFile "DONE.TXT")) {
            Remove-CardFiles @("DONE.TXT")
            Ok "picture settings restored to 50/50/50"
            Note "RESTORE: done"
            Set-State "done"
        } else {
            $a = Ask "Did you switch the PowerPlay on, off and on again with this card?" @("Y", "N")
            if ($a -eq "N") { Instructions-Restore }
            else {
                Bad "The restore file was not read. Set CONTRAST and SATURATION back to the middle in the PowerPlay's menu."
                Note "RESTORE: file not read; user asked to reset in the menu"
                Remove-CardFiles @("usercfg.txt")
                Set-State "done"
            }
        }
    }
    "done" { }
    default { Set-State "start"; Prepare-Backup }
}

if ((Get-State) -eq "done") {
    Say ""
    Say "TEST COMPLETE. Nothing was flashed; the card holds only your recordings." "Green"
    Say "Send this file back: $Report" "Green"
    if (Test-Path -LiteralPath $Report) { Say "--- results ---" "Cyan"; Get-Content -LiteralPath $Report | ForEach-Object { Info $_ } }
    Info "(To run the whole test again: double-click Restart-Test.cmd)"
}
