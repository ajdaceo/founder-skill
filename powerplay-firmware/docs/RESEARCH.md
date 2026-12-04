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
| SoC | SigmaStar/MStar **Mercury5** (SSC833x car-DV family; `MV5_CarDV_SDK`, `Mercury5`, IPL `Chip: M5U`), single Cortex-A7, NEON/VFP |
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
| `0x20022D08` | parameter getter. Case 6 = main-stream bitrate from the table built by `0x201F1DE4`, capped at 8 Mbps when menu byte `+0xD` (`VideoPreRecord`, 0 = on) is 0. Used only for free-space estimates and logging |
| `0x20023054` | `AHC_VIDEO_SetRecordModeSetBitRate`: reads the same table **directly** (`+0x50`, or `+0x140` for modes 9/10) and passes it to the encoder (`0x20044924(0, bps)`). This is the real encoder bitrate. If the encoder rejects the value and a debug flag is set, it loops forever |

**Open question (needs hardware):** whether the VIP output feeds the
encoder, so that looks are *recorded*, or only the display. This is **not proven**.
It can be answered with stock firmware alone (§6): the stock contrast and saturation
setters drive the same two VIP blocks OpenPlay changes.

No per-frame CPU hook (a point where every frame passes through CPU-visible memory
before encoding) has been found yet. CPU-rendered effects depend on one.

## 3. Feasibility of each requested capability (Phase 2)

| Capability | Route | Status |
|---|---|---|
| Exposure / contrast / black & white point / gamma / lift / fade | Hardware DLC curve | **Implemented (v0.1)** |
| Saturation, monochrome, per-channel chroma gain | Hardware chroma gains | **Implemented (v0.1)**. Per-channel is experimental |
| Custom tone curves, user presets, combining effects | `LOOKS.TXT` engine (all stages compose) | **Implemented (v0.1)**, 12 example looks |
| Solarisation, posterise, luma negative | Non-monotonic DLC curves | **Implemented, experimental**: the hardware may clamp or reject non-monotonic curves |
| Bitrate control | Patch the encoder set-up at `0x20023054` **and** the getter, so that the space estimates match | **Removed in v0.1.1.** v0.1.0 patched only the getter, which changed space estimates but not the encoder (`AUDIT.md` F1). Feasible later, after looks are validated. Risk: the encoder may reject higher values. The stock `usercfg.txt` key `BitRate` (1–15) is unexplored |
| Selective colour (e.g. keep reds) | VIP IHC/ICC (per-hue saturation and hue) | Feasible in hardware. Needs the IHC/ICC config struct layout (v0.2) |
| Sharpness / noise reduction | VIP Peaking / NLM | Feasible in hardware. Struct layouts not yet decoded |
| Night-vision tint, thermal false colour | Need a luma → colour map, which DLC and the chroma gains cannot do | Needs the CPU frame hook, or the VIP FCC/ICE blocks if their semantics allow. Research item |
| Bloom/glow, motion trails, prism, digital distortion | Spatial or temporal per-pixel processing | Needs the CPU frame hook plus NEON code. Single A7 at D1/25-30 fps is a tight but plausible budget for simple effects. **Not started** |
| Custom overlays / startup animation | OSD layer (`0x20371300` element table) and JPEG resources in `SF:0` | Startup/UI images can be replaced in the FAT resources. Live overlays need OSD RE. Not started |
| Improved audio controls | Settings have `MicSensitivity`; audio path not yet traced | Not investigated |
| On-device look switching (buttons) | UI event table (`0x200760FC` registers handlers) | Options and effort in §8. Button → event mapping is unknown |
| Custom menus | Menu tables in the app plus `MenuSetting*.bin` | Possible, large effort |

## 4. Comparison with INVIZ REPLAY (public information only)

