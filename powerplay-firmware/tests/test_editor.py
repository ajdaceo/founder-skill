#!/usr/bin/env python3
"""The Looks Editor's JavaScript engine (editor/looks-core.js) must agree exactly with
payload/looks.c: same curve for every input, and LOOKS.TXT files it writes must parse
in the firmware parser with no warnings and the same values. Needs Node.js."""
import ctypes
import json
import os
import random
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import hostlib  # noqa: E402

LIB = hostlib.load()
CORE = os.path.join(ROOT, "editor", "looks-core.js")
NODE = shutil.which("node")
KEYS = ["saturation", "chroma_a", "chroma_b", "exposure", "black", "white", "gamma", "contrast",
        "out_black", "out_white", "posterize", "solarize", "invert"]
RANGES = {"saturation": (0, 200), "chroma_a": (0, 200), "chroma_b": (0, 200), "exposure": (-300, 300),
          "black": (0, 254), "white": (1, 255), "gamma": (20, 500), "contrast": (-100, 100),
          "out_black": (0, 255), "out_white": (0, 255), "posterize": (0, 32), "solarize": (0, 255), "invert": (0, 1)}


def node(script, payload):
    out = subprocess.run([NODE, "-e", script, CORE], input=json.dumps(payload), capture_output=True,
                         text=True, check=True)
    return json.loads(out.stdout)


EVAL_JS = """
const L = require(process.argv[1]); let s = '';
process.stdin.on('data', d => s += d).on('end', () => {
  const looks = JSON.parse(s);
  const res = looks.map(p => { const l = Object.assign(L.newLook('x'), p);
    const ys = []; for (let v = 0; v < 1024; v++) ys.push(L.evalLook(l, v)); return ys; });
  process.stdout.write(JSON.stringify(res));
});"""

WRITE_JS = """
const L = require(process.argv[1]); let s = '';
process.stdin.on('data', d => s += d).on('end', () => {
  const cfg = JSON.parse(s);
  cfg.looks = cfg.looks.map(p => Object.assign(L.newLook(p.name), p));
  const text = L.serialize(cfg); const back = L.parse(text);
  process.stdout.write(JSON.stringify({text, warnings: back.warnings, active: L.activeIndex(back)}));
});"""


def random_look(rnd, i):
    p = {"name": f"l{i}"}
    for k in rnd.sample(KEYS, rnd.randint(1, 6)):
        lo, hi = RANGES[k]
        p[k] = rnd.randint(lo, hi)
    if p.get("white", 255) <= p.get("black", 0):
        p.pop("white", None); p.pop("black", None)
    if rnd.random() < 0.3:
        xs = sorted(rnd.sample(range(256), rnd.randint(1, 8)))
        p["curve"] = [[x, rnd.randint(0, 255)] for x in xs]
    return p


@unittest.skipUnless(NODE, "node not installed")
class EditorParity(unittest.TestCase):
    def test_curves_identical(self):
        rnd = random.Random(42)
        looks = [random_look(rnd, i) for i in range(300)]
        with open(os.path.join(ROOT, "sdcard", "LOOKS.TXT"), "rb") as f:
            c = hostlib.parse(LIB, f.read())
        examples = []
        for i in range(c.nlooks):
            lk = c.looks[i]
            p = {k: getattr(lk, k) for k in KEYS}
            p["curve"] = [[lk.cx[j], lk.cy[j]] for j in range(lk.ncurve)]
            examples.append(p)
        js = node(EVAL_JS, looks + examples)
        for p, ys in zip(looks + examples, js):
            lk = hostlib.look(LIB, **{k: v for k, v in p.items() if k not in ("name",)})
            want = [LIB.look_eval(ctypes.byref(lk), v) for v in range(1024)]
            self.assertEqual(ys, want, p)

    def test_written_files_parse_in_firmware(self):
        rnd = random.Random(7)
        for trial in range(20):
            looks = [random_look(rnd, i) for i in range(rnd.randint(1, 12))]
            cfg = {"looks": looks, "active": looks[rnd.randrange(len(looks))]["name"],
                   "bitrate_pct": rnd.randint(50, 300), "bitrate_max_kbps": rnd.choice([0, 12000, 24000]), "log": 1}
            r = node(WRITE_JS, cfg)
            self.assertEqual(r["warnings"], [])
            c = hostlib.parse(LIB, r["text"].encode())
            self.assertEqual((c.warnings, c.nlooks, c.active), (0, len(looks), r["active"]), r["text"])
            self.assertEqual((c.bitrate_pct, c.bitrate_max_kbps), (cfg["bitrate_pct"], cfg["bitrate_max_kbps"]))
            for i, p in enumerate(looks):
                lk = c.looks[i]
                for k in KEYS:
                    self.assertEqual(getattr(lk, k), p.get(k, {"saturation": 100, "chroma_a": 100, "chroma_b": 100,
                                     "white": 255, "gamma": 100, "out_white": 255}.get(k, 0)), (k, p))
                self.assertEqual([[lk.cx[j], lk.cy[j]] for j in range(lk.ncurve)], p.get("curve", []))


if __name__ == "__main__":
    unittest.main(verbosity=2)
