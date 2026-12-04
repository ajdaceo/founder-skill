/*
 * OpenPlay looks core for the editor: a line-for-line port of payload/looks.c.
 * Integer semantics (C truncating division, 64-bit products) are reproduced so that
 * the editor's curves equal the firmware's exactly. tests/test_editor.py checks this.
 */
(function (root) {
  "use strict";
  const U16 = 65535, LOOK_MAX = 12, NAME_MAX = 16, CURVE_MAX = 8;
  const clampi = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
  const tdiv = (a, b) => Math.trunc(a / b);           // C int division
  const udiv = (a, b) => Math.floor(a / b);           // C unsigned division

  function log2q16(v) {
    let r = 0;
    if (v === 0) return -(32 << 16);
    while (v < 0x10000) { v *= 2; r -= 0x10000; }
    while (v >= 0x20000) { v = Math.floor(v / 2); r += 0x10000; }
    for (let b = 0x8000; b; b >>= 1) {
      v = Math.floor((v * v) / 65536);
      if (v >= 0x20000) { v = Math.floor(v / 2); r += b; }
    }
    return r;
  }
  const EXP2 = [1518500250n, 1276901417n, 1170923762n, 1121280436n, 1097253708n, 1085434106n,
    1079572136n, 1076653033n, 1075196443n, 1074468888n, 1074105294n, 1073923544n,
    1073832680n, 1073787251n, 1073764537n, 1073753181n];
  function exp2q16(t) {
    const ip = Math.floor(t / 65536), f = ((t % 65536) + 65536) % 65536;
    let r = 1n << 30n;
    for (let k = 0; k < 16; k++) if (f & (0x8000 >> k)) r = (r * EXP2[k]) >> 30n;
    const sh = 14 - ip;
    if (sh >= 32) return 0;
    if (sh < 0) { if (sh < -1 || r >= 0x80000000n) return 0xFFFFFFFF; return Number(r << 1n); }
    return Number((r + ((1n << BigInt(sh)) >> 1n)) >> BigInt(sh));
  }

  const DEFAULTS = { saturation: 100, chroma_a: 100, chroma_b: 100, exposure: 0, black: 0, white: 255,
    gamma: 100, contrast: 0, out_black: 0, out_white: 255, posterize: 0, solarize: 0, invert: 0 };
  const RANGES = { saturation: [0, 200], chroma_a: [0, 200], chroma_b: [0, 200], exposure: [-300, 300],
    black: [0, 254], white: [1, 255], gamma: [20, 500], contrast: [-100, 100], out_black: [0, 255],
    out_white: [0, 255], posterize: [0, 32], solarize: [0, 255], invert: [0, 1] };
  const KEYS = Object.keys(RANGES);

  function newLook(name) { return Object.assign({ name: name || "look", curve: [] }, DEFAULTS); }
  const lumaIdentity = (l) => l.exposure === 0 && l.black === 0 && l.white === 255 && l.gamma === 100 &&
    l.contrast === 0 && l.out_black === 0 && l.out_white === 255 && l.posterize === 0 &&
    l.solarize === 0 && l.invert === 0 && l.curve.length === 0;
  const chromaIdentity = (l) => l.saturation === 100 && l.chroma_a === 100 && l.chroma_b === 100;

  function curveLookup(l, x) {
    const n = l.curve.length, px = [], py = [];
    if (n === 0 || l.curve[0][0] !== 0) { px.push(0); py.push(0); }
    for (const [cx, cy] of l.curve) { px.push(cx * 257); py.push(cy * 257); }
    if (n === 0 || l.curve[n - 1][0] !== 255) { px.push(U16); py.push(U16); }
    for (let i = 1; i < px.length; i++) {
      if (x <= px[i]) {
        const dx = px[i] - px[i - 1];
        if (dx <= 0) return py[i];
        return py[i - 1] + tdiv((x - px[i - 1]) * (py[i] - py[i - 1]), dx);
      }
    }
    return py[py.length - 1];
  }

  function evalLook(l, v) {
    v = clampi(v, 0, 1023);
    if (lumaIdentity(l)) return v;
    let x = udiv(v * U16 + 511, 1023);
    if (l.exposure) {
      const g = exp2q16(tdiv(l.exposure * 65536, 100));
      const y = Math.floor((x * g) / 65536);
      x = y > U16 ? U16 : y;
    }
    if (l.black !== 0 || l.white !== 255) {
      const b = l.black * 257, w = l.white * 257;
      x = x <= b ? 0 : x >= w ? U16 : udiv((x - b) * U16, w - b);
    }
    if (l.gamma !== 100 && x > 0 && x < U16) {
      x = exp2q16(tdiv(log2q16(x) * 100, l.gamma));
      if (x > U16) x = U16;
    }
    if (l.contrast) {
      const s = Math.floor((Math.floor((x * x) / 65536) * (3 * 65536 - 2 * x)) / 65536);
      x = clampi(x + tdiv((s - x) * l.contrast, 100), 0, U16);
    }
    if (l.curve.length) x = curveLookup(l, x);
    if (l.out_black !== 0 || l.out_white !== 255)
      x = clampi(l.out_black * 257 + tdiv(x * (l.out_white - l.out_black), 255), 0, U16);
    if (l.posterize >= 2) {
      const n = l.posterize - 1, q = udiv(x * n + 32767, U16);
      x = udiv(q * U16, n);
    }
    if (x > U16) x = U16;
    if (l.solarize && x > l.solarize * 257) x = U16 - x;
    if (l.invert) x = U16 - x;
    return udiv(x * 1023 + 32767, U16);
  }

  function chromaGains(l) {           // multipliers applied to the two hardware chroma gains
    return [(l.saturation / 100) * (l.chroma_a / 100), (l.saturation / 100) * (l.chroma_b / 100)];
  }

  // ---- LOOKS.TXT parsing (same rules as cfg_parse) and writing ----
  function parseValue(s) {
    const t = s.toLowerCase();
    if (["on", "yes", "true"].includes(t)) return 1;
    if (["off", "no", "false"].includes(t)) return 0;
    return /^[+-]?\d+$/.test(s) ? Math.max(-100000, Math.min(100000, parseInt(s, 10))) : null;
  }
  function parseCurve(s) {
    const pts = [];
    for (const part of s.split(",").map((p) => p.trim()).filter(Boolean)) {
      const m = /^(\d+)\s*:\s*(\d+)$/.exec(part);
      if (!m) return null;
      const x = +m[1], y = +m[2];
      if (x > 255 || y > 255 || (pts.length && x <= pts[pts.length - 1][0]) || pts.length >= CURVE_MAX) return null;
      pts.push([x, y]);
    }
    return pts;
  }

  function parse(text) {
    const cfg = { looks: [], active: null, bitrate_pct: 100, bitrate_max_kbps: 0, log: 1, warnings: [] };
    if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
    let sec = "top", cur = null, lineNo = 0;
    const warn = (msg) => cfg.warnings.push(`line ${lineNo}: ${msg}`);
    for (let raw of text.split("\n")) {
      lineNo++;
      let line = raw.replace(/\r/g, "");
      const c = line.search(/[#;]/);
      if (c >= 0) line = line.slice(0, c);
      line = line.trim();
      if (!line) continue;
      if (line[0] === "[") {
        if (!line.endsWith("]")) { warn("bad section"); sec = "skip"; continue; }
        const name = line.slice(1, -1).trim();
        if (name.toLowerCase() === "system") { sec = "sys"; continue; }
        if (cfg.looks.length >= LOOK_MAX || !name.length || name.length >= NAME_MAX) { warn("look skipped (max 12 looks, names 1-15 chars)"); sec = "skip"; continue; }
        cur = newLook(name.toLowerCase()); cfg.looks.push(cur); sec = "look"; continue;
      }
      const eq = line.indexOf("=");
      if (eq < 0) { warn("expected key = value"); continue; }
      const key = line.slice(0, eq).trim().toLowerCase(), val = line.slice(eq + 1).trim();
      if (sec === "top") { if (key === "active") cfg.active = val; else warn(`unknown key ${key}`); }
      else if (sec === "sys") {
        const v = parseValue(val);
        if (v === null) { warn(`bad value for ${key}`); continue; }
        if (key === "bitrate_pct") cfg.bitrate_pct = clampi(v, 50, 300);
        else if (key === "bitrate_max_kbps") cfg.bitrate_max_kbps = v === 0 ? 0 : clampi(v, 1000, 24000);
        else if (key === "log") cfg.log = v ? 1 : 0;
        else warn(`unknown key ${key}`);
      } else if (sec === "look") {
        if (key === "curve") { const p = parseCurve(val); if (p) cur.curve = p; else { cur.curve = []; warn("bad curve"); } continue; }
        if (!(key in RANGES)) { warn(`unknown key ${key}`); continue; }
        const v = parseValue(val);
        if (v === null) { warn(`bad value for ${key}`); continue; }
        cur[key] = clampi(v, RANGES[key][0], RANGES[key][1]);
      }
    }
    for (const l of cfg.looks) if (l.white <= l.black) { l.black = 0; l.white = 255; cfg.warnings.push(`${l.name}: white must be above black`); }
    return cfg;
  }

  function activeIndex(cfg) {
    const a = cfg.active;
    if (a === null || a === undefined) return cfg.looks.length ? 0 : -1;
    const t = String(a).toLowerCase();
    if (["none", "off", "stock"].includes(t)) return -1;
    if (/^[+-]?\d+$/.test(t)) { const n = +t; return n >= 1 && n <= cfg.looks.length ? n - 1 : -1; }
    return cfg.looks.findIndex((l) => l.name === t);
  }

  function serialize(cfg) {
    const out = ["# OpenPlay looks file, written by the OpenPlay Looks Editor.",
      "# Copy to the root of the PowerPlay's microSD card. Reference: docs/LOOKS.md", ""];
    out.push(`active = ${cfg.active === null || cfg.active === undefined ? "none" : cfg.active}`, "");
    out.push("[system]", `bitrate_pct = ${cfg.bitrate_pct}`, `bitrate_max_kbps = ${cfg.bitrate_max_kbps}`, `log = ${cfg.log}`, "");
    for (const l of cfg.looks.slice(0, LOOK_MAX)) {
      out.push(`[${l.name}]`);
      if (l.note) out.push(`# ${l.note.replace(/[\r\n]+/g, " ")}`);
      for (const k of KEYS) if (l[k] !== DEFAULTS[k]) out.push(`${k} = ${l[k]}`);
      if (l.curve.length) out.push(`curve = ${l.curve.map(([x, y]) => `${x}:${y}`).join(", ")}`);
      out.push("");
    }
    return out.join("\r\n");
  }

  const api = { U16, LOOK_MAX, NAME_MAX, CURVE_MAX, DEFAULTS, RANGES, KEYS, newLook, evalLook,
    lumaIdentity, chromaIdentity, chromaGains, parse, serialize, activeIndex, log2q16, exp2q16 };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.OpenPlayLooks = api;
})(this);
