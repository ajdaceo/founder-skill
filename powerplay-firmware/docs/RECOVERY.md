# Recovery: getting a PowerPlay back if it will not boot

**Rule: do not install any firmware, stock or OpenPlay, until step 6 of the
helper says `RECOVERY PROVEN`.** That means an SPI programmer has read your
flash chip twice, giving identical, valid results. If a programmer can read the
chip reliably, it can also write it.

## 0. Without opening the case or buying anything?

**Short answer: not for a PowerPlay that no longer starts.** These are the options
investigated (December 2026), using the boot loader's code, the public Mercury5 SDK
and the linux-chenxing hardware notes:

| Route | Needs | Verdict |
|---|---|---|
| SD-card updater | The application must start | Works only while the firmware still starts. That is the case this section is about |
| Boot loader SD path (loads an `RTK…` file from the card) | Boot strap value `0x4000` at power-on | The strap is read from hardware pins. **No button or file selects it** |
| Boot ROM SD / USB / UART boot | Strap pins = the flash chip's own SPI lines held high or low at power-on | **Case open.** For SD boot: flash data-out held low during power-on (tweezers or a wire, no purchase). The card image format is unverified |
| Boot loader "Keyin for ICE load" | 3.3 V serial console pads | **Case open**, plus a USB-serial adapter or a Raspberry Pi/Arduino you already own |
| I2C ISP (flash access through the PM_UART pins) | Same pads, I2C adapter (a Raspberry Pi works) | **Case open**. Proven on other Mercury5 boards, not on this one |
| USB-C | — | Stock v1 has no USB data function at all (Quick Start Guide). USB boot is another strap mode |

So every route that can repair a PowerPlay which no longer starts needs the case
opened. The ones needing nothing bought are the SD-boot strap and, if you own a
Raspberry Pi, the I2C ISP route. Neither has been tried on a PowerPlay, so neither is
"proven".

**What can be done without either, to make recovery unlikely to be needed:**

1. **Colour test first** (the test kit). If looks don't reach recordings, nothing is
   ever flashed.
2. **Keep your own v1.** The test kit's backup round saves the complete original
   firmware, if v1 has the feature (v2 does).
3. **Build OpenPlay on your own v1 instead of v2.** Installing official v2 rewrites the
   boot loader with ImmersionRC's "beta" version. That is the single largest unknown.
   With your v1 backup, OpenPlay can be ported to v1: the update then writes back your
   own, byte-identical boot loader and changes only the application. Inside the
   application, OpenPlay's only code that runs before the SD updater is a pass-through
   that is proven byte-identical to stock in emulation. A failure after that point is
   fixed with the SD card. Estimated porting effort: 1–2 days, using the existing tools.
4. **Charged batteries for any update.** Power loss mid-update is the one failure no
   software design can prevent.

The programmer route below stays the only proven repair. It needs the case opened
(screws only), the batteries removed, and about A$20–30 of hardware.

## 1. Why the SD card is not a recovery method

```
power on → IPL (boot loader, NOR 0x2000) → application (NOR 0xD000) → mounts SD → checks for powerplay.bin
```

The SD-card updater is part of the **application**, not the boot loader. If the
application does not start, nothing ever looks at the card. That can happen after
a bad OpenPlay build, a v2 incompatibility with your board, or power loss during
an update. Then the only dependable fix is to write the flash chip directly.

OpenPlay is built to make that unlikely. Until a card has been read, every hook
passes stock values through (proven byte-identical in emulation), and all new
behaviour starts *after* the stock update check. But "unlikely" is not "proven on
your hardware", so the programmer comes first.

## 2. What to buy (roughly A$20–30 online)

| Item | Notes |
|---|---|
| **CH341A USB programmer with 3.3 V logic** | The common black "CH341A" board drives its data pins at **5 V**, which can damage a 3.3 V flash chip. Buy a version advertised with a **3.3 V / 5 V switch or jumper** ("CH341A Pro", "v1.7"), or one sold as "3.3V modified". Set it to 3.3 V |
| **SOIC-8 test clip with cable** | Usually sold in the same kit ("CH341A + SOP8 clip"). Lets you read the chip without desoldering |
| Small Phillips screwdriver, phone camera | To open the case and photograph the board |

Software (Windows, free):
* **NeoProgrammer** (recommended; it has a large chip database and auto-detect).
  It ships with, or links to, the WCH `CH341PAR` driver. Install that driver first.
* Alternative: **AsProgrammer**.

These programs come from community sites, not a vendor store. Scan the download
before running it.

## 3. Prove recovery (reads only; nothing is written)

1. Power off and unplug all cables (USB-C, video).
2. **Pop out both batteries** (the clip must never be attached while the board has
   power). Open the case and photograph both sides of the board. Find the
   **8-pin flash chip** (8 MiB / 64 Mbit). Typical markings: `25Q64`, `W25Q64`,
   `GD25Q64`, `MX25L64`, `XM25QH64`, `EN25QH64`. It is usually near the main
   processor. Note the dot or notch marking **pin 1**.
