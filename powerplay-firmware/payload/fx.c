/*
 * OpenPlay payload: firmware glue.
 *
 * Four hooks are installed by tools/build.py. Each one replaces a single
 * instruction in the stock application:
 *
 *   0x201A51CC  bl  MDrvDecSclVipSetDlcConfig  ->  bl fx_dlc_filter
 *   0x201A5A00  b   VipSetColourMatrix         ->  b  fx_matrix_filter
 *   0x2006845C  bl  0x2006811C (SD-mount tail) ->  bl fx_sd_mounted
 *   0x20022F40  bitrate ceiling block (4 words)->  mov r0,r4; bl fx_bitrate; mov r4,r0; b 0x20023034
 *
 * Without SD:\LOOKS.TXT every hook passes the stock values through unchanged.
 * tests/test_emu.py checks this by running the patched image in an emulator.
 */
#include "fw_api.h"
#include "looks.h"

#define OP_VERSION_STR "0.1.1"
#define OP_VERSION     0x000101u

struct op_header {
    char     magic[4];       /* "OPLY" */
    uint32_t version;
    uint32_t header_size;
    uint32_t reserved;
};

__attribute__((section(".text.entry"), used))
const struct op_header op_header = { { 'O', 'P', 'L', 'Y' }, OP_VERSION, sizeof(struct op_header), 0 };

/* ------------------------------------------------------------------ state */

/* Double-buffered configuration. fx_sd_mounted parses into the buffer that is
 * not live and then publishes it with a single aligned pointer store, so the
 * bitrate and picture hooks (which run in other RTOS tasks) never see a
 * half-written config. NULL = no card read yet: every hook behaves as stock. */
static struct config g_cfg_buf[2];
static const struct config *volatile g_live;
static char          g_text[CFG_TEXT_MAX];

static uint8_t g_dlc_stock[DLC_CFG_COPY];    /* last struct the firmware built */
static uint8_t g_dlc_work[DLC_CFG_COPY];     /* used only by fx_dlc_filter     */
static uint8_t g_dlc_re[DLC_CFG_COPY];       /* used only by reapply()         */
static int16_t g_mtx_stock[9];
static int16_t g_mtx_work[9];                /* used only by fx_matrix_filter  */
static int16_t g_mtx_re[9];                  /* used only by reapply()         */
static int     g_have_dlc, g_have_mtx;
static int     g_nonstock;                   /* a non-identity look is applied */
static uint32_t g_mounts, g_dlc_calls, g_mtx_calls, g_br_calls, g_last_br_in, g_last_br_out;

static char g_log[1024];
static int  g_log_len;

/* ------------------------------------------------------------------ libc */

/* gcc may emit calls to these even with -ffreestanding. */
void *memcpy(void *d, const void *s, unsigned n)
{
    uint8_t *dp = d;
    const uint8_t *sp = s;
    while (n--) *dp++ = *sp++;
    return d;
}

void *memset(void *d, int c, unsigned n)
{
    uint8_t *dp = d;
    while (n--) *dp++ = (uint8_t)c;
    return d;
}

static unsigned str_len(const char *s) { unsigned n = 0; while (s[n]) n++; return n; }

static void log_s(const char *s)
{
    while (*s && g_log_len < (int)sizeof g_log - 1)
        g_log[g_log_len++] = *s++;
}

static void log_u(uint32_t v)
{
    char b[11];
    int i = 0;
    do { b[i++] = (char)('0' + v % 10); v /= 10; } while (v && i < 10);
    while (i--)
        if (g_log_len < (int)sizeof g_log - 1) g_log[g_log_len++] = b[i];
}

static void log_i(int v)
{
    if (v < 0) { log_s("-"); log_u((uint32_t)-v); } else log_u((uint32_t)v);
}

/* ------------------------------------------------------------------ files */

static int file_exists(const char *path)
{
    u32 h = 0;
    if (fw_fs_open(path, str_len(path), "rb", 2, &h) != 0)
        return 0;
    fw_fs_close(h);
    return 1;
}

static int file_read(const char *path, char *buf, u32 max)
{
    u32 h = 0, got = 0;
    if (fw_fs_open(path, str_len(path), "rb", 2, &h) != 0)
        return -1;
    fw_fs_read(h, buf, max, &got);
    fw_fs_close(h);
    return got > max ? (int)max : (int)got;
}

static void file_write(const char *path, const char *buf, u32 n)
{
    u32 h = 0, put = 0;
    if (fw_fs_open(path, str_len(path), "wb", 2, &h) != 0)
        return;
    fw_fs_write(h, buf, n, &put);
    fw_fs_close(h);
}

/* ------------------------------------------------------------------ hooks */

static const struct look *active_look(void)
{
    const struct config *c = g_live;
    return c ? cfg_active(c) : 0;
}

/* Replaces `bl MDrvDecSclVipSetDlcConfig` at the end of the DLC builder. */
int fx_dlc_filter(uint8_t *cfg)
{
    const struct look *l = active_look();
    g_dlc_calls++;
    memcpy(g_dlc_stock, cfg, DLC_CFG_COPY);
    g_have_dlc = 1;
    if (!l || look_luma_identity(l))
        return fw_vip_set_dlc(cfg);               /* stock path, untouched */
    memcpy(g_dlc_work, cfg, DLC_CFG_COPY);
    look_apply_dlc(l, g_dlc_work);
    return fw_vip_set_dlc(g_dlc_work);
}

