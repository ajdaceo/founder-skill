/*
 * OpenPlay looks engine. It uses integer arithmetic only, never the VFP unit,
 * because the RTOS's handling of VFP context is unknown. It has no
 * dependencies, so the same file builds natively for the host tests.
 */
#include "looks.h"

#define U16 65535

static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* ---------------------------------------------------------------- fixed point */

/* log2(v / 65536) in Q16, for v > 0. */
int32_t fx_log2_q16(uint32_t v)
{
    int32_t r = 0;
    int b;
    if (v == 0)
        return -(32 << 16);
    while (v < 0x10000u) { v <<= 1; r -= 0x10000; }
    while (v >= 0x20000u) { v >>= 1; r += 0x10000; }
    for (b = 0x8000; b; b >>= 1) {
        v = (uint32_t)(((uint64_t)v * v) >> 16);
        if (v >= 0x20000u) { v >>= 1; r += b; }
    }
    return r;
}

/* 2^(2^-(k+1)) in Q30. */
static const uint32_t exp2_tab[16] = {
    1518500250u, 1276901417u, 1170923762u, 1121280436u, 1097253708u, 1085434106u,
    1079572136u, 1076653033u, 1075196443u, 1074468888u, 1074105294u, 1073923544u,
    1073832680u, 1073787251u, 1073764537u, 1073753181u,
};

/* 2^(t / 65536) in Q16, saturating at 0xFFFFFFFF. */
uint32_t fx_exp2_q16(int32_t t)
{
    int32_t ip = t >> 16;                 /* floor */
    uint32_t f = (uint32_t)t & 0xFFFFu;
    uint32_t r = 1u << 30;                /* Q30 */
    int k, sh;
    for (k = 0; k < 16; k++)
        if (f & (0x8000u >> k))
            r = (uint32_t)(((uint64_t)r * exp2_tab[k]) >> 30);
    sh = 14 - ip;                         /* Q30 -> Q16, times 2^ip */
    if (sh >= 32)
        return 0;
    if (sh < 0) {
        if (sh < -1 || r >= 0x80000000u)
            return 0xFFFFFFFFu;
        return r << 1;
    }
    return (r + ((1u << sh) >> 1)) >> sh;
}

/* ---------------------------------------------------------------- looks */

void look_default(struct look *l)
{
    uint8_t *p = (uint8_t *)l;
    unsigned i;
    for (i = 0; i < sizeof *l; i++)
        p[i] = 0;
    l->saturation = 100;
    l->chroma_a = 100;
    l->chroma_b = 100;
    l->white = 255;
    l->gamma = 100;
    l->out_white = 255;
}

int look_luma_identity(const struct look *l)
{
    return l->exposure == 0 && l->black == 0 && l->white == 255 && l->gamma == 100 &&
           l->contrast == 0 && l->out_black == 0 && l->out_white == 255 &&
           l->posterize == 0 && l->solarize == 0 && l->invert == 0 && l->ncurve == 0;
}

int look_chroma_identity(const struct look *l)
{
    return l->saturation == 100 && l->chroma_a == 100 && l->chroma_b == 100;
}

int look_is_identity(const struct look *l)
{
    return look_luma_identity(l) && look_chroma_identity(l);
}

static uint32_t curve_lookup(const struct look *l, uint32_t x)
{
    /* Piecewise linear through the user's points (8-bit units), with implicit
     * end points (0,0) and (255,255) unless the user supplies them. */
    int n = l->ncurve, i;
    int px[CURVE_PTS_MAX + 2], py[CURVE_PTS_MAX + 2], m = 0;
    if (n == 0 || l->cx[0] != 0) { px[m] = 0; py[m] = 0; m++; }
    for (i = 0; i < n; i++) { px[m] = l->cx[i] * 257; py[m] = l->cy[i] * 257; m++; }
    if (n == 0 || l->cx[n - 1] != 255) { px[m] = U16; py[m] = U16; m++; }
    for (i = 1; i < m; i++) {
        if ((int)x <= px[i]) {
            int dx = px[i] - px[i - 1];
            if (dx <= 0)
                return (uint32_t)py[i];
            /* 64-bit product: (x - px) * dy can exceed 2^31 on steep segments */
            return (uint32_t)(py[i - 1] +
                              (int32_t)((int64_t)((int)x - px[i - 1]) * (py[i] - py[i - 1]) / dx));
        }
    }
    return (uint32_t)py[m - 1];
}

