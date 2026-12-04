#!/usr/bin/env python3
"""Host unit tests for payload/looks.c: fixed-point maths, tone curves, the DLC
encoding, the colour matrix, the LOOKS.TXT parser and the bitrate rule."""
import ctypes
import math
import os
import random
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostlib  # noqa: E402

LIB = hostlib.load()
ROOT = hostlib.ROOT


def ref_eval(p, v):
    """Floating-point reference for look_eval (same stage order)."""
    x = v / 1023.0
    x = min(1.0, x * 2 ** (p.get("exposure", 0) / 100.0))
    b, w = p.get("black", 0) / 255.0, p.get("white", 255) / 255.0
    x = min(1.0, max(0.0, (x - b) / (w - b)))
    g = p.get("gamma", 100)
    if 0 < x < 1:
        x = x ** (100.0 / g)
    c = p.get("contrast", 0)
    x = min(1.0, max(0.0, x + (x * x * (3 - 2 * x) - x) * c / 100.0))
    ob, ow = p.get("out_black", 0) / 255.0, p.get("out_white", 255) / 255.0
    x = min(1.0, max(0.0, ob + x * (ow - ob)))
    return x * 1023.0


def stock_dlc_struct(vals=None, seed=None):
    """A 0xF0-byte DLC struct as FUN_201a5090 builds it, from 64 10-bit values."""
    if vals is None:
        vals = [16 * i for i in range(64)]
    cfg = bytearray(0xF0)
    rnd = random.Random(seed)
    for i in range(0xF0):
        cfg[i] = rnd.randrange(256) if seed is not None else 0
    for i, v in enumerate(vals):
        sh = (i & 3) * 2
        cfg[0x17 + i] = v >> 2
        cfg[0x57 + i] = (v & 3) << sh
    return bytes(cfg)


def decode_dlc(cfg):
    return [(cfg[0x17 + i] << 2) | ((cfg[0x57 + i] >> ((i & 3) * 2)) & 3) for i in range(64)]


class FixedPoint(unittest.TestCase):
    def test_log2(self):
        for v in [1, 2, 100, 1000, 30000, 32768, 65535, 65536]:
            got = LIB.fx_log2_q16(v) / 65536.0
            self.assertAlmostEqual(got, math.log2(v / 65536.0), delta=2e-4, msg=v)

    def test_exp2(self):
        for t in [-16.0, -5.5, -1.0, -0.3, 0.0, 0.25, 1.0, 1.5, 2.9]:
            got = LIB.fx_exp2_q16(int(t * 65536)) / 65536.0
            self.assertAlmostEqual(got, 2 ** t, delta=max(2e-4, 2 ** t * 1e-4), msg=t)


