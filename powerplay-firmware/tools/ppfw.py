#!/usr/bin/env python3
"""ppfw - ImmersionRC PowerPlay (white, MStar/AIT RTK platform) firmware tool.

Container format (reverse-engineered from stock v2.0032.0001, see docs/FIRMWARE_FORMAT.md):

    0x00  "AITS"                 tag checked by the on-device updater
    0x04  u32 = 1                container version
    0x08  8 x 0x00
    0x10  16-byte MD5            MD5(b"VDRAC999" + nor_image)
    0x20  nor_image              raw SPI-NOR image, written from flash offset 0

Commands:
    info    <powerplay.bin>                 print structure and verify digest
    unpack  <powerplay.bin> <outdir>        split into nor.bin / ipl.bin / app.bin / FAT partitions
    pack    <nor.bin> <powerplay.bin>       wrap a NOR image into an installable update file
    verify  <powerplay.bin>                 exit 0 only if the digest and structure are valid
"""
import hashlib
import os
import struct
import sys

TAG = b"AITS"
SALT = b"VDRAC999"
HDR = 0x20
APP_BASE = 0x20008000
NOR_SIZE = 0x800000

# Known stock images. Only these are accepted as patch bases.
KNOWN = {
    "efea521a9413a7db880700b5e6173b7d390c046be023580fdceeccae04475c54":
        "ImmersionRC stock 0002.0032.0001 (powerplayv2_0032_01.zip, 2019-09-10)",
}


def digest(nor):
    return hashlib.md5(SALT + nor).digest()


def wrap(nor):
    if len(nor) > NOR_SIZE:
        raise ValueError(f"NOR image too large: {len(nor):#x} > {NOR_SIZE:#x}")
    return TAG + struct.pack("<I", 1) + b"\0" * 8 + digest(nor) + nor


def parse(blob):
    """Return dict describing the image; raises ValueError on any inconsistency."""
    if len(blob) < 0x10000 or blob[:4] != TAG:
        raise ValueError("not a PowerPlay update file (missing AITS tag)")
    ver = struct.unpack_from("<I", blob, 4)[0]
    nor = blob[HDR:]
    want = blob[0x10:0x20]
    got = digest(nor)
    info = {"container_version": ver, "md5_ok": want == got,
            "md5_stored": want.hex(), "md5_calc": got.hex(),
            "nor_len": len(nor), "sha256": hashlib.sha256(blob).hexdigest()}
    info["known"] = KNOWN.get(info["sha256"])
    if nor[:4] != b"MCR5":
        raise ValueError("NOR image does not start with MCR5 directory")
    # partition table inside NOR at 0xC0: 16-byte entries (start_sect, nsect, type, nsect)
    parts = []
    for i in range(16):
        s, n, t, n2 = struct.unpack_from("<4I", nor, 0xC0 + 16 * i)
        if s == 0 and n == 0:
            break
        parts.append({"idx": i, "off": s * 512, "len": n * 512, "type": t})
    info["partitions"] = parts
    # boot stage headers ("MCR5" at 0x1000 and 0xC000), field[4]=start block(4K), field[5]=byte size
    stages = []
    for hoff in (0x1000, 0xC000):
        if nor[hoff:hoff + 4] != b"MCR5":
            raise ValueError(f"missing MCR5 stage header at {hoff:#x}")
        f = struct.unpack_from("<8I", nor, hoff)
        stages.append({"hdr": hoff, "nblk": f[3], "start": f[4] * 0x1000, "size": f[5]})
    info["stages"] = stages
    return info, nor


def cmd_info(path):
    blob = open(path, "rb").read()
    info, nor = parse(blob)
    print(f"file      : {path} ({len(blob):#x} bytes)")
    print(f"sha256    : {info['sha256']}")
    print(f"known base: {info['known'] or 'NO (modified or unknown build)'}")
    print(f"digest    : {'OK' if info['md5_ok'] else 'BAD'} stored={info['md5_stored']} calc={info['md5_calc']}")
    for st, name in zip(info["stages"], ("IPL", "APP")):
        print(f"{name:9} : NOR {st['start']:#08x}+{st['size']:#x} ({st['nblk']} x 4K blocks)")
    for p in info["partitions"]:
        print(f"part {p['idx']}    : NOR {p['off']:#08x}+{p['len']:#x} type={p['type']}")
    return 0 if info["md5_ok"] else 1


def cmd_unpack(path, out):
    blob = open(path, "rb").read()
    info, nor = parse(blob)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "nor.bin"), "wb").write(nor)
    ipl, app = info["stages"]
    open(os.path.join(out, "ipl.bin"), "wb").write(nor[ipl["start"]: ipl["start"] + ipl["size"]])
    open(os.path.join(out, "app.bin"), "wb").write(nor[app["start"]: app["start"] + app["size"]])
    for p in info["partitions"]:
        img = nor[p["off"]:p["off"] + p["len"]]
        open(os.path.join(out, f"part{p['idx']}.img"), "wb").write(img.ljust(p["len"], b"\0"))
    print(f"unpacked to {out} (app loads at {APP_BASE:#x})")
    return 0


def cmd_pack(nor_path, out):
    nor = open(nor_path, "rb").read()
    blob = wrap(nor)
    parse(blob)  # structural self-check
    open(out, "wb").write(blob)
    print(f"wrote {out}: {len(blob):#x} bytes, md5 {blob[0x10:0x20].hex()}")
    return 0


def cmd_verify(path):
    try:
        info, _ = parse(open(path, "rb").read())
    except ValueError as e:
        print(f"INVALID: {e}")
        return 2
    print("VALID" if info["md5_ok"] else "INVALID: digest mismatch")
    return 0 if info["md5_ok"] else 1


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "info":
        return cmd_info(argv[2])
    if cmd == "unpack" and len(argv) == 4:
        return cmd_unpack(argv[2], argv[3])
    if cmd == "pack" and len(argv) == 4:
        return cmd_pack(argv[2], argv[3])
    if cmd == "verify":
        return cmd_verify(argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
