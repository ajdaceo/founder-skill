#!/usr/bin/env python3
"""Packaging checks: the no-firmware test kit, and the stock-v2 partition table the
Windows scripts embed (compared with the vendor file when PP_STOCK_BIN is set)."""
import os
import re
import sys
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
STOCK = os.environ.get("PP_STOCK_BIN", "")


class Package(unittest.TestCase):
    def test_test_kit_has_no_firmware(self):
        import make_package
        out = make_package.make_test_kit("x")
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            for n in names:
                data = z.read(n)
                self.assertFalse(n.lower().endswith(".bin"), n)
                self.assertNotIn(data[:4], (b"AITS", b"MCR5"), n)
                self.assertLess(len(data), 64 * 1024, n)
        self.assertTrue(any(n.endswith("OpenPlay-Test.cmd") for n in names))
        self.assertFalse(any("Helper" in n or "Firmware" in n for n in names), names)

    @unittest.skipUnless(os.path.isfile(STOCK), "set PP_STOCK_BIN to the stock powerplay.bin")
    def test_embedded_partition_table_matches_v2(self):
        with open(os.path.join(ROOT, "package", "Tools", "Common.ps1")) as f:
            want = re.search(r'\$V2PartitionTable = "([0-9a-f]+)"', f.read()).group(1)
        with open(STOCK, "rb") as f:
            blob = f.read()
        self.assertEqual(blob[0x20 + 0xC0:0x20 + 0x140].hex(), want)


if __name__ == "__main__":
    unittest.main(verbosity=1)
