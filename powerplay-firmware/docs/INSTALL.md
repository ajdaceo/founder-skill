# Building and installing OpenPlay

**Windows users: use the ZIP package and follow its `START-HERE.html`.** It does
everything below, including the checks. This page is the manual and from-source route.

**Do not install anything until a programmer read of the flash chip has been proven
(`RECOVERY.md` §3).** Each step below is reversible through the SD card as long as
the device still boots. If it does not boot, only the programmer can fix it.

## 1. Get the official stock firmware

Download ImmersionRC's **PowerPlay v2 0032.01** firmware (`powerplayv2_0032_01.zip`)
from the ImmersionRC website (PowerPlay downloads page). Inside is `powerplay.bin`:

* size 8,133,462 bytes
* SHA-256 `efea521a9413a7db880700b5e6173b7d390c046be023580fdceeccae04475c54`

Windows check: `certutil -hashfile powerplay.bin SHA256`.

The vendor file is not redistributed here; OpenPlay is built from your own copy.

## 2. Install stock v2 first

Your unit runs v1 0001.0032.0055. Installing the official v2 first means:
* the device is on the exact base OpenPlay is built from;
* the SD update path is proven on your unit with a vendor file;
* if anything later goes wrong, "go back to stock v2" is a known-good state.

1. Format the microSD card **in the PowerPlay** (FAT32, ≤ 32 GB recommended).
2. Copy stock `powerplay.bin` to the root of the card.
3. Charge the battery. Insert the card and power on. The screen shows update progress.
   **Do not power off** until it finishes (allow up to 10 minutes).
4. Remove `powerplay.bin` from the card, reboot, and check that video and recording work.

## 3. Build OpenPlay

On Linux, or on Windows under WSL (Ubuntu):

```sh
sudo apt install gcc-arm-none-eabi make python3 python3-pip
pip install pyelftools unicorn          # unicorn is only needed for the tests
git clone <this repository> && cd powerplay-firmware
python3 tools/build.py --base /path/to/stock/powerplay.bin --out build/powerplay.bin
```

The build prints a manifest (also written to `build/powerplay.manifest.json`) that
lists every changed word. The reference build of v0.1.1 has SHA-256
`5517e0f35d0a3d43347c354db51d4553d9758c6b0f30ee1a38e3e1d4ada3b119`.
Rebuilding with arm-none-eabi-gcc 13.2.1 reproduces it. Other compiler versions give a
different but equivalent payload.

Run the tests (Node.js is needed for the editor parity tests):

```sh
PP_STOCK_BIN=/path/to/stock/powerplay.bin sh tests/run_all.sh
```

Build the Windows package from the vendor ZIP (needs `pip install markdown`):

```sh
python3 tools/make_package.py --stock-zip /path/to/powerplayv2_0032_01.zip
```

## 4. Install OpenPlay

1. Copy `build/powerplay.bin` to the root of the card (same name as the stock file).
   Use a card **without** `LOOKS.TXT` for this first install.
2. Power on and let the update finish, exactly as in step 2.
3. Delete `powerplay.bin` from the card and reboot.
4. Record a short clip: it should behave exactly like stock. With no `LOOKS.TXT`,
   OpenPlay writes nothing to the card, so there is no log yet.
5. **Check that it is alive:** add `LOOKS.TXT` (§5) and reboot. The card should then
   contain `OPENPLAY.LOG` starting `OpenPlay 0.1.1`.

## 5. Use looks

Copy `sdcard/LOOKS.TXT` to the root of the card, edit `active = …`, and insert the
card (or reboot). `OPENPLAY.LOG` reports the active look and any lines it did not
understand. See `LOOKS.md` for every setting.

## 6. Revert

* Effects off: add an empty `NOFX.TXT`, set `active = none`, or remove `LOOKS.TXT`.
* Back to stock firmware: repeat step 2 with the stock `powerplay.bin`.
