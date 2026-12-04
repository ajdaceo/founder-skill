#!/usr/bin/env python3
"""Emulated tests: stock and OpenPlay application images run side by side in Unicorn.

The stock powerplay.bin is not part of this repository. Point PP_STOCK_BIN at your
own copy (see docs/INSTALL.md). Without it, these tests are skipped.

What is checked:
  * Image: the only differences from stock are the 3 patched words, 2 header
    fields, the payload in the cave, and the digest. The IPL's load length covers
    the payload and stays below BSS.
  * Pass-through: with no LOOKS.TXT, the DLC struct, colour matrix and every
    bitrate the firmware computes are identical to stock, and nothing is
    written to the card.
  * Looks: after an SD mount with LOOKS.TXT, the firmware's own PQ code produces
    the curve and matrix predicted by the host build of looks.c, including
    extreme custom curves.
  * Safety: a pending powerplay.bin or NOFX.TXT disables everything. The log is
    written only with LOOKS.TXT and a card reported mounted. Malformed files do
    not crash. Stack use stays small.

Set PP_OPENPLAY_BIN to test a prebuilt OpenPlay powerplay.bin (the release file
itself) instead of a fresh build.
"""
import os
import random
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
import build  # noqa: E402
import hostlib  # noqa: E402
import ppfw  # noqa: E402
from emu import Emu  # noqa: E402

STOCK = os.environ.get("PP_STOCK_BIN", "")
RELEASE = os.environ.get("PP_OPENPLAY_BIN", "")

DLC_SET = 0x200E893C
MTX_SET = 0x200E8F40
DLC_BRIGHT, DLC_CONTRAST, SAT_SET = 0x201A5890, 0x201A57DC, 0x201A595C
BR_GET = 0x20022D08
REC_INIT = 0x201F1DE4
MENU_GET = 0x2005B44C
CFG_PARAMS = 0x2035D0D8
SD_TAIL = 0x2006811C
FS_OPEN, FS_READ, FS_WRITE, FS_CLOSE, PRINTF = 0x20012D58, 0x20012AEC, 0x20012B04, 0x20012AE8, 0x201ACF90
SD_MOUNTED_HOOK = 0x2006845C
MTX_GLOBAL = 0x204CD034      # s16[9] the saturation setter fills (literal at 0x201A5A08)
DLC_DEFINED = 0xEB           # FUN_201a5090 initialises struct bytes 0x00..0xEA
SD_STATUS = 0x20459072       # mount status byte; 1/2 = mounted


class FakeFS:
    def __init__(self, emu, files):
        self.e, self.files, self.handles, self.log = emu, dict(files), {}, []
        emu.stub(FS_OPEN, self.open)
        emu.stub(FS_READ, self.read)
        emu.stub(FS_WRITE, self.write)
        emu.stub(FS_CLOSE, self.close)

    def open(self, e):
        name = e.read(e.arg(0), e.arg(1)).decode()
        mode = e.read(e.arg(2), e.arg(3)).decode()
        self.log.append(("open", name, mode))
        key = name.upper()
        if mode == "rb":
            if key not in self.files:
                return 1
            self.handles[len(self.handles) + 1] = [key, 0]
        else:
            self.files[key] = b""
            self.handles[len(self.handles) + 1] = [key, 0]
        e.write(e.arg(4), struct.pack("<I", len(self.handles)))
        return 0

    def read(self, e):
        h, buf, n, got = e.arg(0), e.arg(1), e.arg(2), e.arg(3)
        key, pos = self.handles[h]
        data = self.files[key][pos:pos + n]
        e.write(buf, data)
        e.write(got, struct.pack("<I", len(data)))
        self.handles[h][1] += len(data)
        self.log.append(("read", key, len(data)))
        return 0

    def write(self, e):
        h, buf, n, put = e.arg(0), e.arg(1), e.arg(2), e.arg(3)
        key = self.handles[h][0]
        self.files[key] += e.read(buf, n)
        e.write(put, struct.pack("<I", n))
        self.log.append(("write", key, n))
        return 0

    def close(self, e):
        return 0