class Curves(unittest.TestCase):
    def test_identity_is_exact(self):
        lk = hostlib.look(LIB)
        for v in range(1024):
            self.assertEqual(LIB.look_eval(ctypes.byref(lk), v), v)

    def test_identity_dlc_untouched(self):
        lk = hostlib.look(LIB)
        for seed in range(20):
            cfg = stock_dlc_struct([random.Random(seed).randrange(1024) for _ in range(64)], seed)
            self.assertEqual(hostlib.apply_dlc(LIB, lk, cfg), cfg)

    def test_against_float_reference(self):
        cases = [dict(exposure=50), dict(exposure=-100), dict(black=20), dict(white=200),
                 dict(black=16, white=235), dict(gamma=130), dict(gamma=70), dict(contrast=40),
                 dict(contrast=-30), dict(out_black=30), dict(out_white=220),
                 dict(out_black=30, out_white=225, contrast=-20),
                 dict(exposure=30, black=10, gamma=120, contrast=25, out_black=8)]
        for p in cases:
            lk = hostlib.look(LIB, **p)
            worst = max(abs(LIB.look_eval(ctypes.byref(lk), v) - ref_eval(p, v)) for v in range(1024))
            self.assertLessEqual(worst, 1.5, msg=f"{p}: max error {worst:.2f} LSB")

    def test_monotonic(self):
        for p in [dict(contrast=100), dict(contrast=-100), dict(gamma=20), dict(gamma=500),
                  dict(exposure=300), dict(black=100, white=150), dict(curve=[(64, 30), (192, 230)])]:
            lk = hostlib.look(LIB, **p)
            ys = [LIB.look_eval(ctypes.byref(lk), v) for v in range(1024)]
            self.assertTrue(all(b >= a for a, b in zip(ys, ys[1:])), p)
            self.assertTrue(all(0 <= y <= 1023 for y in ys), p)

    def test_outputs_always_in_range(self):
        # regression: a steep curve segment overflowed a 32-bit product (gave 1801)
        rnd = random.Random(3)
        for _ in range(400):
            xs = sorted(rnd.sample(range(256), rnd.randint(1, 8)))
            kw = dict(curve=[(x, rnd.randint(0, 255)) for x in xs])
            if rnd.random() < 0.5: kw["solarize"] = rnd.randint(1, 255)
            if rnd.random() < 0.5: kw["contrast"] = rnd.randint(-100, 100)
            if rnd.random() < 0.3: kw["exposure"] = rnd.randint(-300, 300)
            lk = hostlib.look(LIB, **kw)
            for v in range(0, 1024, 3):
                self.assertTrue(0 <= LIB.look_eval(ctypes.byref(lk), v) <= 1023, kw)
        lk = hostlib.look(LIB, solarize=77, curve=[(30, 8), (191, 220)])
        self.assertTrue(all(0 <= LIB.look_eval(ctypes.byref(lk), v) <= 1023 for v in range(1024)))

    def test_curve_points(self):
        lk = hostlib.look(LIB, curve=[(128, 64)])
        self.assertEqual(LIB.look_eval(ctypes.byref(lk), 0), 0)
        self.assertEqual(LIB.look_eval(ctypes.byref(lk), 1023), 1023)
        self.assertAlmostEqual(LIB.look_eval(ctypes.byref(lk), 514), 64 * 1023 / 255, delta=2)

    def test_posterize(self):
        lk = hostlib.look(LIB, posterize=4)
        ys = {LIB.look_eval(ctypes.byref(lk), v) for v in range(1024)}
        self.assertEqual(ys, {0, 341, 682, 1023})

    def test_solarize_and_invert(self):
        lk = hostlib.look(LIB, solarize=128)
        self.assertEqual(LIB.look_eval(ctypes.byref(lk), 100), 100)
        self.assertEqual(LIB.look_eval(ctypes.byref(lk), 1023), 0)
        lk = hostlib.look(LIB, invert=1)
        for v in (0, 1, 500, 1023):
            self.assertEqual(LIB.look_eval(ctypes.byref(lk), v), 1023 - v)

    def test_dlc_encoding(self):
        lk = hostlib.look(LIB, invert=1)
        vals = [16 * i + (i % 4) for i in range(64)]
        cfg = stock_dlc_struct(vals, seed=7)
        out = hostlib.apply_dlc(LIB, lk, cfg)
        self.assertEqual(decode_dlc(out), [1023 - v for v in vals])
        # only the hi/lo curve bytes may change
        changed = {i for i in range(len(cfg)) if cfg[i] != out[i]}
        self.assertTrue(changed <= set(range(0x17, 0x97)))
        # low bytes carry exactly 2 bits at the firmware's shift
        for i in range(64):
            self.assertEqual(out[0x57 + i] & ~(3 << ((i & 3) * 2)) & 0xFF, 0)


class Matrix(unittest.TestCase):
    STOCK50 = [1634, 0, 0, 0, 0, 0, 0, 0, 2066]

    def test_identity(self):
        self.assertEqual(hostlib.apply_matrix(LIB, hostlib.look(LIB), self.STOCK50), self.STOCK50)

    def test_saturation(self):
        m = hostlib.apply_matrix(LIB, hostlib.look(LIB, saturation=50), self.STOCK50)
        self.assertEqual((m[0], m[8]), (817, 1033))
        m = hostlib.apply_matrix(LIB, hostlib.look(LIB, saturation=0), self.STOCK50)
        self.assertEqual((m[0], m[8]), (0, 0))
        m = hostlib.apply_matrix(LIB, hostlib.look(LIB, saturation=200), [3235, 0, 0, 0, 0, 0, 0, 0, 4090])
        self.assertEqual((m[0], m[8]), (4095, 4095))
        self.assertEqual(m[1:8], [0] * 7)

    def test_channels(self):
        m = hostlib.apply_matrix(LIB, hostlib.look(LIB, chroma_a=150, chroma_b=50), self.STOCK50)
        self.assertEqual((m[0], m[8]), (2451, 1033))


