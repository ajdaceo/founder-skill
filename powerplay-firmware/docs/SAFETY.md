# Safety, backups and recovery

Read this before installing anything. **Nothing in this project has been run on a
real PowerPlay yet.** All testing so far is static analysis, emulation and an
independent code audit (`TESTING.md`, `AUDIT.md`).

**Rule: no firmware, stock or OpenPlay, is installed until an SPI programmer has
read your flash chip twice with identical results** (`RECOVERY.md` §3; helper step
[6]). The Windows helper enforces this.

## 1. How the device boots, and why it matters

```
power on → IPL (NOR 0x2000) → loads the application (NOR 0xD000) → app mounts SD
                                                                   └→ SD update check (powerplay.bin)
```

The SD-card updater lives inside the **application**. The IPL does not have it.
So **if a modified application crashes before the SD card is mounted, the device
cannot reflash itself from SD.** Recovery then needs an external SPI programmer
(`RECOVERY.md`). This also applies to the official v2 update, because it rewrites the
boot loader too.

How OpenPlay is designed around this:

* **Before the first SD mount, OpenPlay changes nothing.** The DLC/matrix
  filters pass values straight through until a card has been
  read. The emulator confirms the output is byte-identical to stock (`test_passthrough_*`).
* All new behaviour starts in `fx_sd_mounted`. That runs *after* the stock update,
  NOR-dump and MCU checks, and it does nothing while `powerplay.bin` is on the card.
  A bad `LOOKS.TXT` can therefore never stop you reflashing.
* Effects live in RAM only. Remove `LOOKS.TXT` (or add `NOFX.TXT`) and reboot,
  and the device behaves as stock.
* The payload sits in DRAM that the stock firmware never uses. The IPL loads it
  because the app header's block count grows from 0x44A to 0x44E, still below the
  first byte the firmware zeroes. The page tables map this range RW and executable.
* The builder refuses any base image except the exact stock file. It checks every
  replaced instruction before patching.

**Residual risks** (things emulation cannot prove):

1. A hardware-level difference between v1 (your current firmware) and the v2
   base, for example a different IPL. The updater rewrites the IPL from the v2
   image too, exactly as the official v2 update does. That is why you install
   official stock v2 first (INSTALL step 2).
2. Calling the VIP drivers from the SD-mount context (re-applying a look) on
   real hardware. This affects only cards carrying `LOOKS.TXT`, so it is recoverable
   by removing the file.
3. With `LOOKS.TXT` present, OpenPlay writes `OPENPLAY.LOG` to the card each time the
   card is read. Pulling the power at that exact moment could damage the card's file
   table, as with any write. Set `log = 0` once you no longer need the log. With no
   `LOOKS.TXT`, nothing is ever written.
4. Power loss **during** any firmware update (stock or OpenPlay) can leave the
   NOR half-written. Use a charged battery and do not interrupt the update.

## 2. Make a full backup first (no tools needed)

The Windows helper does steps 1–3 and 6–7 for you (menu [1] and [2]).

The stock application has a built-in NOR dump (`FIRMWARE_FORMAT.md` §4). It was
confirmed in the v2 image. **Whether v1 0001.0032.0055 has it is unknown.**

1. Use a FAT32 microSD card (≤ 32 GB) with at least 16 MB free.
2. Create an **empty** file named `DumpNor2SD.bin` in the root of the card. On Windows:
   right-click → New → Text Document, then rename it, including the extension.
3. Make sure `powerplay.bin` is **not** on the card.
4. Insert the card and power on. The device copies the NOR to that file, then
   deliberately **freezes**.
5. Wait 2 minutes, then power off. Hold the power button about 10 s. If it will not turn
   off, disconnect or run down the battery.
6. On the PC, `DumpNor2SD.bin` should now be **8,388,608 bytes**. Copy it somewhere
   safe, in two places. Rename it, e.g. `powerplay_v1_0032_0055_nor.bin`.
7. **Delete `DumpNor2SD.bin` from the card**, or the device will dump and freeze on
   every boot.

If the file is still 0 bytes, your v1 firmware lacks this feature. You can still
proceed, but the only full backup would then be an SPI-programmer read (§4, level 3).

`python3 tools/ppfw.py pack powerplay_v1_nor.bin powerplay.bin` turns a dump into an
installable update file that restores v1, via the same SD procedure. This is untested.

## 3. Versioned files to keep

| File | Source | Purpose |
|---|---|---|
| `My-Backups\PowerPlay-original-NOR-*.bin` | Your device (§2, helper [2]) | Full original backup (v1 + your settings) |
| `My-Backups\PowerPlay-programmer-read-*.bin` | SPI programmer (helper [6]) | Proven backup; the one to write back if the device will not boot |
| `powerplayv2_0032_01.zip` | ImmersionRC website | Official stock v2, the patch base and the revert target |
| `Firmware-OpenPlay/powerplay.bin` + `openplay-manifest.json` | Windows package or `tools/build.py` | The modified build. The manifest lists every change |

## 4. Recovery ladder

| Level | Situation | Action |
|---|---|---|
| 0 | A look is wrong or ugly | Edit `LOOKS.TXT`, set `active = none`, or add an empty `NOFX.TXT`, then reboot |
| 1 | Anything odd, device still boots | Copy **stock** `powerplay.bin` to the card and power on. Standard update; there is no version check, so going back is allowed |
| 2 | Device boots but crashes when a card is inserted | Power on **without** a card, then insert a card that holds only stock `powerplay.bin`. If it still fails, try a freshly formatted card with only that file |
| 3 | No boot at all | SPI programmer (CH341A with 3.3 V logic + SOIC-8 clip) writes **your own** read back to the chip. Full procedure, and what to do if the clip will not read reliably: `RECOVERY.md`. Never write `powerplay.bin` (a container) or `nor.bin` (lacks your settings area) |
| 3b | Alternatives to 3 (unverified) | Desoldering the chip; Mercury5 I2C ISP over the PM_UART pins; SD/UART boot straps (`RECOVERY.md` §5) |
| — | UART console | 3.3 V TTL pads give the `UART>` shell and boot logs. Very useful for diagnosis; pinout not yet identified |

Level 3 is the worst case. Because the programmer read is proven *before* any flash,
even a full brick is a half-hour fix rather than a loss.
