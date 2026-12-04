#!/usr/bin/env python3
"""ppfw container round trip: unpack -> pack reproduces the stock file byte for byte,
and a corrupted file is rejected."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ppfw  # noqa: E402

STOCK = os.environ.get("PP_STOCK_BIN", "")


@unittest.skipUnless(os.path.isfile(STOCK), "set PP_STOCK_BIN to the stock powerplay.bin")
class RoundTrip(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "ppfw.py"), "unpack", STOCK, d],
                                  stdout=subprocess.DEVNULL)
            out = os.path.join(d, "re.bin")
            subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "ppfw.py"), "pack",
                                   os.path.join(d, "nor.bin"), out], stdout=subprocess.DEVNULL)
            with open(STOCK, "rb") as a, open(out, "rb") as b:
                self.assertEqual(a.read(), b.read())

    def test_known_and_corruption(self):
        with open(STOCK, "rb") as f:
            blob = bytearray(f.read())
        info, _ = ppfw.parse(bytes(blob))
        self.assertTrue(info["md5_ok"])
        self.assertIsNotNone(info["known"])
        blob[0x200000] ^= 0xFF
        info, _ = ppfw.parse(bytes(blob))
        self.assertFalse(info["md5_ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