class Rig:
    """One emulated application image with the VIP drivers stubbed out to record calls."""

    def __init__(self, app):
        self.e = Emu(app)
        self.dlc, self.mtx, self.tail, self.prints = [], [], 0, []
        # bytes 0xEB..0xEF of the struct are uninitialised stack padding, so they are not compared
        self.e.stub(DLC_SET, lambda e: self.dlc.append(e.read(e.arg(0), DLC_DEFINED)) or 1)
        self.e.stub(MTX_SET, lambda e: self.mtx.append(list(struct.unpack("<9h", e.read(e.arg(0), 18)))) or 0)
        self.e.stub(SD_TAIL, self._tail)
        self.e.stub(PRINTF, lambda e: self.prints.append(e.cstr(e.arg(0))) or 0)
        self.e.stub(0x201F49D0, lambda e: 0)        # hardware query inside REC_INIT
        self.e.call(REC_INIT)
        self.menu = self.e.call(MENU_GET)

    def _tail(self, e):
        self.tail += 1
        return 0

    def brightness(self, v):
        self.e.call(DLC_BRIGHT, v)
        return self.dlc[-1]

    def contrast(self, v):
        self.e.call(DLC_CONTRAST, v)
        return self.dlc[-1]

    def saturation(self, v):
        self.e.call(SAT_SET, v)
        return self.mtx[-1]

    def bitrate(self, stream, mode, res, q, flag):
        e = self.e
        e.write(self.menu + 0xD, bytes([flag]))
        e.write(CFG_PARAMS + stream * 0x30 + 0x14, struct.pack("<I", mode))
        e.write(CFG_PARAMS + stream * 0x30 + 0x2C, struct.pack("<I", q))
        e.write(CFG_PARAMS + (stream + 1) * 0x30 + 4, struct.pack("<I", res))
        out = 0x206F8000
        e.write(out, b"\xEE" * 4)
        ok = e.call(BR_GET, stream, 6, out)
        return ok, e.r32(out)

    def mount(self, files, status=1):
        self.e.write(SD_STATUS, bytes([status]))
        fs = FakeFS(self.e, files)
        self.e.call(SD_MOUNTED_HOOK, until=SD_MOUNTED_HOOK + 4)   # just the hooked `bl`
        return fs


def writes(fs):
    return [op[1].upper() for op in fs.log if op[0] == "open" and op[2] != "rb"]


def app_bytes(blob):
    info, nor = ppfw.parse(blob)
    st = info["stages"][1]
    return nor[st["start"]:st["start"] + st["size"]], info, nor


