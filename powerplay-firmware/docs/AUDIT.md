# Audit: boot failure, memory corruption and recording stability

This audit covers OpenPlay v0.1.1 against stock 0002.0032.0001. It asks three
questions: can the patched image fail to boot, can the payload corrupt memory, and
can it destabilise recording? It combines two reviews:

* **Independent review (§2).** A separate reviewer, briefed only on what to check, re-derived
  every claim from the stock binary. It used its own disassembly and emulation scripts.
* **Defects found during development (§3).** These came from the editor parity tests
  and a concurrency review.

Everything here is static analysis or emulation. No finding has been checked on a
real PowerPlay.

## 1. Summary

**No deterministic boot failure was found.** The review re-checked these against the
stock code:
* the IPL load length;
* the placement of the code cave;
* the MMU attributes;
* every hook's registers and calling convention;
* the update order.

It found three important defects in v0.1.0. All three are fixed in v0.1.1:

| # | Finding | Severity | v0.1.1 |
|---|---|---|---|
| F1 | The bitrate hook never changed the **encoder** bitrate, only the firmware's free-space estimate. Raising it made loop recording delete extra old clips, or refuse to record on a card that still had space | Important (data loss) | **Feature removed.** The getter is stock again |
| F2 | 32-bit overflow in the custom-curve code (D1 below). The delivered v0.1.0 binary had it | Important (ruined footage) | Fixed. The release file itself is now tested |
| F3 | `OPENPLAY.LOG` was written on **every** mount, even with no config or with `NOFX.TXT` | Important (card writes at power-up) | Written only with `LOOKS.TXT`, `log` not 0, and the card reported mounted |
| F4 | Menu byte `+0xD` is `VideoPreRecord`, not a hidden bitrate flag | Minor (docs) | Docs corrected; moot after F1 |
| F5 | The picture hooks run at boot, before any card is read | Minor (by design) | Still pass-through until a card is read, and tested |

**The v0.1.0 build delivered earlier must not be used.** v0.1.1 replaces it.

## 2. Independent review

The reviewer examined the v0.1.0 source and binary. Its scratch scripts were
`emu_br.py` (bitrate), `emu_curve.py` (curve overflow) and `emu_mount.py` (card
writes). F1 was then re-checked independently in the decompile of `0x20023054`.

### Verified findings

**F1. The bitrate hook did not reach the encoder.**
* The encoder set-up `0x20023054` (`AHC_VIDEO_SetRecordModeSetBitRate`) reads the
  bitrate table at `0x2046F650` directly: `+0x50`, or `+0x140` for modes 9/10. It passes
  the value to `0x20044924(0, bps)`, which is the encoder's parameter 2. It never calls
  the hooked getter.
* In emulation with `bitrate_pct=300`, the encoder still received 8/6/4 Mbps while the
  getter reported 24/18/12.
* The getter's real consumers are the record-start space check ("Space is not enough"),
  loop-recording space reservation and old-file deletion (`0x200287D8` → `0x20023F94`),
  the record-restart path and logging.
* Consequences: with pct > 100, extra old clips were deleted, or non-loop recording
  refused to start. With pct < 100, the reservation was too small, so a clip could be
  cut off when the card filled.
* **Resolution:** the four patched words were removed (3 hooks remain), and the keys
  are now ignored with a warning. A correct version must patch the encoder set-up and
  the getter together. It must also handle the stock error path: if the encoder rejects
  a value and a debug flag is set, it loops forever. That is deferred until looks are
  validated on hardware.

**F2. The shipped curve code overflowed.** The delivered v0.1.0 binary was emulated
directly. `curve = 0:0,255:255` gave 511 of 1024 outputs out of range (up to 65026).
`128:255` and `64:0,192:255` glitched in the middle of the range. With the fix, 0
outputs are out of range and none are non-monotonic. **Resolution:** the fix is
committed. `test_extreme_curves_through_firmware` runs these curves through the
firmware's own picture code. The package builder now runs the emulated suite
against the exact release file and refuses a mismatch.

**F3. Unconditional card writes.** Every mount opened `SD:\OPENPLAY.LOG` for writing,
including with no config and with `NOFX.TXT`, without checking that the card was ready.
This device is often switched off abruptly, so a write at every power-up is an avoidable
risk to the card's file table. **Resolution:** no write unless `LOOKS.TXT` exists, `log`
is not 0, and the firmware's mount-status byte (`0x20459072`) already reads 1 or 2. It
is a non-blocking check. The stock wait loop (`0x20015B2C`) is deliberately not called,
because it can wait forever on a card that never mounts. Tested by
`test_mount_without_files_is_stock` and `test_log_only_when_opted_in_and_mounted`.

**F4. Menu byte `+0xD`.** This is `VideoPreRecord` (0 = on). The stock getter caps at
8 Mbps only for its space estimate when pre-record is on. The settings files disagree
about its default. Docs are corrected. With F1's hook gone, it no longer matters.

