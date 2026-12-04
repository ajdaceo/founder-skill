#!/bin/sh
# Drives the Windows scripts under PowerShell 7 against a simulated card.
# Needs `pwsh` (or PWSH=/path/to/pwsh) and PP_STOCK_BIN; skipped otherwise.
set -e
cd "$(dirname "$0")/.."
PWSH=${PWSH:-pwsh}
if ! command -v "$PWSH" >/dev/null 2>&1; then echo "pwsh not found: Windows script tests skipped"; exit 0; fi
if [ ! -f "$PP_STOCK_BIN" ]; then echo "PP_STOCK_BIN not set: Windows script tests skipped"; exit 0; fi
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export OPENPLAY_NONINTERACTIVE=1
# an 8 MiB "flash dump": the NOR inside the stock update file, padded with 0xFF
python3 -c "import sys; d=open(sys.argv[1],'rb').read()[32:]; open(sys.argv[2],'wb').write(d+b'\xff'*(8388608-len(d)))" "$PP_STOCK_BIN" "$T/dump.bin"
KIT="$T/kit"; mkdir -p "$KIT/Tools"; cp package/Tools/Common.ps1 package/Tools/OpenPlay-Test.ps1 "$KIT/Tools/"
C="$T/card"; mkdir -p "$C/DCIM"; echo x > "$C/powerplay.bin"
run() { "$PWSH" -NoProfile -File "$KIT/Tools/OpenPlay-Test.ps1" -Card "$C" "$@"; }
fail() { echo "FAIL: $1"; exit 1; }
run > "$T/o1"; [ ! -f "$C/powerplay.bin" ] || fail "powerplay.bin not removed"; [ -f "$C/DumpNor2SD.bin" ] || fail "no backup request"
cp "$T/dump.bin" "$C/DumpNor2SD.bin"; run > "$T/o2"
grep -q "layout is identical" "$T/o2" || fail "layout check"; grep -q "PQSaturation=1" "$C/usercfg.txt" || fail "test file"
mv "$C/usercfg.txt" "$C/DONE.TXT"; echo clip > "$C/DCIM/A0001.MP4"
run -Answers N,Y,NA > "$T/o3"; grep -q "PQSaturation=50" "$C/usercfg.txt" || fail "restore file"
mv "$C/usercfg.txt" "$C/DONE.TXT"; run > "$T/o4"; grep -q "TEST COMPLETE" "$T/o4" || fail "completion"
R="$KIT/My-Results/OpenPlay-Test-Results.txt"
for k in "BACKUP: saved" "LAYOUT: partition table identical" "SETTINGS FILE: read" "ANSWER recording grey/harsh: Y" "ANSWER screen grey/harsh: NA" "RESTORE: done"; do
  grep -q "$k" "$R" || fail "result line: $k"; done
[ "$(ls "$C")" = "DCIM" ] || fail "card not clean: $(ls "$C")"
# firmware without the backup or settings-file features
rm -rf "$KIT/My-Results" "$C"; mkdir -p "$C/DCIM"
run > /dev/null; run -Answers Y > /dev/null; run -Answers Y > "$T/o5"
grep -q "NOT read" "$KIT/My-Results/OpenPlay-Test-Results.txt" || fail "unsupported firmware path"
echo "Windows script tests: OK"
