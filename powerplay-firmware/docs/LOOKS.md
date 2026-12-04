# LOOKS.TXT reference

`LOOKS.TXT` is a plain text file in the root of the SD card. Notepad is fine:
Windows line endings and the UTF-8 marker are handled. OpenPlay reads it every time
the card is mounted (at power-on, or when the card is inserted). It applies the
active look on top of the device's own BRIGHTNESS / CONTRAST / SATURATION settings.

```ini
active = cinema          # a look name, its number (1 = first), or none

[system]
bitrate_pct = 100        # scale the firmware's bitrate table, 50..300 (100 = stock)
bitrate_max_kbps = 0     # ceiling in kbit/s, 0 = stock 8000, max 24000
log = 1                  # write OPENPLAY.LOG on each mount

[cinema]
saturation = 85
contrast = 20
out_black = 10
```

* Up to 12 looks. Names up to 15 characters, case-insensitive.
* `#` or `;` starts a comment. Unknown keys and bad values are skipped and counted in
  `OPENPLAY.LOG` (`warnings=`, with the first bad line number).
* Values outside a range are clamped to it.
* Without `active`, the first look is used.

## Look settings

All settings default to "no change". Stages run in the order listed.

| Key | Range | Effect |
|---|---|---|
| `exposure` | −300…300 | Gain in 1/100 EV (100 = one stop brighter) |
| `black` / `white` | 0…255 | Input levels: values at or below `black` become black, values at or above `white` become white |
| `gamma` | 20…500 | Mid-tone gamma ×100. >100 brightens mid-tones, <100 darkens |
| `contrast` | −100…100 | S-curve around mid-grey. Negative flattens |
| `curve` | `x:y, …` | Up to 8 points in 0…255, piecewise linear. Endpoints (0,0)/(255,255) are implied |
| `out_black` / `out_white` | 0…255 | Output levels: lifts blacks (fade) and caps whites |
| `posterize` | 0, 2…32 | Number of luma bands |
| `solarize` | 0…255 | Inverts luma above this threshold. **Experimental** |
| `invert` | 0/1 | Luma negative. **Experimental** |
| `saturation` | 0…200 | Colour intensity in % (0 = black and white) |
| `chroma_a` / `chroma_b` | 0…200 | Individual gain of the two chroma channels (tint). **Experimental**: which channel is U and which is V is not yet confirmed on hardware |

The luma stages reshape the hardware's 64-point tone curve (DLC). That gives
smooth, zero-cost processing, but it means:

* effects act on brightness only, plus the overall colour intensity. Per-colour
  effects (keep only red, thermal colouring) are not possible with these two
  blocks (see `RESEARCH.md` §3);
* the hardware may refuse or smooth curves that go down as well as up (`solarize`,
  `invert`, extreme `curve`s). If one shows no effect on screen, that is why.

## Example looks (`sdcard/LOOKS.TXT`)

The output level (0–255) for nine evenly spaced input levels. These are computed
by the actual payload code, with stock BRIGHTNESS and CONTRAST at 50:

| Look | 0 | 32 | 64 | 96 | 128 | 159 | 191 | 223 | 255 | Saturation |
|---|---|---|---|---|---|---|---|---|---|---|
| natural | 0 | 31 | 63 | 95 | 127 | 159 | 191 | 223 | 255 | 100 |
| cinema | 10 | 36 | 66 | 99 | 132 | 166 | 198 | 229 | 255 | 85 |
| punch | 0 | 25 | 56 | 91 | 127 | 164 | 199 | 230 | 255 | 135 |
| crush | 0 | 2 | 32 | 68 | 109 | 151 | 191 | 227 | 255 | 110 |
| fade | 30 | 57 | 82 | 105 | 127 | 150 | 173 | 198 | 225 | 75 |
| mono | 0 | 27 | 59 | 92 | 127 | 162 | 196 | 228 | 255 | 0 |
| noir | 0 | 7 | 35 | 72 | 114 | 157 | 197 | 232 | 255 | 0 |
| bleach | 0 | 23 | 54 | 89 | 127 | 165 | 201 | 232 | 255 | 45 |
| dream | 16 | 66 | 100 | 129 | 155 | 181 | 205 | 230 | 255 | 90 |
| poster | 0 | 51 | 51 | 102 | 102 | 153 | 204 | 204 | 255 | 100 |
| solar | 0 | 31 | 63 | 95 | 127 | 159 | 64 | 32 | 0 | 100 |
| negative | 255 | 224 | 192 | 160 | 128 | 96 | 64 | 32 | 0 | 100 |

These are starting points chosen numerically. They have not been judged on real
footage yet.

## Bitrate

The firmware picks a bitrate from its own table (about 3.8–7.7 Mbps at 30 fps, by
resolution and quality). Unless a hidden menu flag is set, it caps the result at 8 Mbps.
`bitrate_pct` scales the table value. `bitrate_max_kbps` replaces the 8 Mbps
cap. Only the main recording stream is affected. Example: `bitrate_pct = 150` with
`bitrate_max_kbps = 12000` turns 7.68 Mbps into 11.52 Mbps.

**Untested on hardware.** Raise it in steps (12000, 16000, 20000). After each step
check a 5-minute recording for dropped frames or stutter, and use a fast (V30/U3) card.

## NOFX.TXT and OPENPLAY.LOG

* An empty `NOFX.TXT` in the root turns all effects and bitrate changes off.
* `OPENPLAY.LOG` is rewritten on every mount (unless `log = 0`) with the version,
  the active look, warnings, the bitrate settings and the last bitrate the
  firmware asked for. It is the quickest way to confirm what the device is doing.
