#include "nmea.h"

#include <string.h>

static int hex_val(char c)
{
    if (c >= '0' && c <= '9') {
        return c - '0';
    }
    if (c >= 'A' && c <= 'F') {
        return c - 'A' + 10;
    }
    if (c >= 'a' && c <= 'f') {
        return c - 'a' + 10;
    }
    return -1;
}

int nmea_checksum_ok(const char *line)
{
    if (line == NULL || line[0] != '$') {
        return 0;
    }
    uint8_t x = 0;
    const char *p = line + 1;
    while (*p != '\0' && *p != '*') {
        x ^= (uint8_t)*p;
        p++;
    }
    if (*p != '*') {
        return 0;
    }
    int hi = hex_val(p[1]);
    int lo = (hi < 0) ? -1 : hex_val(p[2]);
    if (hi < 0 || lo < 0) {
        return 0;
    }
    return x == (uint8_t)(hi * 16 + lo);
}

/* Alanları virgülden böler. Satırın '*' ve sonrası atılır. Alan sayısını döndürür. */
static int split_fields(char *s, char **f, int max)
{
    int n = 0;
    f[n++] = s;
    for (; *s != '\0' && *s != '*'; s++) {
        if (*s == ',' && n < max) {
            *s = '\0';
            f[n++] = s + 1;
        }
    }
    *s = '\0';
    return n;
}

/* Ondalıklı metni (ör. "545.4") belirtilen ölçekle tamsayıya çevirir: scale = 10 -> 5454. Negatif destekler. */
static int parse_scaled(const char *s, int scale_digits, int32_t *out)
{
    int neg = 0;
    if (*s == '-') {
        neg = 1;
        s++;
    }
    if (*s < '0' || *s > '9') {
        return 0;
    }
    int64_t v = 0;
    while (*s >= '0' && *s <= '9') {
        v = v * 10 + (*s - '0');
        s++;
    }
    int digits = 0;
    if (*s == '.') {
        s++;
        while (*s >= '0' && *s <= '9') {
            if (digits < scale_digits) {
                v = v * 10 + (*s - '0');
                digits++;
            }
            s++;
        }
    }
    for (; digits < scale_digits; digits++) {
        v *= 10;
    }
    if (*s != '\0' || v > 2147483647) {
        return 0;
    }
    *out = (int32_t)(neg ? -v : v);
    return 1;
}

/* "ddmm.mmmm" veya "dddmm.mmmm" -> mikroderece. deg_digits: 2 (enlem) veya 3 (boylam). */
static int parse_coord(const char *s, int deg_digits, char hemi, int32_t *out)
{
    size_t n = strlen(s);
    if (n < (size_t)deg_digits + 2) {
        return 0;
    }
    int32_t deg = 0;
    for (int i = 0; i < deg_digits; i++) {
        if (s[i] < '0' || s[i] > '9') {
            return 0;
        }
        deg = deg * 10 + (s[i] - '0');
    }
    int32_t min_e4; /* dakika * 1e4 */
    if (!parse_scaled(s + deg_digits, 4, &min_e4) || min_e4 >= 600000) {
        return 0;
    }
    /* dakika/60 derece: min_e4 * 1e6 / (60 * 1e4) = min_e4 * 100 / 60 */
    int32_t udeg = deg * 1000000 + (int32_t)(((int64_t)min_e4 * 100 + 30) / 60);
    if (hemi == 'S' || hemi == 'W') {
        udeg = -udeg;
    } else if (hemi != 'N' && hemi != 'E') {
        return 0;
    }
    *out = udeg;
    return 1;
}

static int parse_utc(const char *s, uint32_t *out)
{
    if (strlen(s) < 6) {
        return 0;
    }
    for (int i = 0; i < 6; i++) {
        if (s[i] < '0' || s[i] > '9') {
            return 0;
        }
    }
    uint32_t h = (uint32_t)((s[0] - '0') * 10 + (s[1] - '0'));
    uint32_t m = (uint32_t)((s[2] - '0') * 10 + (s[3] - '0'));
    uint32_t sec = (uint32_t)((s[4] - '0') * 10 + (s[5] - '0'));
    if (h > 23 || m > 59 || sec > 60) {
        return 0;
    }
    *out = h * 3600u + m * 60u + sec;
    return 1;
}

int nmea_parse(const char *line, gps_fix_t *fix)
{
    if (!nmea_checksum_ok(line)) {
        return NMEA_BAD;
    }
    char tmp[NMEA_MAX_LINE];
    size_t len = strlen(line);
    if (len >= sizeof tmp) {
        return NMEA_BAD;
    }
    memcpy(tmp, line, len + 1);
    char *f[16];
    int n = split_fields(tmp + 1, f, 16);
    /* GGA: kaynak öneki GP, GN, GL, GA... olabilir; yalnızca son üç harf önemli */
    size_t id = strlen(f[0]);
    if (id != 5 || memcmp(f[0] + 2, "GGA", 3) != 0) {
        return NMEA_IGNORED;
    }
    if (n < 10) {
        return NMEA_BAD;
    }
    /* 0 id, 1 saat, 2 enlem, 3 N/S, 4 boylam, 5 E/W, 6 kalite, 7 uydu, 8 hdop, 9 yükseklik */
    gps_fix_t g = *fix;
    uint32_t utc;
    if (parse_utc(f[1], &utc)) {
        g.utc_s = utc;
    }
    int32_t q;
    if (!parse_scaled(f[6][0] ? f[6] : "0", 0, &q)) {
        return NMEA_BAD;
    }
    if (q <= 0) {
        g.valid = 0; /* fix yok: eski konumu koru ama geçersiz işaretle */
        g.sats = 0;
        *fix = g;
        return NMEA_UPDATED;
    }
    int32_t lat, lon, sats = 0, hdop = 0, alt = 0;
    if (!parse_coord(f[2], 2, f[3][0], &lat) || !parse_coord(f[4], 3, f[5][0], &lon)) {
        return NMEA_BAD;
    }
    if (f[7][0] && !parse_scaled(f[7], 0, &sats)) {
        return NMEA_BAD;
    }
    if (f[8][0] && !parse_scaled(f[8], 1, &hdop)) {
        return NMEA_BAD;
    }
    if (f[9][0] && !parse_scaled(f[9], 1, &alt)) {
        return NMEA_BAD;
    }
    g.valid = 1;
    g.lat_udeg = lat;
    g.lon_udeg = lon;
    g.sats = (uint8_t)(sats > 255 ? 255 : sats);
    g.hdop_x10 = (uint16_t)(hdop > 65535 ? 65535 : hdop);
    g.alt_dm = alt;
    *fix = g;
    return NMEA_UPDATED;
}

void nmea_init(nmea_t *n)
{
    n->len = 0;
    n->overflow = 0;
}

int nmea_feed(nmea_t *n, char c, gps_fix_t *fix)
{
    if (c == '$') { /* yeni cümle: öncekini at */
        n->len = 0;
        n->overflow = 0;
    }
    if (c == '\r' || c == '\n') {
        int r = NMEA_IGNORED;
        if (n->len > 0 && !n->overflow && n->buf[0] == '$') {
            n->buf[n->len] = '\0';
            r = nmea_parse(n->buf, fix);
        }
        n->len = 0;
        n->overflow = 0;
        return r;
    }
    if (n->len == 0 && c != '$') {
        return NMEA_IGNORED; /* '$' görmeden gelen çöpü at */
    }
    if (n->len + 1 >= NMEA_MAX_LINE) {
        n->overflow = 1;
        return NMEA_IGNORED;
    }
    n->buf[n->len++] = c;
    return NMEA_IGNORED;
}
