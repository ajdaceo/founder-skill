# Testing

## 1. Automated results (v0.1.1)

Run with `PP_STOCK_BIN=<stock powerplay.bin> sh tests/run_all.sh`. The last run: **42 tests, all passing.**

| Suite | Tests | What it proves |
|---|---|---|
| `test_looks.py` (host, native build of `looks.c`) | 26 | Fixed-point log2/exp2 accuracy. Identity look is bit-exact for all 1024 inputs. Each tone stage is within 1.5 LSB (10-bit) of a floating-point reference. Monotonicity of all non-experimental stages. DLC hi/lo encoding at the firmware's bit shifts, touching only curve bytes. Colour-matrix scaling and clamping. Parser: example file has 0 warnings; Windows BOM/CRLF; `active` by name/number/none; clamping; curve validation; limits; 3,000 random/garbage inputs without failure. Bitrate rule equal to stock when not configured. Every stage output stays in range for extreme curves (regression test for a 32-bit overflow fixed in v0.1.1) |
| `test_editor.py` (needs Node.js) | 2 | The Windows looks editor's JavaScript engine gives **identical** curves and colour gains to the C firmware code for 300 random looks plus every example. Files the editor writes parse in the C parser with 0 warnings and the same values |
| `test_roundtrip.py` | 2 | `ppfw` unpack → pack reproduces the vendor file byte for byte. A corrupted byte is detected |
| `test_emu.py` (Unicorn, stock vs OpenPlay images side by side) | 12 | See below |
| Windows helper (PowerShell 7.4 on Linux, simulated card) | manual | Every menu action on a simulated card. Copies are checked by SHA-256. Bad dumps are rejected (wrong size, no `MCR5`, blank, two reads differing). Steps 7 and 8 refuse to run until step 6 has passed. Not yet run on Windows PowerShell 5.1 itself |

`test_emu.py` details:

| Test | Result |
|---|---|
| `test_image_diff_is_exactly_the_patch` | Across all 8,133,430 NOR bytes, the only differences from stock are the 7 patched words, 2 header fields and the cave |
| `test_ipl_load_covers_payload` | The IPL load length (`(nblk-1)·4 KiB`) covers the payload and ends at or before the stock BSS |
| `test_rejects_modified_base` | The builder refuses a non-stock base |
| `test_passthrough_dlc_and_matrix` | With no card read yet, the brightness/contrast DLC structs and saturation matrices for 9 settings each are **identical to stock** |
| `test_passthrough_bitrate` | 108 combinations (3 streams × 3 modes × 6 resolutions × 3 qualities × 2 menu flags) give **identical bitrates and return codes to stock**, including the 8 Mbps cap |
| `test_mount_without_files_is_stock` | A mount without LOOKS.TXT re-applies nothing, writes OPENPLAY.LOG, and later output still matches stock |
| `test_look_applied_and_reapplied` | The `cinema` look is re-applied at mount and then applied on later settings changes. The result equals the host model exactly. The firmware's global saturation array is never modified |
| `test_every_example_look` | All 12 example looks produce exactly the predicted curve and matrix through the firmware's real PQ code |
| `test_switch_back_to_stock` | `NOFX.TXT` and `active = none` restore the stock curve exactly |
| `test_update_pending_does_nothing` | With `powerplay.bin` present, no file is read or written and nothing is re-applied |
| `test_bitrate_override` | `bitrate_pct=150, bitrate_max_kbps=16000` gives the predicted values for all main-stream table entries. The sub-stream is unchanged |
| `test_garbage_files_do_not_crash` | Random LOOKS.TXT files of 0–9,000 bytes do not crash |

Measured in emulation: `fx_sd_mounted` uses about **176 bytes** of stack. The payload
ends at `0x20454C8C`, leaving about 13 KiB of the cave free. It contains no VFP/NEON
instructions and no hardware divide (64-bit division comes from libgcc).

### What emulation does not cover

The VIP drivers themselves are stubbed, so the tests prove *what values are sent to
the hardware*, not what the hardware does with them. File I/O, UART printf and the
timing of real events are also stubbed. Everything below needs the device.

## 2. Hardware test plan

The physical steps are in `START-HERE.html` in the Windows package, as stages
0–D. This table lists what each stage proves.

| Stage | What it proves | Pass | If it fails |
|---|---|---|---|
| A1–A3 | v1 has the built-in NOR backup | 8,388,608-byte `DumpNor2SD.bin` with `MCR5` header | Stage B's programmer read becomes the backup |
| A4–A6 | Stock picture settings (the same VIP blocks as OpenPlay) reach the **recording** | Recording looks like the screen (grey, harsh) | Screen only: stop, looks would not be recorded. No change and no `DONE.TXT`: repeat after stage C |
| B | Recovery works on this unit | Two programmer reads identical and valid (helper: `RECOVERY PROVEN`) | Do not flash. `RECOVERY.md` §5 |
| C | Official v2 runs on this exact v1 board | Boots, menu shows 0002.0032.0001, records | Write the stage B read back (`RECOVERY.md` §4) |
| D1–D4 | OpenPlay boots and is transparent with no looks | Behaves like C; `OPENPLAY.LOG` says `OpenPlay 0.1.1`, `config=none (stock)` | Helper [7] (stock v2) |
| D5–D7 | A look reaches screen **and** recording | Both black and white with `noir` | Report; helper [N] or [7] |

After that, optional and one at a time:

| # | Step | Pass |
|---|---|---|
| H5 | Try `cinema`, `punch`, `fade`, `crush`, `poster` | Visible and as described |
| H6 | Try `solar`, `negative` (experimental) | Shows whether non-monotonic curves are accepted |
| H7 | Change BRIGHTNESS/CONTRAST/SATURATION in the menu with a look active | The look stays applied on top |
| H8 | `bitrate_max_kbps = 12000`, `bitrate_pct = 150`; record 5 min at the highest setting | About 11.5 Mbps in MediaInfo, no stutter, no dropped frames |
| H9 | Repeat H8 at 16000, then 20000 | As H8; keep the last good value |