class Parser(unittest.TestCase):
    def test_example_file(self):
        with open(os.path.join(ROOT, "sdcard", "LOOKS.TXT"), "rb") as f:
            text = f.read()
        c = hostlib.parse(LIB, text)
        self.assertEqual(c.warnings, 0, f"first bad line {c.first_bad_line}")
        names = [c.looks[i].name.decode() for i in range(c.nlooks)]
        self.assertEqual(names[c.active], "cinema")
        self.assertIn("natural", names)
        nat = c.looks[names.index("natural")]
        self.assertTrue(LIB.look_is_identity(ctypes.byref(nat)))
        self.assertEqual((c.bitrate_pct, c.bitrate_max_kbps, c.log), (100, 0, 1))

    def test_windows_text(self):
        text = "﻿Active = Punch\r\n[PUNCH]\r\nSaturation = 140 ; comment\r\n"
        c = hostlib.parse(LIB, text.encode("utf-8"))
        self.assertEqual((c.nlooks, c.active, c.warnings), (1, 0, 0))
        self.assertEqual(c.looks[0].saturation, 140)

    def test_active_forms(self):
        base = "[a]\n[b]\n[c]\n"
        self.assertEqual(hostlib.parse(LIB, base).active, 0)
        self.assertEqual(hostlib.parse(LIB, "active=3\n" + base).active, 2)
        self.assertEqual(hostlib.parse(LIB, "active=b\n" + base).active, 1)
        self.assertEqual(hostlib.parse(LIB, "active=none\n" + base).active, -1)
        c = hostlib.parse(LIB, "active=zzz\n" + base)
        self.assertEqual((c.active, c.warnings), (-1, 1))
        c = hostlib.parse(LIB, "active=9\n" + base)
        self.assertEqual((c.active, c.warnings), (-1, 1))

    def test_clamps_and_warnings(self):
        c = hostlib.parse(LIB, "[x]\nsaturation=999\ngamma=1\nfoo=1\ncontrast=abc\n"
                               "[system]\nbitrate_pct=1000\nbitrate_max_kbps=99999\n")
        lk = c.looks[0]
        self.assertEqual((lk.saturation, lk.gamma, lk.contrast), (200, 20, 0))
        self.assertEqual((c.bitrate_pct, c.bitrate_max_kbps), (300, 24000))
        self.assertEqual((c.warnings, c.first_bad_line), (2, 4))

    def test_bad_levels_reset(self):
        c = hostlib.parse(LIB, "[x]\nblack=200\nwhite=100\n")
        self.assertEqual((c.looks[0].black, c.looks[0].white), (0, 255))
        self.assertEqual(c.warnings, 1)

    def test_curve(self):
        c = hostlib.parse(LIB, "[x]\ncurve = 0:10, 128:140 ,255:250\n[y]\ncurve=10:5,5:9\n")
        self.assertEqual(c.looks[0].ncurve, 3)
        self.assertEqual(list(c.looks[0].cy)[:3], [10, 140, 250])
        self.assertEqual((c.looks[1].ncurve, c.warnings), (0, 1))

    def test_limits(self):
        text = "".join(f"[look{i}]\n" for i in range(20))
        c = hostlib.parse(LIB, text)
        self.assertEqual(c.nlooks, 12)
        self.assertEqual(c.warnings, 8)
        c = hostlib.parse(LIB, "[" + "n" * 40 + "]\nsaturation=10\n")
        self.assertEqual(c.nlooks, 0)

    def test_empty_and_garbage(self):
        c = hostlib.parse(LIB, b"")
        self.assertEqual((c.nlooks, c.active, c.bitrate_pct, c.log), (0, -1, 100, 1))
        rnd = random.Random(1)
        for _ in range(3000):
            blob = bytes(rnd.randrange(256) for _ in range(rnd.randrange(0, 600)))
            if rnd.random() < 0.5:
                blob = b"[a]\nsaturation=" + blob + b"\n[system]\n" + blob
            c = hostlib.parse(LIB, blob)
            self.assertLessEqual(c.nlooks, 12)
            self.assertTrue(-1 <= c.active < max(1, c.nlooks))
            self.assertTrue(50 <= c.bitrate_pct <= 300)


class Bitrate(unittest.TestCase):
    def stock(self, br, flag):
        return 8000000 if (flag == 0 and br >= 8000000) else br

    def test_default_is_stock(self):
        c = hostlib.parse(LIB, "")
        for br in [0, 1920000, 3840000, 7680000, 8000000, 8000001, 12000000, 32000000]:
            for flag in (0, 1):
                self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), br, flag), self.stock(br, flag))

    def test_scaled(self):
        c = hostlib.parse(LIB, "[system]\nbitrate_pct=150\nbitrate_max_kbps=16000\n")
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 7680000, 0), 11520000)
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 12000000, 0), 16000000)
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 12000000, 1), 18000000)

    def test_hard_cap(self):
        c = hostlib.parse(LIB, "[system]\nbitrate_pct=300\nbitrate_max_kbps=24000\n")
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 32000000, 1), 24000000)
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 12000000, 0), 24000000)

    def test_ceiling_only(self):
        c = hostlib.parse(LIB, "[system]\nbitrate_max_kbps=12000\n")
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 12000000, 0), 12000000)
        self.assertEqual(LIB.cfg_bitrate(ctypes.byref(c), 7680000, 0), 7680000)


if __name__ == "__main__":
    unittest.main(verbosity=1)
