# Audit: boot failure, memory corruption and recording stability

This audit covers OpenPlay v0.1.1 against stock 0002.0032.0001. It asks three
questions: can the patched image fail to boot, can the payload corrupt memory, and
can it destabilise recording? It combines two reviews:

* **Independent review (§2).** A separate reviewer re-derived every claim from the
  stock binary, without relying on this project's notes. It used its own
  disassembly and emulation scripts.
* **Defects found during development (§3).** These came from the editor parity tests
  and a concurrency review.

Everything here is static analysis or emulation. No finding has been checked on a
real PowerPlay.

## 1. Summary

<!--SUMMARY-->

## 2. Independent review

<!--INDEPENDENT-->

## 3. Defects found during development, all fixed in v0.1.1

| # | Severity | Defect | Effect before the fix | Fix |
|---|---|---|---|---|
| D1 | High (picture), no crash | `curve_lookup` multiplied `(x − px) × dy` in signed 32 bits. Steep, long curve segments overflowed | A custom curve could produce out-of-range DLC points (1801 on a 0–1023 scale), giving a broken tone curve on screen and in recordings. Found by the editor parity test | 64-bit product (libgcc `__aeabi_ldivmod`, no hardware divide). A clamp before solarise. Regression test `test_outputs_always_in_range` |
| D2 | Medium (recording) | `fx_sd_mounted` rebuilt the live config in place. `cfg_default` zeroes it first, so for a few microseconds `bitrate_pct` was 0 | If the encoder task queried the bitrate during a card mount, it could get a wrong bitrate, or a look could be half-applied for one frame | Double-buffered config: parse into the spare buffer, then publish with one aligned pointer store after a `dmb` barrier. Hooks read the pointer once per call |
| D3 | Low | The DLC/matrix filters and the mount-time re-apply shared one work buffer | If both ran at once, one could send the other's half-written curve | Separate buffers for the filters and for the re-apply |

Residual, accepted: if a firmware picture update interrupts the copy of the stock
DLC struct while a card is being mounted, the re-apply can send one mixed curve. The
next picture-setting change or card mount corrects it. A lock would need the RTOS
mutex API, which has not been reverse-engineered, so the risk is accepted.

## 4. What remains unproven

* That the VIP drivers can be called safely from the SD-mount task on real hardware.
  The firmware itself calls them from the settings and reset paths. START-HERE stage D
  tests it.
* Encoder and SD-card behaviour above 8 Mbps. This stays off unless you set it.
* Official v2 on your board (`RESEARCH.md` §7). Stage B makes this recoverable.
