#!/usr/bin/env python3
"""Build an OpenPlay powerplay.bin from the stock ImmersionRC update file.

    python3 tools/build.py --base <stock powerplay.bin> [--out build/powerplay.bin]

Steps, each one checked:
  1. The base must be a known stock image (SHA-256 allow-list in ppfw.KNOWN) with a valid digest.
  2. Every patched word must hold its expected stock value before it is replaced.
  3. The payload (payload/Makefile -> build/payload.bin) goes into the unused gap after
     the application image. That gap must be all zero in the base image.
  4. The APP stage header's block count and size grow just enough for the IPL to load it.
     The result must stay below the stock BSS and the first FAT partition.
  5. The NOR image is re-wrapped (AITS tag + salted MD5) and re-parsed as a self-check.

The vendor image itself is never redistributed: users build from their own download.
"""
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ppfw  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_BASE = ppfw.APP_BASE
APP_HDR = 0xC000            # MCR5 stage header for the application
APP_NOR = 0xD000            # application payload start in NOR
STOCK_APP_SIZE = 0x448D14
STOCK_APP_NBLK = 0x44A
CAVE_START = 0x20450D14     # end of the stock image
CAVE_END = 0x20458000       # first byte of stock BSS (zeroed by 0x202378F0)
FIRST_PART = 0x570000       # SF:0 FAT partition in NOR


def bl(src, dst, cond=0xE):
    off = (dst - src - 8) >> 2
    assert -(1 << 23) <= off < (1 << 23), "branch out of range"
    return (cond << 28) | (0b1011 << 24) | (off & 0xFFFFFF)


def b(src, dst, cond=0xE):
    off = (dst - src - 8) >> 2
    assert -(1 << 23) <= off < (1 << 23), "branch out of range"
    return (cond << 28) | (0b1010 << 24) | (off & 0xFFFFFF)


MOV_R0_R4 = 0xE1A00004
MOV_R4_R0 = 0xE1A04000


def read_syms(elf_path):
    from elftools.elf.elffile import ELFFile
    out = {}
    with open(elf_path, "rb") as f:
        for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols():
            if s.name:
                out[s.name] = s["st_value"]
    return out


def patch_list(sym):
    """(address, expected stock word, new word, description)"""
    return [
        (0x201A51CC, 0xEBFD0DDA, bl(0x201A51CC, sym["fx_dlc_filter"]),
         "DLC builder: bl MDrvDecSclVipSetDlcConfig -> bl fx_dlc_filter"),
        (0x201A5A00, 0xEAFD0D4E, b(0x201A5A00, sym["fx_matrix_filter"]),
         "saturation setter: tail call b 0x200E8F40 -> b fx_matrix_filter"),
        (0x2006845C, 0xEBFFFF2E, bl(0x2006845C, sym["fx_sd_mounted"]),
         "SD-mount handler: final bl 0x2006811C -> bl fx_sd_mounted"),
        (0x20022F40, 0xEB00E141, MOV_R0_R4,
         "bitrate getter case 6: bl menu_get -> mov r0, r4"),
        (0x20022F44, 0xE5D0300D, bl(0x20022F44, sym["fx_bitrate"]),
         "bitrate getter case 6: ldrb r3,[r0,#0xd] -> bl fx_bitrate"),
        (0x20022F48, 0xE3530000, MOV_R4_R0,
         "bitrate getter case 6: cmp r3,#0 -> mov r4, r0"),
        (0x20022F4C, 0x1A000038, b(0x20022F4C, 0x20023034),
         "bitrate getter case 6: bne exit -> b exit (old ceiling block now dead)"),
    ]


def make_payload():
    subprocess.check_call(["make", "-s", "-C", os.path.join(ROOT, "payload")])
    with open(os.path.join(ROOT, "build", "payload.bin"), "rb") as f:
        payload = f.read()
    return payload, read_syms(os.path.join(ROOT, "build", "payload.elf"))


def build(base_blob, payload, sym):
    info, nor = ppfw.parse(base_blob)
    if not info["md5_ok"]:
        raise SystemExit("base image digest is wrong: not an intact vendor file")
    if not info["known"]:
        raise SystemExit(f"base image {info['sha256']} is not a supported stock build")
    nor = bytearray(nor)

    hdr = list(struct.unpack_from("<8I", nor, APP_HDR))
    if (hdr[3], hdr[4] * 0x1000, hdr[5]) != (STOCK_APP_NBLK, APP_NOR, STOCK_APP_SIZE):
        raise SystemExit(f"unexpected APP header {hdr}")

    def nor_off(addr):
        return APP_NOR + (addr - APP_BASE)

    # payload placement
    pbase = sym["op_header"]
    pend = sym["__payload_end"]
    if payload[:4] != b"OPLY":
        raise SystemExit("payload does not start with the OPLY header")
    if not (CAVE_START <= pbase and pbase + len(payload) <= pend <= CAVE_END):
        raise SystemExit(f"payload {pbase:#x}..{pend:#x} is outside the cave")
    cave = nor[nor_off(CAVE_START):nor_off(CAVE_END)]
    if any(cave):
        raise SystemExit("cave region in the base image is not empty")
    image = payload.ljust(pend - pbase, b"\0")
    nor[nor_off(pbase):nor_off(pbase) + len(image)] = image

    # instruction patches
    applied = []
    for addr, old, new, desc in patch_list(sym):
        o = nor_off(addr)
        cur = struct.unpack_from("<I", nor, o)[0]
        if cur != old:
            raise SystemExit(f"{addr:#x}: expected {old:#010x}, found {cur:#010x}")
        struct.pack_into("<I", nor, o, new)
        applied.append({"addr": f"{addr:#x}", "old": f"{old:#010x}", "new": f"{new:#010x}", "what": desc})

    # stage header: IPL loads (nblk - 1) << 12 bytes
    new_size = pend - APP_BASE
    nblk = (new_size + 0xFFF) // 0x1000 + 1
    if APP_BASE + (nblk - 1) * 0x1000 > CAVE_END:
        raise SystemExit("IPL load would overrun stock BSS")
    if APP_NOR + (nblk - 1) * 0x1000 > FIRST_PART:
        raise SystemExit("application would overlap the first FAT partition")
    hdr[3], hdr[5] = nblk, new_size
    struct.pack_into("<8I", nor, APP_HDR, *hdr)

    blob = ppfw.wrap(bytes(nor))
    info2, _ = ppfw.parse(blob)
    assert info2["md5_ok"] and len(blob) == len(base_blob)
    manifest = {
        "base_sha256": info["sha256"], "base": info["known"],
        "output_sha256": hashlib.sha256(blob).hexdigest(),
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "payload_range": f"{pbase:#x}..{pend:#x} ({pend - pbase} bytes incl. zeroed data)",
        "app_header": {"nblk": f"{STOCK_APP_NBLK:#x} -> {nblk:#x}",
                       "size": f"{STOCK_APP_SIZE:#x} -> {new_size:#x}"},
        "symbols": {k: f"{v:#x}" for k, v in sorted(sym.items())
                    if k.startswith("fx_") or k in ("op_header", "__payload_end")},
        "patches": applied,
    }
    return blob, manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="stock powerplay.bin (from powerplayv2_0032_01.zip)")
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "powerplay.bin"))
    a = ap.parse_args()
    payload, sym = make_payload()
    with open(a.base, "rb") as f:
        base = f.read()
    blob, manifest = build(base, payload, sym)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(blob)
    with open(os.path.splitext(a.out)[0] + ".manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
