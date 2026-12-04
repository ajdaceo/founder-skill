# PowerPlay (white) firmware format

Reverse-engineered from the stock ImmersionRC image `powerplayv2_0032_01.zip` →
`powerplay.bin` (8,133,462 bytes, SHA-256
`efea521a9413a7db880700b5e6173b7d390c046be023580fdceeccae04475c54`, version
`0002.0032.0001`). Every statement below was verified against that file. The
`tools/ppfw.py` round-trip (unpack → pack) reproduces it byte for byte.

## 1. Update container (`powerplay.bin` on the SD card)

| File offset | Size | Content |
|---|---|---|
| `0x00` | 4 | ASCII `AITS`. The updater prints it as `SD BIN TAG %c%c%c%c` |
| `0x04` | 4 | `u32 1`: container version (`SD BIN Ver %04x`) |
| `0x08` | 8 | zero |
| `0x10` | 16 | **MD5(`"VDRAC999"` ‖ NOR image)**. The updater prints `Check MD5`, or `FILE Corruption` on mismatch |
| `0x20` | rest | raw SPI-NOR image, written to flash from offset 0 |

The salt `VDRAC999` sits as a literal string inside the updater
(`SDUpdateReadBinFile`, app `0x20065C08`). The digest was confirmed by
recomputing it. It is an integrity check only, with no signature and no
per-device key. Building a valid container is the vendor's own documented
update path, so no licensing or activation is involved.

## 2. NOR image layout (8 MiB SPI NOR)

| NOR offset | Size | Content |
|---|---|---|
| `0x000000` | 0x20 | `MCR5` directory header |
| `0x0000C0` | 16×n | Partition table: `{start_sector, nsect, type, nsect}` with 512-byte sectors |
| `0x001000` | 0x20 | `MCR5` stage header → IPL: 11 × 4 KiB blocks from block 2, 0x9708 bytes |
| `0x002000` | 0x9708 | **IPL**: first-stage loader, ARMv7 (A32 entry plus Thumb-2 body), enables VFP |
| `0x00C000` | 0x20 | `MCR5` stage header → APP: 0x44A blocks from block 0xD, 0x448D14 bytes |
| `0x00D000` | 0x448D14 | **Main application**: raw ARM image, **load address `0x20008000`** (DRAM) |
| `0x570000` | 0xB8000 | FAT12 `SF:0:` resources: UI JPEGs, WAV sounds, `MenuSetting_Default.bin`, `www/` |
| `0x628000` | 0x110000 | FAT `SF:1:` defaults: `defset.txt`, `defnetconf.txt`, `TestResult.bin` |
| `0x738000` | 0x40000 | FAT `SF:2:` user settings: `useset.txt`, `MenuSetting.bin`, `SFActiveNum.txt` |
| `0x778000` | 0x40000 | FAT `SF:3:` mirror of SF:2 |
| `0x7B8000` | 0x8000 | type 1 (raw), mostly empty |
| `0x7C0000` | 0x1C00 | type 1 (raw), mostly empty. The update file is truncated before its end |

The app load address was established statistically: 10,193 literal words
resolve to string starts at base `0x20008000`, against fewer than 530 for any
other candidate. The vector table at the image start (`ldr pc,[pc,#0x78]` × 8)
points into the image at that base.

## 2a. IPL boot behaviour (decompiled; IPL "Ver = 1.36", runs from SRAM at `0xA0000000`)

The boot-strap register `0x1F0071C0 & 0xF03C` selects the boot source:

| Strap | IPL path | Behaviour |
|---|---|---|
| `0x20` | `[NOR]` (normal) | Reads the `MCR5` headers (`dir` → `IPL` → `APP`). Each header gives `next = off + (nblk << shift)`. It loads `(nblk-1) << shift` bytes from `start_blk << shift` to `0x20008000`. If the payload starts with the XZ magic `FD 37 7A 58 5A 00`, it is decompressed instead. |
| `0x4000` | `[SD]` | Inits SD and FAT, loads a file whose name involves `RTK` to `0x20A00000`, XZ-decompresses or copies it to `0x20008000`, then jumps. **This is a hardware-strap recovery route.** |
| other | `[UDF]` | Undefined. |

