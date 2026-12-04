# Research findings and feasibility

This covers the original **white ImmersionRC PowerPlay** only: MStar/AIT RTK
platform, MCU tag "POWERPLAY A". The black SE/Gen2 units are a different
SigmaStar Linux platform (see `FIRMWARE_FORMAT.md` §3).

Every address in this document refers to the stock application **0002.0032.0001**,
loaded at `0x20008000`. Each one was found with the tools in `tools/`:
- a Ghidra headless decompile with `tools/ghidra_scripts`;
- string cross-references with `xref.py`, `strref.py` and `annotate.py`;
- Unicorn emulation of the actual functions with `emu.py`.

## 1. Platform summary (Phase 1)

| Item | Finding |
|---|---|
| SoC | MStar MSC316D-class ("Infinity"), single Cortex-A7, NEON/VFP |
| OS | MStar RTK RTOS. No Linux, no shell beyond a debug `UART>` console |
| Software base | AIT car-DV SDK (`AHC_*`, `MMPS_*`, `MMPF_*`), built by an ODM |
| Video in | TI TVP5150 → BT.656 → SoC. Captures 720×288 / 720×240 **fields** |
| Video out | H.264, field-woven 720×576i / 720×480i |
| Flash | 8 MiB SPI NOR: IPL, app, 4 small FAT partitions (layout in `FIRMWARE_FORMAT.md`) |
| Update | `powerplay.bin` on SD. Tag `AITS` plus MD5 salted with `VDRAC999`. **No signature and no version check** (updater at `0x20065C08` checks only tag, MD5 and size) |
| Boot | IPL v1.36 loads `(nblk-1)·4 KiB` of the app to DRAM and jumps. **No integrity check** |
| Backup | Built-in: an empty `SD:\DumpNor2SD.bin` makes the app dump the whole NOR into it, then halt |
| USB | Stock v2 adds USB-C file download (mass-storage style). No firmware/debug channel was found over USB. The debug path is the 3.3 V UART pads |
| MMU | Flat identity map. DRAM `0x20000000–0x27FFFFFF` is RW, cacheable and **executable** (no XN), built at `0x20297114`. DACR `0x55555515` |

The firmware image ImmersionRC publishes is **0002.0032.0001** (v2). The
target unit runs **0001.0032.0055** (v1). No public copy of v1 was found, so
the device's own NOR dump is the only way to preserve it (`SAFETY.md`).

## 2. How the picture is processed, and where effects can go

```
TVP5150 ─BT.656→ VIF/capture → SCL (scaler) ─┬→ VIP picture-quality block ─→ display (LCD/HDMI)
                                             └→ H.264 encoder ─→ SD card
```

The **SCL VIP** block is a hardware picture-quality engine. Its register-level drivers are in
the image (`MDrvDecSclVipSet*Config`): DLC (luma curve), LCE, UVC, ICE, IHC, ICC,
IBC, FCC, ACK, Peaking, NLM, histogram, VTrack and RGB gamma.

The stock firmware uses two of these for its BRIGHTNESS / CONTRAST / SATURATION settings:

| Function | Role |
|---|---|
| `0x201A5090` | Builds the 64-point DLC curve from the contrast table (`0x20408634`), the brightness table (`0x204088CC`) and the base table (`0x204084B2`), then calls `0x200E893C` |
| `0x200E893C` | `MDrvDecSclVipSetDlcConfig(cfg)`. 64 × 10-bit points: `hi = cfg[0x17+i]`, `lo = (cfg[0x57+i] >> [0,2,4,6][i&3]) & 3` |
| `0x201A57DC` / `0x201A5890` | contrast / brightness setters (rebuild the DLC) |
| `0x201A595C` | saturation setter. Writes two chroma gains into the global `s16[9]` at `0x204CD034` (`[0]`, `[8]`), then tail-calls `0x200E8F40`, which writes VIP regs `0x1F2C3698…` |
| `0x20022D08` | parameter getter. Case 6 = main-stream bitrate from the table built by `0x201F1DE4`, capped at **8 Mbps** (`0x20022F40–5C`) unless menu byte `+0xD` is set |

**Open question (needs hardware):** whether the VIP output feeds the
encoder, so that looks are *recorded*, or only the display. The block diagram and the
fact that stock BRIGHTNESS/CONTRAST are user-facing recording settings
suggest it feeds the encoder, but this is **not proven**. It is test H3 in `TESTING.md`.

No per-frame CPU hook (a point where every frame passes through CPU-visible memory
before encoding) has been found yet. CPU-rendered effects depend on one.

## 3. Feasibility of each requested capability (Phase 2)