int look_eval(const struct look *l, int v)
{
    uint32_t x;
    v = clampi(v, 0, 1023);
    if (look_luma_identity(l))
        return v;
    x = ((uint32_t)v * U16 + 511) / 1023;            /* 10-bit -> Q16 0..65535 */

    if (l->exposure) {
        uint32_t g = fx_exp2_q16((int32_t)l->exposure * 65536 / 100);
        uint64_t y = ((uint64_t)x * g) >> 16;
        x = y > U16 ? U16 : (uint32_t)y;
    }
    if (l->black != 0 || l->white != 255) {
        uint32_t b = (uint32_t)l->black * 257, w = (uint32_t)l->white * 257;
        x = x <= b ? 0 : (x >= w ? U16 : (x - b) * U16 / (w - b));
    }
    if (l->gamma != 100 && x > 0 && x < U16) {
        int32_t lg = fx_log2_q16(x);                 /* <= 0 */
        x = fx_exp2_q16(lg * 100 / l->gamma);
        if (x > U16) x = U16;
    }
    if (l->contrast) {
        /* blend towards smoothstep(x) = x^2 (3 - 2x) */
        int32_t s = (int32_t)((((x * x) >> 16) * (3u * 65536u - 2u * x)) >> 16);
        int32_t y = (int32_t)x + (s - (int32_t)x) * l->contrast / 100;
        x = (uint32_t)clampi(y, 0, U16);
    }
    if (l->ncurve)
        x = curve_lookup(l, x);
    if (l->out_black != 0 || l->out_white != 255)
        x = (uint32_t)clampi(l->out_black * 257 + (int)x * (l->out_white - l->out_black) / 255,
                             0, U16);
    if (l->posterize >= 2) {
        uint32_t n = (uint32_t)l->posterize - 1;
        uint32_t q = (x * n + U16 / 2) / U16;
        x = q * U16 / n;
    }
    if (x > U16)
        x = U16;
    if (l->solarize && x > (uint32_t)l->solarize * 257)
        x = U16 - x;
    if (l->invert)
        x = U16 - x;
    return (int)((x * 1023 + U16 / 2) / U16);
}

static int dlc_shift(int i) { return (i & 3) * 2; }   /* firmware table: 0,2,4,6 */

void look_apply_dlc(const struct look *l, uint8_t *cfg)
{
    int i;
    if (look_luma_identity(l))
        return;
    for (i = 0; i < DLC_POINTS; i++) {
        int sh = dlc_shift(i);
        int v = (cfg[DLC_HI_OFF + i] << 2) | ((cfg[DLC_LO_OFF + i] >> sh) & 3);
        int y = look_eval(l, v);
        cfg[DLC_HI_OFF + i] = (uint8_t)(y >> 2);
        cfg[DLC_LO_OFF + i] = (uint8_t)((y & 3) << sh);
    }
}

void look_apply_matrix(const struct look *l, int16_t *m)
{
    int a, b;
    if (look_chroma_identity(l))
        return;
    a = (int)m[0] * l->saturation / 100 * l->chroma_a / 100;
    b = (int)m[8] * l->saturation / 100 * l->chroma_b / 100;
    m[0] = (int16_t)clampi(a, -4095, 4095);
    m[8] = (int16_t)clampi(b, -4095, 4095);
}

/* ---------------------------------------------------------------- config */

void cfg_default(struct config *c)
{
    uint8_t *p = (uint8_t *)c;
    unsigned i;
    for (i = 0; i < sizeof *c; i++)
        p[i] = 0;
    c->active = -1;
    c->bitrate_pct = 100;
    c->log = 1;
}

const struct look *cfg_active(const struct config *c)
{
    if (c->active < 0 || c->active >= c->nlooks)
        return 0;
    return &c->looks[c->active];
}

uint32_t cfg_bitrate(const struct config *c, uint32_t br, int menu_flag)
{
    uint32_t cap = STOCK_BITRATE_CAP;
    if (c->bitrate_pct == 100 && c->bitrate_max_kbps == 0) {
        /* exactly the stock rule */
        if (menu_flag == 0 && br >= cap)
            br = cap;
        return br;
    }
    if (c->bitrate_pct != 100)
        br = (br / 1000u) * (uint32_t)c->bitrate_pct / 100u * 1000u;
    if (c->bitrate_max_kbps)
        cap = (uint32_t)c->bitrate_max_kbps * 1000u;
    if (menu_flag == 0 && br >= cap)
        br = cap;
    if (br > HARD_BITRATE_CAP)
        br = HARD_BITRATE_CAP;
    return br;
}