Before jumping, the IPL polls the UART for ~130 ms ("Keyin for ICE load"). A
keypress halts it for JTAG/ICE loading. **The IPL performs no checksum or
signature check of the application.** Header field roles (`u32[8]`):
`[0]="MCR5"`, `[1]` flags (bit0 = valid), `[2]` = block shift (12 → 4 KiB),
`[3]` = nblk (header block plus payload blocks), `[4]` = start block, `[5]` = byte
size (used by the updater), `[7]` = 1.

## 2b. RAM map of the application (from the reset handler and C runtime)

| Range | Use |
|---|---|
| `0x20008000–0x20450D14` | Loaded image (code + rodata + data) |
| `0x20450D14–0x20458000` | **Unused gap: loaded by IPL if `nblk` is raised, never zeroed, no references. ≈29 KiB code cave** |
| `0x20458000–0x20662480` | ZI/BSS (zeroed at start-up by `0x202378F0`) |
| `0x20662480–0x2066B080` | Mode stacks (IRQ/FIQ/ABT/UND/SYS/SVC) |
| `0x2066C000` | MMU first-level translation table |

## 3. Platform identification

| Evidence | Conclusion |
|---|---|
| `AITS`, `MCR5`, `AITLOGO`, `AHC_*`/`MMPS_*`/`MMPF_*` APIs | Alpha Imaging Technology "car-DV" SDK (AIT was absorbed into MStar) |
| Build path `build/316d_32_128_msw/out/*.c`, `drv_scl_*`, `MsOS_rtk.c`, `rtk*.c`, writes to `0x1F2008xx` (MStar RIU) | MStar RTK RTOS (no Linux) on an MStar SoC. The `316d` build tag is misleading on its own |
| `MV5_CarDV_SDK`, `Mercury5` strings in the app; IPL banner `Chip: M5U` | **SigmaStar/MStar Mercury5** (SSC833x car-DV family), single Cortex-A7 with NEON/VFP. Earlier drafts said MSC316D ("Infinity"); that was wrong |
| `SD:\SD_8339.bin` in the updater | Updater code shared with the MStar "8339" car-DVR line |
| `tvp5150_cus_camsensor_*`, `pCus_BT656_GetSrcType` | **TI TVP5150** composite decoder → BT.656 into the SoC |
| Capture setup PAL 720×288 and NTSC 720×240 (`0x20008270`) | Captures **fields**. Recordings are field-woven 720×576i / 720×480i |
| `mcu.bin`, `MCU IAP ...` | A separate power/button MCU, field-updatable over IAP from the app |
| `Yasin ...` debug prints | Built by an ODM (developer tag "Yasin") on the AIT/MStar reference |

The black "PowerPlay SE / Gen2" models use a **different** SigmaStar Linux
platform (`SigmastarUpgradeSD.bin`, `cardv` ELF). Tools and patches for those
units do **not** apply to the white model, and the reverse is also true.

## 4. On-device SD hooks (from the SD-mount event handler, app `0x20068328`)

When an SD card mounts (event `0xCD`, at boot or on insertion), the app runs these checks in order:

1. `SD:\powerplay.bin` present → enter `MenuStateSDUpdateMode` → verify the
   container and write the NOR. The user area and write-protected ranges are
   skipped (`Without Userarea`, `WpSkip`).
2. Otherwise, if `SD:\DumpNor2SD.bin` is present → **dump the entire SPI NOR into that file**,
   print `dump spi nor success!`, then **halt** (`b .` at `0x20064D24`).
   This gives a full-device backup with no tools.
3. `SD:\mcu.bin` / `SD:\SD_WpFat.bin` / `SD:\SD_WpData*.txt` → MCU and protected-area updates.
4. `SD:\autotestled.txt` → LED self-test. `SD:0:\usercfg.txt` → user settings overlay.

**Recovery implication:** the SD updater lives in the *application*, not in
the IPL. An application that crashes before the SD-mount event is handled
cannot reflash itself from SD. Every patch in this project is therefore
designed so that the update path runs before any new code is entered (see
`docs/SAFETY.md`), and the last-resort recovery is an external SPI programmer.

## 5. Debug UART shell

The app contains a `UART>` command shell with: register read/write
(`HexAddr [value]`), memory dump and fill, TVP5150 ("sensor") and LCD register
read/write, `ispinfo` and `dump 256 registers`. Physical access to the UART
pads (3.3 V TTL) would allow live register experiments without flashing.