| Capability | Route | Status |
|---|---|---|
| Exposure / contrast / black & white point / gamma / lift / fade | Hardware DLC curve | **Implemented (v0.1)** |
| Saturation, monochrome, per-channel chroma gain | Hardware chroma gains | **Implemented (v0.1)**. Per-channel is experimental |
| Custom tone curves, user presets, combining effects | `LOOKS.TXT` engine (all stages compose) | **Implemented (v0.1)**, 12 example looks |
| Solarisation, posterise, luma negative | Non-monotonic DLC curves | **Implemented, experimental**: the hardware may clamp or reject non-monotonic curves |
| Bitrate control | Replaces the 8 Mbps ceiling in the bitrate getter | **Implemented (v0.1)**, configurable up to 24 Mbps. Encoder and SD behaviour above 8 Mbps is untested |
| Selective colour (e.g. keep reds) | VIP IHC/ICC (per-hue saturation and hue) | Feasible in hardware. Needs the IHC/ICC config struct layout (v0.2) |
| Sharpness / noise reduction | VIP Peaking / NLM | Feasible in hardware. Struct layouts not yet decoded |
| Night-vision tint, thermal false colour | Need a luma → colour map, which DLC and the chroma gains cannot do | Needs the CPU frame hook, or the VIP FCC/ICE blocks if their semantics allow. Research item |
| Bloom/glow, motion trails, prism, digital distortion | Spatial or temporal per-pixel processing | Needs the CPU frame hook plus NEON code. Single A7 at D1/25-30 fps is a tight but plausible budget for simple effects. **Not started** |
| Custom overlays / startup animation | OSD layer (`0x20371300` element table) and JPEG resources in `SF:0` | Startup/UI images can be replaced in the FAT resources. Live overlays need OSD RE. Not started |
| Improved audio controls | Settings have `MicSensitivity`; audio path not yet traced | Not investigated |
| On-device look switching (buttons) | UI event table (`0x200760FC` registers handlers) | Button → event mapping is unknown. Needs a hardware key-logging session (v0.2) |
| Custom menus | Menu tables in the app plus `MenuSetting*.bin` | Possible, large effort |

## 4. Comparison with INVIZ REPLAY (public information only)

| | INVIZ REPLAY (~US$20–30) | OpenPlay v0.1 (this project) |
|---|---|---|
| Colour/tone looks | ~16–18 fixed effects incl. bloom and "RF" styles | 12 example looks, **fully user-definable** (curves, levels, gamma, contrast, saturation), unlimited combinations via a text file |
| Bitrate | Up to ~30 Mbps (LOW/MED/HIGH) | Configurable scale and ceiling, hard-limited to 24 Mbps. **Unverified on hardware** |
| Effect selection | On-device menu | Text file on the SD card (applied at card mount). Button switching is planned |
| Bloom / glow / spatial effects | Yes | No (needs the frame hook) |
| Audio controls | Yes | No |
| Source and safety evidence | Closed | Open source, reproducible build, every patch byte documented, emulator-verified pass-through |
| Cost | Paid licence | Free. No licence mechanism of anyone else is touched |

**Assessment.** v0.1 already does things REPLAY does not: arbitrary
user-defined grading and a transparent, verifiable build. It does **not** match
REPLAY's spatial effects or on-device menu. Matching those is where the remaining
effort lies.

## 5. Effort estimate for the remaining work

These are estimates, not measurements. They assume a cooperative hardware tester, and
UART access for anything marked ★.

| Item | Estimate | Main risk |
|---|---|---|
| Hardware validation of v0.1 (tests H1–H8) | 1–2 h of the user's time | VIP may not affect recordings (then looks are display-only) |
| Bitrate tuning to a safe maximum | 1–2 h of recording tests | Encoder or SD write stalls above some rate |
| v0.2: selective colour and sharpness (IHC/ICC/Peaking) | 2–4 days | Struct semantics, which need hardware iteration |
| v0.2: button look cycling with an on-screen name | 2–3 days ★ | Key/event mapping, OSD drawing |
| v0.3: CPU frame hook plus thermal/night-vision LUT | 1–3 weeks ★ | No CPU-accessible frame path may exist before the encoder |
| v0.3+: bloom, trails, prism | +1–2 weeks each after the hook ★ | CPU budget at D1 fps |

**Recommendation.** Validate v0.1 on hardware first. It is cheap and answers the key
question (H3). If the looks are recorded, v0.2 (selective colour plus button
cycling) is a proportionate next step and gives a feature set clearly distinct
from REPLAY's. The CPU-effects track (v0.3) is a large, uncertain investment for a
device whose commercial alternative costs about $30. Pursue it only if those specific
effects matter to you.