3. Attach the clip so that the **red wire is on pin 1**. Press it on squarely: all
   8 contacts must sit on the 8 legs.
4. Plug the programmer into the PC and start NeoProgrammer. Click **Detect**.
   It should name an 8 MiB (64 Mbit) chip. If it says "unknown" or reads all
   `FF`/`00`, re-seat the clip (§5).
5. Click **Read**. Save the result as `read1.bin`.
6. **Unplug the programmer, remove the clip, re-attach it**, then Read again and save
   `read2.bin`. Re-seating proves the result does not depend on one lucky contact.
7. Run the helper, choose **[6]**, and give it both files. It checks:
   * each file is exactly 8,388,608 bytes;
   * each starts with the `MCR5` header and has the application header at `0xC000`;
   * neither is blank (all `FF` or all `00`);
   * the two reads are **identical**;
   * how they compare with the SD-card backup from step 2 (if you made one).

   On success it saves the read in `My-Backups` and prints **RECOVERY PROVEN**.
   Steps 7 and 8 refuse to run until this has happened.
8. Copy the `My-Backups` folder to a second place (USB stick or cloud storage).

Small differences between the SD-card backup and the programmer read, inside
`0x738000–0x7B8000`, are normal. That is where settings are stored, and they change
on every boot. Differences anywhere else need explaining before you go on.

## 4. Restoring a device that does not boot

Use **your own** programmer read (`My-Backups\PowerPlay-programmer-read-*.bin`) or
your SD backup (`PowerPlay-original-NOR-*.bin`).

> **Never write `powerplay.bin` with a programmer.** It is an update container with a
> 32-byte header, and the chip needs a raw image. Writing it gives a dead device.

1. Remove both batteries and all cables. Attach the clip (red wire on pin 1).
2. NeoProgrammer: **Detect**, then **Open** your backup file.
3. **Erase**, then **Write**, then **Verify**. All three must report success. NeoProgrammer
   can also do "Erase + Write + Verify" in one go.
4. Remove the clip, put the batteries back, and power on. You are back to exactly the
   firmware and settings you had when the read was taken (v1 0001.0032.0055 if you
   read it before step 7).

Once it boots again, the normal SD updater works for any later change.

## 5. If the reads fail or differ

Reading a chip while it is still soldered to the board ("in-circuit") usually
works, but the programmer also powers part of the board through the chip's supply
pin. That can let the processor wake up and fight for the chip. Try in this order:

1. Re-seat the clip. Clean the chip legs with isopropyl alcohol. Check that the red
   wire is on pin 1.
2. Use a short USB cable plugged straight into the PC, not through a hub.
3. In NeoProgrammer, choose the chip model manually (from the marking) and lower the
   SPI speed if the option is offered.
4. Read three times. If two reads match and the third differs, the clip is marginal:
   keep re-seating until two consecutive reads match.
5. If reads are never identical, **stop**. Do not install any firmware. Options,
   from easiest to hardest:
   * **Desolder the chip** and read it in the programmer's socket (needs hot air or a
     skilled friend; any phone-repair shop can do it in minutes). This is the most
     reliable method of all.
   * **MStar/SigmaStar I2C ISP.** Mercury5 chips (this PowerPlay's processor family)
     have a factory programming port. It is reached over the two `PM_UART` pins through
     an I2C adapter (slave address `0x49`, unlocked with the string `MSTAR`).
     Open-source tools support it: flashrom's `mstarddc_spi` programmer, OpenIPC
     *snander* / *microsnander*, and the linux-chenxing ISP notes. It needs the UART
     pads to be found on the board first. **Not tested on a PowerPlay.**
   * **Boot straps.** Mercury5 can be strapped to boot from SD/UART/USB using pins of
     the PM SPI bus. The straps on this board are not identified. **Research only.**

## 6. Firmware-level recovery (only while the device still boots)

| Situation | Fix |
|---|---|
| A look is wrong or ugly | Helper **[N]** (NOFX.TXT) or **[C]**, then reboot |
| Anything odd, device boots | Helper **[7]**: reinstall stock v2. The updater has no version check, so this always works while it boots |
| Boots, but crashes as soon as a card is inserted | Power on **without** a card, wait for the live view, then insert a card holding only stock `powerplay.bin` |
| Want v1 back | Programmer write of your own read (§4). Writing a backup via the SD updater is possible in principle (`tools/ppfw.py pack`) but untested, so prefer the programmer |

## 7. Facts this relies on, and how sure we are

| Fact | Status |
|---|---|
| The updater checks only the `AITS` tag, an MD5 and the size, with no version check | Verified in the v2 code (`0x20065C08`) |
| The IPL does not check the application's integrity | Verified in the IPL code |
| `DumpNor2SD.bin` makes a full 8 MiB backup | Verified in the v2 code. It is a standard Mercury5 SDK feature, so v1 **very likely** has it. Your step 1 settles it |
| A CH341A can read and write this chip in-circuit | **Typical but not verified on this board.** Step 6 proves it on your unit |
| I2C ISP and boot straps | From public Mercury5 documentation. **Not verified on a PowerPlay** |