static int lower(int ch) { return (ch >= 'A' && ch <= 'Z') ? ch + 32 : ch; }
static int is_space(int ch) { return ch == ' ' || ch == '\t' || ch == '\r'; }

/* case-insensitive compare of a token [s, s+n) with a NUL-terminated word */
static int tok_eq(const char *s, int n, const char *w)
{
    int i;
    for (i = 0; i < n; i++)
        if (!w[i] || lower(s[i]) != lower(w[i]))
            return 0;
    return w[n] == 0;
}

/* parse a signed decimal integer; returns chars consumed, 0 on failure */
static int parse_int(const char *s, int n, int *out)
{
    int i = 0, neg = 0, v = 0, digits = 0;
    if (i < n && (s[i] == '-' || s[i] == '+')) { neg = s[i] == '-'; i++; }
    while (i < n && s[i] >= '0' && s[i] <= '9') {
        if (v < 100000)
            v = v * 10 + (s[i] - '0');
        i++; digits++;
    }
    if (!digits)
        return 0;
    *out = neg ? -v : v;
    return i;
}

static int parse_value(const char *s, int n, int *out)
{
    if (tok_eq(s, n, "on") || tok_eq(s, n, "yes") || tok_eq(s, n, "true")) { *out = 1; return 1; }
    if (tok_eq(s, n, "off") || tok_eq(s, n, "no") || tok_eq(s, n, "false")) { *out = 0; return 1; }
    return parse_int(s, n, out) == n;
}

/* "x:y, x:y, ..." in 8-bit units, x strictly increasing */
static int parse_curve(struct look *l, const char *s, int n)
{
    int i = 0, cnt = 0, last = -1;
    while (i < n) {
        int x, y, k;
        while (i < n && (is_space(s[i]) || s[i] == ',')) i++;
        if (i >= n) break;
        k = parse_int(s + i, n - i, &x);
        if (!k) return 0;
        i += k;
        if (i >= n || s[i] != ':') return 0;
        i++;
        k = parse_int(s + i, n - i, &y);
        if (!k) return 0;
        i += k;
        if (x < 0 || x > 255 || y < 0 || y > 255 || x <= last || cnt >= CURVE_PTS_MAX)
            return 0;
        l->cx[cnt] = (uint8_t)x;
        l->cy[cnt] = (uint8_t)y;
        last = x;
        cnt++;
    }
    l->ncurve = (uint8_t)cnt;
    return 1;
}

struct key { const char *name; uint8_t off; int16_t lo, hi; };
#define LK(f) ((uint8_t)__builtin_offsetof(struct look, f))
static const struct key look_keys[] = {
    { "saturation", LK(saturation), 0, 200 },
    { "chroma_a",   LK(chroma_a),   0, 200 },
    { "chroma_b",   LK(chroma_b),   0, 200 },
    { "exposure",   LK(exposure), -300, 300 },
    { "black",      LK(black),      0, 254 },
    { "white",      LK(white),      1, 255 },
    { "gamma",      LK(gamma),     20, 500 },
    { "contrast",   LK(contrast), -100, 100 },
    { "out_black",  LK(out_black),  0, 255 },
    { "out_white",  LK(out_white),  0, 255 },
    { "posterize",  LK(posterize),  0, 32 },
    { "solarize",   LK(solarize),   0, 255 },
    { "invert",     LK(invert),     0, 1 },
};
#define NKEYS ((int)(sizeof look_keys / sizeof look_keys[0]))

static void warn(struct config *c, int line)
{
    if (!c->warnings)
        c->first_bad_line = (int16_t)line;
    c->warnings++;
}

