#!/usr/bin/env python3
"""Annotate Ghidra raw-binary decompilation: resolve DAT_<literal-pool> to the
string or address it holds.

Usage: annotate.py app.bin app_decomp.c > app_annot.c
DAT_20030fe8 (pool word -> 0x2029e603 "FW version...") becomes
DAT_20030fe8/*"FW version : %04X..."*/ ; pointers to code become /*->20031234*/.
"""
import re, struct, sys
BASE = 0x20008000
app = open(sys.argv[1], 'rb').read()
END = BASE + len(app)

def cstr(addr):
    o = addr - BASE
    if not (0 <= o < len(app)): return None
    e = app.find(b'\0', o)
    s = app[o:e]
    if len(s) < 2 or len(s) > 300: return None
    if not all(32 <= c < 127 or c in (9, 10, 13, 27) for c in s): return None
    return s.decode('latin1').replace('\x1b', '\\e').replace('\r', '\\r').replace('\n', '\\n').replace('*/', '*_/')

def repl(m):
    a = int(m.group(1), 16)
    o = a - BASE
    if not (0 <= o <= len(app) - 4): return m.group(0)
    v = struct.unpack_from('<I', app, o)[0]
    s = cstr(v)
    if s is not None:
        return f'{m.group(0)}/*"{s[:90]}"*/'
    if BASE <= v < 0x20700000:
        return f'{m.group(0)}/*->{v:08x}*/'
    if 0x1f000000 <= v < 0x1f400000:
        return f'{m.group(0)}/*REG {v:08x}*/'
    return f'{m.group(0)}/*={v:#x}*/'

src = open(sys.argv[2], encoding='utf-8', errors='replace').read()
sys.stdout.write(re.sub(r'\bDAT_(2[0-9a-f]{7})\b', repl, src))
