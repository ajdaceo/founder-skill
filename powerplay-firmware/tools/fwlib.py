"""Helpers for static analysis of the PowerPlay (white) application image."""
import struct
BASE = 0x20008000

class App:
    def __init__(self, path):
        self.a = open(path, 'rb').read()
    def w(self, addr):
        return struct.unpack_from('<I', self.a, addr - BASE)[0]
    def s(self, addr, n=80):
        o = addr - BASE
        if not (0 <= o < len(self.a)): return None
        e = self.a.find(b'\0', o)
        return self.a[o:min(e, o + n)]
    def bl_callers(self, target):
        """ARM-mode BL/B(cond) callers of target."""
        out = []
        a = self.a
        for o in range(0, len(a), 4):
            w = struct.unpack_from('<I', a, o)[0]
            if (w >> 25) & 7 == 5 and (w >> 28) != 0xf:
                off = w & 0xffffff
                if off & 0x800000: off -= 0x1000000
                if BASE + o + 8 + off * 4 == target:
                    out.append(BASE + o)
        return out
    def func_start(self, addr, limit=0x4000):
        """Walk back to nearest 'push {..., lr}' (stmdb sp!, {...lr})."""
        a = self.a
        o = addr - BASE
        while o > 0 and limit > 0:
            w = struct.unpack_from('<I', a, o)[0]
            if (w & 0xffff4000) == 0xe92d4000:
                return BASE + o
            o -= 4; limit -= 4
        return None

def func_strings(app, start, maxlen=0x2000):
    """Strings loaded via ARM 'ldr rX,[pc,#imm]' between start and the function's final pop {...pc}."""
    out = []
    o = start - BASE
    end = o + maxlen
    while o < end:
        w = struct.unpack_from('<I', app.a, o)[0]
        if (w & 0x0f7f0000) == 0x051f0000:
            imm = w & 0xfff
            t = o + 8 + (imm if (w >> 23) & 1 else -imm)
            if 0 <= t < len(app.a) - 4:
                v = struct.unpack_from('<I', app.a, t)[0]
                s = app.s(v)
                if s and len(s) >= 3 and all(32 <= c < 127 or c in (9, 10, 13, 27) for c in s):
                    out.append((BASE + o, s))
        # stop at pop {..pc} that is unconditional, after first insn
        if (w & 0xffff8000) == 0xe8bd8000 and o > start - BASE:
            # keep scanning a little: literal pools follow, functions may have multiple returns
            pass
        o += 4
    return out
