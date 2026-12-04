"""Build payload/looks.c natively and expose it through ctypes (host-side tests)."""
import ctypes
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "payload", "looks.c")
OUT = os.path.join(ROOT, "build", "host_looks.so")

LOOK_MAX, LOOK_NAME_MAX, CURVE_PTS_MAX = 12, 16, 8


class Look(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char * LOOK_NAME_MAX)] + [
        (n, ctypes.c_int16) for n in (
            "saturation", "chroma_a", "chroma_b", "exposure", "black", "white", "gamma",
            "contrast", "out_black", "out_white", "posterize", "solarize", "invert")] + [
        ("ncurve", ctypes.c_uint8),
        ("cx", ctypes.c_uint8 * CURVE_PTS_MAX),
        ("cy", ctypes.c_uint8 * CURVE_PTS_MAX)]


class Config(ctypes.Structure):
    _fields_ = [("nlooks", ctypes.c_int), ("active", ctypes.c_int),
                ("looks", Look * LOOK_MAX),
                ("bitrate_pct", ctypes.c_int16), ("bitrate_max_kbps", ctypes.c_int16),
                ("log", ctypes.c_int16), ("warnings", ctypes.c_int16),
                ("first_bad_line", ctypes.c_int16)]


def load():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if not os.path.exists(OUT) or os.path.getmtime(OUT) < max(
            os.path.getmtime(SRC), os.path.getmtime(SRC[:-1] + "h")):
        subprocess.check_call(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-std=c99",
                               "-shared", "-fPIC", "-o", OUT, SRC])
    lib = ctypes.CDLL(OUT)
    lib.look_eval.argtypes = [ctypes.POINTER(Look), ctypes.c_int]
    lib.look_apply_dlc.argtypes = [ctypes.POINTER(Look), ctypes.c_char_p]
    lib.look_apply_matrix.argtypes = [ctypes.POINTER(Look), ctypes.POINTER(ctypes.c_int16)]
    lib.cfg_parse.argtypes = [ctypes.POINTER(Config), ctypes.c_char_p, ctypes.c_int]
    lib.cfg_bitrate.argtypes = [ctypes.POINTER(Config), ctypes.c_uint32, ctypes.c_int]
    lib.cfg_bitrate.restype = ctypes.c_uint32
    lib.fx_log2_q16.argtypes = [ctypes.c_uint32]
    lib.fx_log2_q16.restype = ctypes.c_int32
    lib.fx_exp2_q16.argtypes = [ctypes.c_int32]
    lib.fx_exp2_q16.restype = ctypes.c_uint32
    return lib


def look(lib, **kw):
    lk = Look()
    lib.look_default(ctypes.byref(lk))
    for k, v in kw.items():
        if k == "curve":
            lk.ncurve = len(v)
            for i, (x, y) in enumerate(v):
                lk.cx[i], lk.cy[i] = x, y
        else:
            setattr(lk, k, v)
    return lk


def parse(lib, text):
    c = Config()
    data = text.encode() if isinstance(text, str) else text
    lib.cfg_parse(ctypes.byref(c), data, len(data))
    return c


def apply_dlc(lib, lk, cfg_bytes):
    buf = ctypes.create_string_buffer(bytes(cfg_bytes), len(cfg_bytes))
    lib.look_apply_dlc(ctypes.byref(lk), buf)
    return buf.raw[:len(cfg_bytes)]


def apply_matrix(lib, lk, m):
    arr = (ctypes.c_int16 * 9)(*m)
    lib.look_apply_matrix(ctypes.byref(lk), arr)
    return list(arr)
