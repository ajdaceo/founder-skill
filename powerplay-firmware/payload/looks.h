/*
 * OpenPlay looks engine: portable, integer-only, no firmware dependencies.
 * It is compiled into the payload and also natively for host unit tests.
 */
#ifndef OPENPLAY_LOOKS_H
#define OPENPLAY_LOOKS_H

#include <stdint.h>

#define LOOK_MAX        12
#define LOOK_NAME_MAX   16
#define CURVE_PTS_MAX   8
#define CFG_TEXT_MAX    4096

/* Stock bitrate ceiling applied by the firmware when menu byte +0xD is 0. */
#define STOCK_BITRATE_CAP   8000000u
/* OpenPlay never lets a configured ceiling exceed this value. The 6 MB
 * bitstream ring buffer gives about 2 s of headroom at this rate. */
#define HARD_BITRATE_CAP    24000000u

struct look {
    char    name[LOOK_NAME_MAX];
    /* chroma (hardware colour matrix) */
    int16_t saturation;   /* percent, 0..200, 100 = unchanged                  */
    int16_t chroma_a;     /* percent, 0..200, per-channel gain (experimental)  */
    int16_t chroma_b;     /* percent, 0..200, per-channel gain (experimental)  */
    /* luma (hardware 64-point DLC tone curve) */
    int16_t exposure;     /* 1/100 EV, -300..+300                              */
    int16_t black;        /* input black point 0..254                          */
    int16_t white;        /* input white point 1..255                          */
    int16_t gamma;        /* x100, 20..500, 100 = linear, >100 brightens mids  */
    int16_t contrast;     /* -100..100, S-curve around mid-grey               */
    int16_t out_black;    /* output black (fade/lift) 0..255                   */
    int16_t out_white;    /* output white (ceiling) 0..255                     */
    int16_t posterize;    /* 0 = off, else 2..32 luma levels                   */
    int16_t solarize;     /* 0 = off, else threshold 1..255 (experimental)     */
    int16_t invert;       /* 0/1 luma negative (experimental)                  */
    uint8_t ncurve;       /* explicit curve points, applied after contrast     */
    uint8_t cx[CURVE_PTS_MAX], cy[CURVE_PTS_MAX];
};

struct config {
    int     nlooks;
    int     active;               /* index into looks[], -1 = stock            */
    struct look looks[LOOK_MAX];
    int16_t bitrate_pct;          /* 100 = stock, 50..300                      */
    int16_t bitrate_max_kbps;     /* 0 = stock ceiling, else 1000..24000       */
    int16_t log;                  /* write SD:\OPENPLAY.LOG (default 1)        */
    int16_t warnings;             /* unknown keys / bad values while parsing   */
    int16_t first_bad_line;
};

void     look_default(struct look *l);
int      look_is_identity(const struct look *l);
int      look_luma_identity(const struct look *l);
int      look_chroma_identity(const struct look *l);
/* Map a 10-bit luma value (0..1023) through the look. */
int      look_eval(const struct look *l, int v);
/* Rewrite the 64-point curve of a stock MDrvDecSclVipSetDlcConfig struct. */
void     look_apply_dlc(const struct look *l, uint8_t *cfg);
/* Scale the chroma gains of the stock colour-matrix array (9 x s16). */
void     look_apply_matrix(const struct look *l, int16_t *m);

void     cfg_default(struct config *c);
/* Parse LOOKS.TXT. Returns the number of looks defined. */
int      cfg_parse(struct config *c, const char *text, int len);
const struct look *cfg_active(const struct config *c);
/* Final main-stream bitrate, given the firmware's table value and menu byte +0xD. */
uint32_t cfg_bitrate(const struct config *c, uint32_t table_bps, int menu_flag);

/* DLC struct offsets (see docs/RESEARCH.md, FUN_201a5090). */
#define DLC_HI_OFF   0x17
#define DLC_LO_OFF   0x57
#define DLC_POINTS   64
#define DLC_CFG_COPY 0xF0   /* caller frame holds exactly 0xF0 bytes of locals */

/* Fixed-point helpers, exported for tests. */
int32_t  fx_log2_q16(uint32_t v_q16);
uint32_t fx_exp2_q16(int32_t t_q16);

#endif