/* Replaces the tail call `b 0x200E8F40` at the end of the saturation setter.
 * The firmware passes a global array, so it is never modified in place. */
void fx_matrix_filter(int16_t *m)
{
    const struct look *l = active_look();
    g_mtx_calls++;
    memcpy(g_mtx_stock, m, sizeof g_mtx_stock);
    g_have_mtx = 1;
    if (!l || look_chroma_identity(l)) {
        fw_vip_set_matrix(m);
        return;
    }
    memcpy(g_mtx_work, m, sizeof g_mtx_work);
    look_apply_matrix(l, g_mtx_work);
    fw_vip_set_matrix(g_mtx_work);
}

/* Replaces the stock 8 Mbps ceiling block in the bitrate getter (case 6). */
uint32_t fx_bitrate(uint32_t table_bps)
{
    const unsigned char *menu = fw_menu_get();
    const struct config *c = g_live;
    uint32_t out;
    if (!c)
        out = (menu[0xD] == 0 && table_bps >= STOCK_BITRATE_CAP) ? STOCK_BITRATE_CAP : table_bps;
    else
        out = cfg_bitrate(c, table_bps, menu[0xD]);
    g_br_calls++;
    g_last_br_in = table_bps;
    g_last_br_out = out;
    return out;
}

/* Re-send the last stock picture settings through the (new) look. */
static void reapply(void)
{
    const struct look *l = active_look();
    if (g_have_dlc) {
        memcpy(g_dlc_re, g_dlc_stock, DLC_CFG_COPY);
        if (l) look_apply_dlc(l, g_dlc_re);
        fw_vip_set_dlc(g_dlc_re);
    }
    if (g_have_mtx) {
        memcpy(g_mtx_re, g_mtx_stock, sizeof g_mtx_re);
        if (l) look_apply_matrix(l, g_mtx_re);
        fw_vip_set_matrix(g_mtx_re);
    }
}

static void write_log(const struct config *c, const char *source)
{
    const struct look *l = cfg_active(c);
    g_log_len = 0;
    log_s("OpenPlay " OP_VERSION_STR "\r\nmount=");     log_u(g_mounts);
    log_s("\r\nconfig=");                              log_s(source);
    log_s("\r\nlooks=");                               log_i(c->nlooks);
    log_s("\r\nactive=");                              log_s(l ? l->name : "stock");
    log_s("\r\nwarnings=");                            log_i(c->warnings);
    if (c->warnings) { log_s(" first_line=");       log_i(c->first_bad_line); }
    log_s("\r\nbitrate_pct=");                         log_i(c->bitrate_pct);
    log_s("\r\nbitrate_max_kbps=");                    log_i(c->bitrate_max_kbps);
    log_s("\r\ndlc_seen=");                            log_u(g_dlc_calls);
    log_s("\r\nmatrix_seen=");                         log_u(g_mtx_calls);
    log_s("\r\nbitrate_queries=");                     log_u(g_br_calls);
    log_s(" last_in=");                                log_u(g_last_br_in);
    log_s(" last_out=");                               log_u(g_last_br_out);
    if (g_have_mtx) {
        log_s("\r\nstock_matrix=");  log_i(g_mtx_stock[0]); log_s(",");  log_i(g_mtx_stock[8]);
    }
    log_s("\r\n");
    file_write("SD:\\OPENPLAY.LOG", g_log, (u32)g_log_len);
}

/* Replaces the final `bl 0x2006811C` of the SD-mount handler, after the stock
 * update / NOR-dump / MCU checks have run. */
void fx_sd_mounted(void)
{
    const char *source;
    int n;

    fw_sdmount_tail();                        /* stock behaviour first */
    g_mounts++;

    if (file_exists("SD:\\powerplay.bin"))
        return;                               /* firmware update pending: do nothing */

    {
        const struct config *cur = g_live;
        struct config *c = (cur == &g_cfg_buf[0]) ? &g_cfg_buf[1] : &g_cfg_buf[0];
        const struct look *l;
        int now;

        cfg_default(c);
        if (file_exists("SD:\\NOFX.TXT")) {
            source = "NOFX.TXT (all effects off)";
        } else {
            n = file_read("SD:\\LOOKS.TXT", g_text, CFG_TEXT_MAX);
            if (n > 0) {
                cfg_parse(c, g_text, n);
                source = "LOOKS.TXT";
            } else {
                source = "none (stock)";
            }
        }
        __asm__ volatile("dmb" ::: "memory");   /* config complete before publish */
        g_live = c;

        l = cfg_active(c);
        now = l && !look_is_identity(l);
        if (now || g_nonstock)                /* leave the stock path alone otherwise */
            reapply();
        g_nonstock = now;

        fw_printf("[OpenPlay] %s look=%s\r\n", source, l ? l->name : "stock");
        if (c->log)
            write_log(c, source);
    }
}