int cfg_parse(struct config *c, const char *t, int len)
{
    enum { TOP, SYS, LOOK, SKIP } sec = TOP;
    struct look *cur = 0;
    const char *active = 0;
    int active_len = 0, pos = 0, line = 0, i;

    cfg_default(c);
    if (len > CFG_TEXT_MAX)
        len = CFG_TEXT_MAX;
    /* UTF-8 byte-order mark written by Windows Notepad */
    if (len >= 3 && (uint8_t)t[0] == 0xEF && (uint8_t)t[1] == 0xBB && (uint8_t)t[2] == 0xBF)
        pos = 3;

    while (pos < len) {
        int s = pos, e, k0, k1, v0, v1;
        while (pos < len && t[pos] != '\n' && t[pos] != 0) pos++;
        e = pos;
        if (pos < len) pos++;
        line++;
        while (s < e && is_space(t[s])) s++;
        for (k0 = s; k0 < e; k0++)
            if (t[k0] == '#' || t[k0] == ';') break;
        e = k0;
        while (e > s && is_space(t[e - 1])) e--;
        if (s == e)
            continue;

        if (t[s] == '[') {
            int ns = s + 1, ne = e - 1;
            if (t[e - 1] != ']') { warn(c, line); sec = SKIP; continue; }
            while (ns < ne && is_space(t[ns])) ns++;
            while (ne > ns && is_space(t[ne - 1])) ne--;
            if (tok_eq(t + ns, ne - ns, "system")) { sec = SYS; continue; }
            if (c->nlooks >= LOOK_MAX || ne - ns <= 0 || ne - ns >= LOOK_NAME_MAX) {
                warn(c, line); sec = SKIP; continue;
            }
            cur = &c->looks[c->nlooks++];
            look_default(cur);
            for (i = 0; i < ne - ns; i++)
                cur->name[i] = (char)lower(t[ns + i]);
            sec = LOOK;
            continue;
        }

        /* key = value */
        for (k1 = s; k1 < e && t[k1] != '='; k1++) ;
        if (k1 >= e) { warn(c, line); continue; }
        v0 = k1 + 1;
        v1 = e;
        k0 = s;
        while (k1 > k0 && is_space(t[k1 - 1])) k1--;
        while (v0 < v1 && is_space(t[v0])) v0++;

        if (sec == TOP) {
            if (tok_eq(t + k0, k1 - k0, "active")) { active = t + v0; active_len = v1 - v0; }
            else warn(c, line);
        } else if (sec == SYS) {
            int v;
            if (!parse_value(t + v0, v1 - v0, &v)) { warn(c, line); continue; }
            if (tok_eq(t + k0, k1 - k0, "bitrate_pct"))
                c->bitrate_pct = (int16_t)clampi(v, 50, 300);
            else if (tok_eq(t + k0, k1 - k0, "bitrate_max_kbps"))
                c->bitrate_max_kbps = (int16_t)(v == 0 ? 0 : clampi(v, 1000, (int)(HARD_BITRATE_CAP / 1000)));
            else if (tok_eq(t + k0, k1 - k0, "log"))
                c->log = (int16_t)(v != 0);
            else
                warn(c, line);
        } else if (sec == LOOK) {
            int v, j, done = 0;
            if (tok_eq(t + k0, k1 - k0, "curve")) {
                if (!parse_curve(cur, t + v0, v1 - v0)) { cur->ncurve = 0; warn(c, line); }
                continue;
            }
            for (j = 0; j < NKEYS; j++) {
                if (tok_eq(t + k0, k1 - k0, look_keys[j].name)) {
                    if (!parse_value(t + v0, v1 - v0, &v)) { warn(c, line); done = 1; break; }
                    *(int16_t *)((uint8_t *)cur + look_keys[j].off) =
                        (int16_t)clampi(v, look_keys[j].lo, look_keys[j].hi);
                    done = 1;
                    break;
                }
            }
            if (!done) warn(c, line);
        }
    }

    /* keep levels sane */
    for (i = 0; i < c->nlooks; i++) {
        struct look *l = &c->looks[i];
        if (l->white <= l->black) { l->black = 0; l->white = 255; warn(c, 0); }
    }

    /* resolve active: a look name, a 1-based number, "none"/"off" = stock,
     * absent = the first look */
    if (active) {
        int n;
        c->active = -1;
        if (tok_eq(active, active_len, "none") || tok_eq(active, active_len, "off") ||
            tok_eq(active, active_len, "stock"))
            return c->nlooks;
        if (parse_int(active, active_len, &n) == active_len) {
            if (n >= 1 && n <= c->nlooks) c->active = n - 1;
            else warn(c, 0);
            return c->nlooks;
        }
        for (i = 0; i < c->nlooks; i++)
            if (tok_eq(active, active_len, c->looks[i].name)) { c->active = i; break; }
        if (c->active < 0) warn(c, 0);
    } else if (c->nlooks) {
        c->active = 0;
    }
    return c->nlooks;
}