| | INVIZ REPLAY (~US$20–30) | OpenPlay v0.1 (this project) |
|---|---|---|
| Colour/tone looks | ~16–18 fixed effects incl. bloom and "RF" styles | 12 example looks, **fully user-definable** (curves, levels, gamma, contrast, saturation), unlimited combinations via a text file |
| Bitrate | Up to ~30 Mbps (LOW/MED/HIGH) | Stock. Not yet implemented (see §3) |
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
| Hardware validation (START-HERE stages A–D) | About 2 h of the user's time, plus a ~A$25 programmer | VIP may not affect recordings (then looks are display-only) |
| Encoder bitrate (patch `0x20023054` and the getter) plus tuning | 1–2 days, plus 1–2 h of recording tests | Encoder rejects high values; SD write stalls |
| v0.2: selective colour and sharpness (IHC/ICC/Peaking) | 2–4 days | Struct semantics, which need hardware iteration |
| Look cycling on power-on / card insert (§8 option A) | about half a day | None significant |
| v0.2: button look cycling with an on-screen name | 2–3 days ★ | Key/event mapping, OSD drawing |
| v0.3: CPU frame hook plus thermal/night-vision LUT | 1–3 weeks ★ | No CPU-accessible frame path may exist before the encoder |
| v0.3+: bloom, trails, prism | +1–2 weeks each after the hook ★ | CPU budget at D1 fps |

**Recommendation.** Validate v0.1 on hardware first. It is cheap and answers the key
question (H3). If the looks are recorded, v0.2 (selective colour plus button
cycling) is a proportionate next step and gives a feature set clearly distinct
from REPLAY's. The CPU-effects track (v0.3) is a large, uncertain investment for a
device whose commercial alternative costs about $30. Pursue it only if those specific
effects matter to you.

## 6. Stock-only test: does the picture block affect recordings?

The stock firmware reads `SD:\usercfg.txt` when a card is mounted
(`ParseMenuSet`, `0x2005B9FC`). Each line is `key=value`. The keys are the setting
names in the "aitm" settings table at `0x2036BE2C`; each record holds name, default,
flags, min, max and handlers. Values outside the range fall back to the default
(`0x2005AC64`). A line `rename` makes the firmware rename the file to `DONE.TXT`
afterwards (`delete` deletes it). The values are saved to the settings file
`SF:2/3:\useset.txt` and take effect at the **next** boot. At that boot,
`0x20067E14` (called from `0x20066DC8`) calls the contrast, brightness and
saturation setters (`0x201A57DC`, `0x201A5890`, `0x201A595C`) with the stored
values. A stored 0 is treated as 50.

| Key | Range | Default |
|---|---|---|
| `PQContrast` | 0–100 | 50 |
| `PQBrightness` | 0–100 | 50 |
| `PQSaturation` | 0–99 | 50 |

So this file, with no firmware change, drives the **same DLC curve and chroma
gains** that OpenPlay modifies:

```
PQSaturation=1
PQContrast=100
rename
```

Boot twice (the first boot reads and saves it, the second applies it), record, and
compare the recording with the screen. Restore with the values 50/50/50. The helper
automates both (menu [2]/[3] and [4]).

### Will it work on v1 (0001.0032.0055)?

No copy of v1 exists outside your unit, so this can't be checked directly. The
evidence comes from the public Mercury5 car-DV SDK (`fifteenhex/SDK_pulbic`, `Mercury5/`).
The PowerPlay was built from it: the SDK's build tree uses the same build name,
`316d_32_128_msw`, that appears in the firmware.

| Feature used | In the SDK | Likely in v1? |
|---|---|---|
| `SD:0:\usercfg.txt` (picture test) | `ApplyUserTextSetting("SD:0:\\usercfg.txt", …)` in `UI/src/ahc_menu.c`, called **unconditionally** while settings are loaded. `rename` → `done.txt` in `Menu/src/MenuSetting.c` | **Very likely.** It is core SDK code, not an option |
| Keys `PQContrast`, `PQSaturation`, `PQBrightness` | Settings table entries (`COMMON_KEY_PQCONTRAST`…) enabled by `MENU_GENERAL_PQ_*_EN`, the same switches that show CONTRAST/SATURATION in the menu | **Very likely**, given v1's menu has those controls |
| `SD:\DumpNor2SD.bin` backup | `SDUpdateDumpSpiNor()` in `sd_updater/src/SD_Updater.c`, compiled only with `SD_FW_DUMP_BIN_NORFLASH`. After dumping it runs `while(1);`, the deliberate freeze | **Probable.** It is a build option, switched on in v2 |

Every failure is harmless. A firmware without the feature ignores the file: the backup
file stays empty, or `usercfg.txt` stays unrenamed. The test kit detects both and says so.
The freeze after a backup is ended by popping out the batteries, which are removable
18500 cells (Quick Start Guide).

Limits of the test:
* `DONE.TXT` appearing proves that the file was read. If v1 ignores it, the test
  cannot be done on v1.
* The settings change is saved like any menu change and is reversed by the restore
  round (50/50/50, the defaults). If you had changed those settings from the defaults
  before, set them again in the menu.