@unittest.skipUnless(os.path.isfile(STOCK), "set PP_STOCK_BIN to the stock powerplay.bin")
class Emulated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(STOCK, "rb") as f:
            cls.stock_blob = f.read()
        payload, sym = build.make_payload()
        cls.sym = sym
        cls.blob, cls.manifest = build.build(cls.stock_blob, payload, sym)
        if RELEASE:
            with open(RELEASE, "rb") as f:
                release = f.read()
            # the release must be exactly what this source tree builds
            assert release == cls.blob, "PP_OPENPLAY_BIN differs from a fresh build of this tree"
            cls.blob = release
        cls.stock_app, _, cls.stock_nor = app_bytes(cls.stock_blob)
        cls.app, cls.info, cls.nor = app_bytes(cls.blob)
        cls.lib = hostlib.load()

    def rigs(self):
        return Rig(self.stock_app), Rig(self.app)

    # --- image -----------------------------------------------------------
    def test_image_diff_is_exactly_the_patch(self):
        a, b = self.stock_nor, self.nor
        self.assertEqual(len(a), len(b))
        allowed = set()
        for p in self.manifest["patches"]:
            o = build.APP_NOR + int(p["addr"], 16) - build.APP_BASE
            allowed |= set(range(o, o + 4))
        allowed |= set(range(build.APP_HDR + 12, build.APP_HDR + 16))      # nblk
        allowed |= set(range(build.APP_HDR + 20, build.APP_HDR + 24))      # size
        cave = (build.APP_NOR + build.CAVE_START - build.APP_BASE, build.APP_NOR + build.CAVE_END - build.APP_BASE)
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        stray = [i for i in diff if i not in allowed and not (cave[0] <= i < cave[1])]
        self.assertEqual(stray, [], f"unexpected changes at {[hex(i) for i in stray[:8]]}")

    def test_ipl_load_covers_payload(self):
        hdr = struct.unpack_from("<8I", self.nor, build.APP_HDR)
        loaded = (hdr[3] - 1) << hdr[2]
        end = int(self.manifest["symbols"]["__payload_end"], 16)
        self.assertGreaterEqual(build.APP_BASE + loaded, end)
        self.assertLessEqual(build.APP_BASE + loaded, build.CAVE_END)
        self.assertEqual(self.nor[build.APP_NOR + int(self.manifest["symbols"]["op_header"], 16)
                                  - build.APP_BASE:][:4], b"OPLY")

    def test_rejects_modified_base(self):
        bad = bytearray(self.stock_blob)
        bad[0x100000] ^= 1
        bad = ppfw.wrap(bytes(bad[0x20:]))
        with self.assertRaises(SystemExit):
            build.build(bad, *build.make_payload())

    # --- pass-through ------------------------------------------------------
    def test_passthrough_dlc_and_matrix(self):
        s, p = self.rigs()
        for v in (0, 1, 25, 49, 50, 51, 75, 99, 100):
            self.assertEqual(s.brightness(v), p.brightness(v), f"brightness {v}")
            self.assertEqual(s.contrast(v), p.contrast(v), f"contrast {v}")
            self.assertEqual(s.saturation(v), p.saturation(v), f"saturation {v}")

    def test_passthrough_bitrate(self):
        s, p = self.rigs()
        seen = set()
        for stream in (0, 1, 2):
            for mode in (0, 7, 8):
                for res in range(6):
                    for q in range(3):
                        for flag in (0, 1):
                            a = s.bitrate(stream, mode, res, q, flag)
                            self.assertEqual(a, p.bitrate(stream, mode, res, q, flag),
                                             (stream, mode, res, q, flag))
                            seen.add(a[1])
        self.assertIn(8000000, seen)      # the stock ceiling is exercised

    def test_mount_without_files_is_stock(self):
        s, p = self.rigs()
        p.brightness(50)
        p.saturation(50)
        n_dlc, n_mtx = len(p.dlc), len(p.mtx)
        fs = p.mount({})
        self.assertEqual(p.tail, 1)
        self.assertEqual((len(p.dlc), len(p.mtx)), (n_dlc, n_mtx), "no re-apply without a look")
        self.assertEqual(writes(fs), [], "nothing written without LOOKS.TXT")
        self.assertEqual(s.brightness(70), p.brightness(70))
        self.assertLess(0x206F0000 - p.e.min_sp, 1024, "stack use")

    # --- looks -------------------------------------------------------------
    def expect(self, text, name):
        c = hostlib.parse(self.lib, text)
        names = [c.looks[i].name.decode() for i in range(c.nlooks)]
        return c, c.looks[names.index(name)]

    def test_look_applied_and_reapplied(self):
        with open(os.path.join(ROOT, "sdcard", "LOOKS.TXT"), "rb") as f:
            text = f.read()
        _, cinema = self.expect(text, "cinema")
        s, p = self.rigs()
        stock_dlc, stock_mtx = s.brightness(60), s.saturation(50)
        p.brightness(60)
        p.saturation(50)
        fs = p.mount({"SD:\\LOOKS.TXT": text})
        want_dlc = hostlib.apply_dlc(self.lib, cinema, stock_dlc)
        want_mtx = hostlib.apply_matrix(self.lib, cinema, stock_mtx)
        self.assertNotEqual(want_dlc, stock_dlc)
        self.assertEqual(p.dlc[-1], want_dlc, "re-applied curve")
        self.assertEqual(p.mtx[-1], want_mtx, "re-applied matrix")
        self.assertEqual(list(struct.unpack("<9h", p.e.read(MTX_GLOBAL, 18))), stock_mtx,
                         "firmware global untouched")
        # later settings changes go through the look too
        self.assertEqual(p.brightness(30), hostlib.apply_dlc(self.lib, cinema, s.brightness(30)))
        self.assertEqual(p.saturation(80), hostlib.apply_matrix(self.lib, cinema, s.saturation(80)))
        log = fs.files["SD:\\OPENPLAY.LOG"]
        self.assertIn(b"active=cinema", log)
        self.assertIn(b"warnings=0", log)
        self.assertTrue(any(b"look=" in x or b"OpenPlay" in x for x in p.prints))
        self.assertLess(0x206F0000 - p.e.min_sp, 1024, "stack use")

    def test_every_example_look(self):
        with open(os.path.join(ROOT, "sdcard", "LOOKS.TXT"), "rb") as f:
            text = f.read()
        c = hostlib.parse(self.lib, text)
        s, p = self.rigs()
        stock_dlc, stock_mtx = s.brightness(50), s.saturation(50)
        p.brightness(50)
        p.saturation(50)
        for i in range(c.nlooks):
            name = c.looks[i].name.decode()
            body = text.replace(b"active = cinema", b"active = " + name.encode())
            p.mount({"SD:\\LOOKS.TXT": body})
            self.assertEqual(p.dlc[-1], hostlib.apply_dlc(self.lib, c.looks[i], stock_dlc), name)
            self.assertEqual(p.mtx[-1], hostlib.apply_matrix(self.lib, c.looks[i], stock_mtx), name)

    def test_switch_back_to_stock(self):
        s, p = self.rigs()
        stock_dlc = s.brightness(50)
        p.brightness(50)
        p.mount({"SD:\\LOOKS.TXT": b"[noir]\nsaturation=0\ncontrast=50\n"})
        self.assertNotEqual(p.dlc[-1], stock_dlc)
        p.mount({"SD:\\LOOKS.TXT": b"[noir]\ncontrast=50\n", "SD:\\NOFX.TXT": b""})
        self.assertEqual(p.dlc[-1], stock_dlc, "NOFX.TXT restores stock")
        p.mount({"SD:\\LOOKS.TXT": b"active=none\n[noir]\ncontrast=50\n"})
        self.assertEqual(p.dlc[-1], stock_dlc)

    def test_update_pending_does_nothing(self):
        _, p = self.rigs()
        p.brightness(50)
        n = len(p.dlc)
        fs = p.mount({"SD:\\POWERPLAY.BIN": b"x", "SD:\\LOOKS.TXT": b"[a]\ninvert=1\n"})
        self.assertEqual(p.tail, 1)
        self.assertEqual(len(p.dlc), n)
        self.assertFalse(any(op[0] in ("read", "write") for op in fs.log), fs.log)

    def test_log_only_when_opted_in_and_mounted(self):
        _, p = self.rigs()
        looks = b"active=a\n[a]\nsaturation=50\n"
        self.assertEqual(writes(p.mount({"SD:\\NOFX.TXT": b"", "SD:\\LOOKS.TXT": looks})), [])
        self.assertEqual(writes(p.mount({"SD:\\LOOKS.TXT": b"[system]\nlog=0\n" + looks})), [])
        for status in (0, 3, 255):
            self.assertEqual(writes(p.mount({"SD:\\LOOKS.TXT": looks}, status=status)), [], status)
        for status in (1, 2):
            self.assertEqual(writes(p.mount({"SD:\\LOOKS.TXT": looks}, status=status)), ["SD:\\OPENPLAY.LOG"])
        self.assertEqual(p.tail, 7)

    def test_extreme_curves_through_firmware(self):
        # regression for the v0.1.0 32-bit overflow in curve_lookup (found by the audit)
        s, p = self.rigs()
        stock_dlc = s.brightness(50)
        p.brightness(50)
        for curve in ("0:0,255:255", "128:255", "64:0,192:255", "0:0,1:255", "254:0,255:255",
                      "0:255,255:0", "0:0,10:250,20:5,255:255"):
            text = ("[x]\ncurve=" + curve + "\n").encode()
            c = hostlib.parse(self.lib, text)
            p.mount({"SD:\\LOOKS.TXT": text})
            if c.looks[0].ncurve:
                want = hostlib.apply_dlc(self.lib, c.looks[0], stock_dlc)
                self.assertEqual(p.dlc[-1], want, curve)
                self.assertTrue(all(0 <= self.lib.look_eval(c.looks[0], v) <= 1023 for v in range(1024)), curve)

    def test_garbage_files_do_not_crash(self):
        _, p = self.rigs()
        p.brightness(50)
        p.saturation(50)
        rnd = random.Random(5)
        for i in range(12):
            n = rnd.choice([0, 1, 100, 4095, 4096, 9000])
            blob = bytes(rnd.randrange(256) for _ in range(n))
            if i % 3 == 0:
                blob = b"[x]\ncurve=" + blob
            p.mount({"SD:\\LOOKS.TXT": blob})
        self.assertEqual(p.tail, 12)
        self.assertLess(0x206F0000 - p.e.min_sp, 1024, "stack use")


if __name__ == "__main__":
    unittest.main(verbosity=2)
