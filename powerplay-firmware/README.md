# OpenPlay: custom firmware for the white ImmersionRC PowerPlay

Independent, open-source firmware modifications for the original (white)
ImmersionRC PowerPlay DVR. It adds real-time colour grading ("looks") and a
configurable recording bitrate, controlled from a text file on the SD card. No
phone or computer is needed while flying or recording.

> **Status: v0.1.0, not yet tested on a real device.** Static analysis and
> emulation have verified the build. With no `LOOKS.TXT` it behaves exactly
> like stock firmware 0002.0032.0001. Read `docs/SAFETY.md` and make a backup
> before installing.

Not for the black PowerPlay SE / Gen2. They use a different platform.

## What v0.1 does

* **Looks.** Up to 12 user-defined looks in `LOOKS.TXT`. Each look sets exposure,
  levels, gamma, S-curve contrast, custom curves, fade/lift, posterise,
  saturation and black-and-white. Solarise and negative are experimental.
  Looks run on the SoC's hardware picture-quality block, so they cost no CPU and
  add no latency. 12 example looks are in `sdcard/LOOKS.TXT`.
* **Bitrate.** Lifts the stock 8 Mbps recording ceiling. The ceiling and a scale
  factor are configurable, with a hard limit of 24 Mbps.
* **Safe by construction.** Until a card has been read, all patched code passes
  stock values through unchanged (proven byte-identical in emulation). Firmware
  updates always take priority. `NOFX.TXT` turns everything off. Going back to stock
  is the normal vendor update.
* **Diagnostics.** `OPENPLAY.LOG` on the card shows the version, the active look,
  config warnings and the bitrate in use.

## What it does not do (yet)

Bloom, trails, thermal and night-vision colour, prism, on-device effect menus and
audio controls. `docs/RESEARCH.md` explains why each one needs more reverse
engineering, gives effort estimates, and compares with INVIZ REPLAY.

## Quick start

1. Back up your device's flash (`docs/SAFETY.md` §2).
2. Install official stock v2, then build and install OpenPlay (`docs/INSTALL.md`).
3. Put `sdcard/LOOKS.TXT` on the card and choose `active = …` (`docs/LOOKS.md`).

## Repository layout

| Path | Contents |
|---|---|
| `payload/` | C payload: `looks.c` (portable engine), `fx.c` (firmware hooks), `link.ld`, `Makefile` |
| `tools/build.py` | Builds `powerplay.bin` from the stock file, with every patch checked |
| `tools/ppfw.py` | Update-container tool: info / unpack / pack / verify |
| `tools/emu.py` | Unicorn harness for running firmware functions |
| `tools/*.py`, `tools/ghidra_scripts/` | Reverse-engineering helpers used for the research |
| `tests/` | Host unit tests, container round trip, emulated stock-vs-OpenPlay tests |
| `sdcard/LOOKS.TXT` | Example looks |
| `docs/` | `FIRMWARE_FORMAT`, `RESEARCH`, `SAFETY`, `INSTALL`, `LOOKS`, `TESTING` |

## Every modification

`tools/build.py` changes exactly this, and the build manifest lists it again:

| Address | Stock | OpenPlay |
|---|---|---|
| `0x201A51CC` | `bl MDrvDecSclVipSetDlcConfig` | `bl fx_dlc_filter` |
| `0x201A5A00` | `b 0x200E8F40` (chroma gains) | `b fx_matrix_filter` |
| `0x2006845C` | `bl 0x2006811C` (end of SD-mount handler) | `bl fx_sd_mounted` (calls the original first) |
| `0x20022F40–4C` | 8 Mbps ceiling check | `mov r0,r4; bl fx_bitrate; mov r4,r0; b 0x20023034` |
| `0x20450D40–0x20454708` | unused, zero | payload |
| NOR `0xC00C`, `0xC014` | APP blocks `0x44A`, size `0x448D14` | `0x44E`, `0x44C708` |

## Legal

This project contains no ImmersionRC or INVIZ code or binaries. You build it from
your own copy of the vendor's freely downloadable update file. It uses the vendor's
own SD update mechanism and does not bypass any licence or activation scheme.
Modifying firmware may void your warranty. You use it at your own risk.