* The on-screen BRIGHTNESS/CONTRAST menu items (OSD elements `0x203713A8`/`0x203713B8`)
  have **no call path to the VIP setters** that could be found. Using the menu might
  therefore not test the same thing. That is why the test uses `usercfg.txt`.
* The table also lists `BitRate` (1–15 Mbit), `Effect`, `Color`, and
  `Contrast`/`Saturation`/`Sharpness`/`Gamma` (−100..100). Their consumers are not traced,
  so they are not used.

## 7. Is official v2 safe on an original white v1 unit?

**Verdict: very likely compatible, not proven.** Stage B of `START-HERE` (a proven
programmer read) covers the remaining risk.

Evidence for:
* ImmersionRC's PowerPlay Quick Start Guide (Rev 0.99, October 2019) covers the white
  unit. It says the stock firmware lacks USB-C download, and that "the 'v2' firmware
  image may be downloaded from our website". So v2 was offered to owners of white units.
* INVIZ's REPLAY instructions identify white units by firmware `0002.0032.0001`, i.e. v2.
  That implies v2 is common on white units in the field. Both v1 0001.0032.0055 and v2
  share the `0032` middle field.
* The v2 ZIP contains no `mcu.bin`, so the separate power/button microcontroller is not
  touched. The updater checks only the container, not the hardware revision.
* Your unit's power/button MCU reports `POWERPLAY A 19.07.08 01`. v2 carries no MCU
  update, so that part stays as it is.

Evidence against, or missing:
* ImmersionRC's download page labels v2 **"BETA … unofficial … use with caution"**.
* No changelog, hardware prerequisites or public copy of v1 was found. No public
  report of v2 bricking a white unit was found, but absence of reports is weak evidence.
* v1 itself has never been examined (no copy exists outside your unit), so a v1-to-v2
  difference in the boot loader cannot be ruled out from the files.
* The updater rewrites the **whole** NOR, including the IPL. A board-level difference
  (for example DRAM timing in the IPL) would therefore stop it booting, and the SD
  updater could not then fix it. Only the programmer could.

## 8. Switching looks with the existing controls

The firmware's UI is a table of event handlers (`0x200760FC` registers them). Record
mode registers events 2, 3, 4, 5, 9, 0x0D and others. The rocker almost certainly
changes band/channel. Which physical button raises which event is unknown without
hardware logging.

| Option | How it works | Effort | Risk / limits |
|---|---|---|---|
| **A. Cycle on power-on or card insert** | `LOOKS.TXT` gets `cycle = yes`. Each mount moves to the next look and writes the name to `OPENPLAY.LOG`. No UI changes | About half a day | No on-screen name. Power-cycling to change looks |
| B. Reuse an existing setting | Drive the look from a stock menu value the user can already change (for example the `Effect` or `Color` setting, if the menu exposes it) | 2–4 days, needs hardware checks | Depends on finding an unused, visible menu item |
| C. Button gesture | Hook the key-event handler and map a long-press or combination to "next look" | 2–3 days after a key map, which needs a UART log or a logging build | Must not interfere with band/channel or record |

**Recommendation:** A first, because it needs no reverse engineering. B or C only if
looks are confirmed in recordings and switching in flight matters.

## 9. Recovery without opening the case or buying hardware

Investigated December 2026. Short answer: no route can repair a PowerPlay that no
longer starts without opening the case. Details and the risk-reduction plan, including
porting OpenPlay to your own v1 so the boot loader is never replaced, are in
`RECOVERY.md` §0.

Evidence:
* Boot loader dispatch (`ipl.bin`, decompiled): boot source = `0x1F0071C0 & 0xF03C`.
  `0x20` = NOR, `0x4000` = SD (loads an `RTK…` file to `0x20A00000`). Anything else
  stops. A UART key-press halts for ICE loading. A `0xBABE` value in `0x1F001C48` is the
  suspend-resume path. No key, GPIO or file selects recovery.
* Mercury5 boot ROM straps (linux-chenxing `mercury5/index.md`): `pm_spi_hld/sdo/sck`
  = 1/1/0 for SPI NOR, 1/0/0 for SD, 0/1/0 for UART, 1/1/1 for USB device. These are the
  flash chip's own lines. On another Mercury5 dash cam, SD boot is an internal button.
* USB-C: stock v1 has no USB data function (Quick Start Guide: "The stock firmware does
  not support downloading of files from the SD-Card over the USB port").
