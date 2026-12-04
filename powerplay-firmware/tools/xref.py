#!/usr/bin/env python3
"""Quick string -> code cross-reference finder for the PowerPlay app image.

Usage: xref.py app.bin "string" [context_insns]
Finds the string, finds literal-pool words pointing at it, then finds ARM/Thumb
PC-relative loads of that literal and disassembles around them.
"""
import struct, sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

BASE = 0x20008000

def main():
    data = open(sys.argv[1], 'rb').read()
    needle = sys.argv[2].encode().decode('unicode_escape').encode('latin1')
    ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    for soff in find_all(data, needle):
        saddr = BASE + soff
        print(f"string @ {saddr:#x}")
        lit = struct.pack('<I', saddr)
        for loff in find_all(data, lit):
            if loff % 4: continue
            laddr = BASE + loff
            # ARM: ldr rX,[pc,#imm] where pc = insn+8, imm up to 4095 (forward/back)
            for ioff in range(max(0, loff - 4096 - 8), min(len(data), loff + 4096), 4):
                w = struct.unpack_from('<I', data, ioff)[0]
                if (w & 0x0f7f0000) == 0x051f0000:  # LDR Rt,[PC,#+/-imm]
                    imm = w & 0xfff
                    up = (w >> 23) & 1
                    tgt = ioff + 8 + (imm if up else -imm)
                    if tgt == loff:
                        dis(data, ioff, ctx, CS_MODE_ARM)
            # Thumb: ldr rX,[pc,#imm8*4] (16-bit) target = align(pc+4,4)+imm
            for ioff in range(max(0, loff - 1024), loff, 2):
                h = struct.unpack_from('<H', data, ioff)[0]
                if (h & 0xf800) == 0x4800:
                    tgt = ((ioff + 4) & ~3) + (h & 0xff) * 4
                    if tgt == loff:
                        dis(data, ioff, ctx, CS_MODE_THUMB)
            print(f"  literal @ {laddr:#x}")

def find_all(data, needle):
    i = data.find(needle)
    while i != -1:
        yield i
        i = data.find(needle, i + 1)

def dis(data, off, ctx, mode):
    md = Cs(CS_ARCH_ARM, mode)
    step = 4 if mode == CS_MODE_ARM else 2
    start = max(0, off - ctx * step)
    tag = 'ARM' if mode == CS_MODE_ARM else 'THUMB'
    print(f"  -- {tag} ref @ {BASE+off:#x}")
    for i in md.disasm(data[start:off + ctx * step * 2], BASE + start):
        mark = '>>' if i.address == BASE + off else '  '
        print(f"   {mark} {i.address:#x}: {i.mnemonic} {i.op_str}")

if __name__ == '__main__':
    main()
