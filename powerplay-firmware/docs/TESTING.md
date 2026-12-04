# Testing

## 1. Automated results (v0.1.0)

Run with `PP_STOCK_BIN=<stock powerplay.bin> sh tests/run_all.sh`. The last run: **39 tests, all passing.**

| Suite | Tests | What it proves |
|---|---|---|
| `test_looks.py` (host, native build of `looks.c`) | 25 | Fixed-point log2/exp2 accuracy. Identity look is bit-exact for all 1024 inputs. Each tone stage is within 1.5 LSB (10-bit) of a floating-point reference. Monotonicity of all non-experimental stages. DLC hi/lo encoding at the firmware's bit shifts, touching only curve bytes. Colour-matrix scaling and clamping. Parser: example file has 0 warnings; Windows BOM/CRLF; `active` by name/number/none; clamping; curve validation; limits; 3,000 random/garbage inputs without failure. Bitrate rule equal to stock when not configured |
| `test_roundtrip.py` | 2 | `ppfw` unpack → pack reproduces the vendor file byte for byte. A corrupted byte is detected |
| `test_emu.py` (Unicorn, stock vs OpenPlay images side by side) | 12 | See below |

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

Measured in emulation: `fx_sd_mounted` uses **176 bytes** of stack. The payload is
14,792 bytes of code and data plus zeroed state (ends at `0x20454708`, leaving 14.2 KiB of
the cave free). It contains no VFP/NEON instructions and no hardware divide.

### What emulation does not cover

The VIP drivers themselves are stubbed, so the tests prove *what values are sent to
the hardware*, not what the hardware does with them. File I/O, UART printf and the
timing of real events are also stubbed. Everything below needs the device.

## 2. Hardware test plan

Each step needs your approval before it is run. Steps H0–H2 change nothing on the
device.

| # | Step | Pass criteria | If it fails |
|---|---|---|---|
| H0 | NOR backup via `DumpNor2SD.bin` (SAFETY §2) | 8,388,608-byte file saved twice | v1 lacks the feature: decide whether to proceed without a backup or get an SPI programmer first |
| H1 | Install official stock v2 (INSTALL §2) | Boots; records; settings work | Revert with your v1 dump packed by `ppfw.py pack` |
| H2 | Record 1 min stock v2 at each resolution/frame rate | Reference clips for comparison | — |
| H3 | Install OpenPlay with no LOOKS.TXT | `OPENPLAY.LOG` appears with `config=none (stock)`. Clips are indistinguishable from H2 | Reflash stock v2 (level 1) |
| H4 | Add `LOOKS.TXT` with `active = noir`, reboot | Screen is black and white, high contrast. **Recorded clip is also black and white** (answers the key question) | If screen only: looks are display-only, which must be reported |
| H5 | Try `cinema`, `punch`, `fade`, `crush`, `poster` | Visible and as described | Tune values |
| H6 | Try `solar`, `negative` | Shows whether non-monotonic curves are accepted | Mark them unsupported |
| H7 | Change BRIGHTNESS/CONTRAST/SATURATION in the menu with a look active | Look stays applied on top | — |
| H8 | `bitrate_max_kbps = 12000`, `bitrate_pct = 150`; record 5 min at the highest setting | File bitrate ≈ 11.5 Mbps in MediaInfo, no stutter, no dropped frames | Lower, or leave stock |
| H9 | Repeat H8 at 16000, then 20000 | As H8 | Keep the last good value |
| H10 | Revert to stock v2 (level 1) | Works | — |
