#!/usr/bin/env python3
"""Find Ghidra-decompiled functions that reference a string.

Usage: strref.py app.bin app_decomp.c "substring" [maxlines]
Ghidra's raw-binary output names data by address (DAT_xxxxxxxx / s_..._xxxxxxxx /
PTR_..._xxxxxxxx); we search for the string's address in any of those forms.
"""
import re, sys
BASE = 0x20008000
app = open(sys.argv[1], 'rb').read()
dec = open(sys.argv[2], encoding='utf-8', errors='replace').read()
needle = sys.argv[3].encode()
maxl = int(sys.argv[4]) if len(sys.argv) > 4 else 80
funcs = re.split(r'(?m)^// ==== ', dec)
i = app.find(needle)
while i != -1:
    # walk back to start of the C string
    s = i
    while s > 0 and app[s - 1] != 0:
        s -= 1
    addr = BASE + s
    tag = f"{addr:08x}"
    print(f"== string @ {addr:#x}: {app[s:app.find(b'\\0', s)][:70]!r}")
    for f in funcs:
        if tag in f:
            lines = f.splitlines()
            print(f"--- {lines[0]}")
            print("\n".join(lines[1:maxl]))
    i = app.find(needle, i + 1)