**F5. Boot-time calls.** The boot settings routine (`0x20067E14`, from the main task's
start-up) calls the contrast/brightness/saturation setters before any card is mounted.
Those calls reach the DLC and matrix filters. If a filter ever faulted, the device would
fail to boot before the SD updater could run. **Resolution:** the filters read one
pointer and, while it is `NULL`, call the stock driver with the stock data unchanged.
`test_passthrough_dlc_and_matrix` checks this byte for byte. The update guard checks
only `powerplay.bin`, but every other update file (`mcu.bin`, `SD_WpFat.bin`) also
powers the device off before OpenPlay's hook runs.

### Suspected (not proven) and how they were handled

| # | Concern | Handling |
|---|---|---|
| S1 | Config rewritten in place during a remount (zeroed fields for a moment) | Fixed by double buffering (D2). The reviewer found every caller in the UI task, so the race was probably not reachable anyway |
| S2 | The SD updater lays the image out using the partition table **already on the device**. If v1's table differs from v2's, v2 or OpenPlay could be written to the wrong places | The helper now compares your backup's table (NOR `0xC0–0x13F`) with v2's, in steps 2 and 6. Steps 7 and 8 refuse to continue on a mismatch without an explicit override |
| S3 | Some debug/factory picture paths (`0x20211B14`, `0x20212310`) write VIP registers without the hooks | Cosmetic: those paths would override a look. Not reachable from the normal UI as far as is known |
| S4 | A log write racing the card-indexing task at mount | Reduced by F3: writes only with LOOKS.TXT and a mounted card. Set `log = 0` to remove it |
| S5 | A stock write past the end of `.data` would now land in the payload instead of unused memory | The neighbouring array (`0x20450CC4`) is bounds-checked. No overrun found |
| S6 | The RTOS code-range check (`0x20008000–0x20297188`) does not cover the payload | Used only to print backtraces on task timeouts. Cosmetic |

### Checked and found sound

* **IPL:** it loads `(nblk−1)×4 KiB` to `0x20008000` with no checksum or size limit.
  v0.1.1 loads up to `0x20455000`, below the zeroed BSS at `0x20458000`. The IPL's own
  RAM (headers, page tables, decompression buffer) does not overlap.
* **App header:** neither the IPL nor the application reads the size field. The
  application never reads the block count.
* **Cave memory:** no stock reference into `0x20450D40–0x20458000`. The C start-up code
  zeroes only from `0x20458000`. Stacks, heap and page tables are well above.
* **Execution:** the MMU maps it cacheable, read/write and executable. Alignment
  checking is off.
* **Hook sites:**
  * The DLC caller ignores the return value.
  * The matrix tail call preserves it.
  * The SD-mount site is followed by an unconditional branch.
  * All payload functions follow the ARM calling convention, and stack use is small.
* **File calls:** made from the same UI task as stock file use. The semaphore is taken
  per call, and the data is copied by the CPU, not DMA.
* **Updates:** the update check runs before OpenPlay's hook. After any update attempt
  the device powers off, so OpenPlay never runs mid-update. OpenPlay never writes flash.
* **Container:** the update file is the same length as stock and its MD5 is valid.

## 3. Defects found during development, all fixed in v0.1.1

| # | Severity | Defect | Effect before the fix | Fix |
|---|---|---|---|---|
| D1 | High (picture), no crash | `curve_lookup` multiplied `(x − px) × dy` in signed 32 bits. Steep, long curve segments overflowed | A custom curve could produce out-of-range DLC points (1801 on a 0–1023 scale), giving a broken tone curve on screen and in recordings. Found by the editor parity test | 64-bit product (libgcc `__aeabi_ldivmod`, no hardware divide). A clamp before solarise. Regression test `test_outputs_always_in_range` |
| D2 | Medium | `fx_sd_mounted` rebuilt the live config in place. `cfg_default` zeroes it first | A hook running in another task during a mount could see a half-built config (bitrate 0, gamma 0). That meant one wrong picture update, or a wrong space estimate in v0.1.0 | Double-buffered config: parse into the spare buffer, then publish with one aligned pointer store after a `dmb` barrier. Hooks read the pointer once per call |
| D3 | Low | The DLC/matrix filters and the mount-time re-apply shared one work buffer | If both ran at once, one could send the other's half-written curve | Separate buffers for the filters and for the re-apply |

Residual, accepted: if a firmware picture update interrupts the copy of the stock
DLC struct while a card is being mounted, the re-apply can send one mixed curve. The
next picture-setting change or card mount corrects it. A lock would need the RTOS
mutex API, which has not been reverse-engineered, so the risk is accepted.

## 4. What remains unproven

* That the VIP drivers can be called safely from the SD-mount task on real hardware.
  The firmware itself calls them from the settings and reset paths. START-HERE stage D
  tests it.
* Official v2 on your board (`RESEARCH.md` §7). Stage B makes this recoverable.
