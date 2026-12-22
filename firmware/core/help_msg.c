#include "help_msg.h"

#include <string.h>

static uint8_t xor_sum(const char *s, size_t n)
{
    uint8_t x = 0;
    for (size_t i = 0; i < n; i++) {
        x ^= (uint8_t)s[i];
    }
    return x;
}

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

void afet_help_line_init(afet_help_line_t *l)
{
    memset(l, 0, sizeof(*l));
}

int afet_help_line_feed(afet_help_line_t *l, char c)
{
    if (c == '$') { /* her '$' yeni satır başlatır (yarım kalan satır atılır) */
        l->started = 1;
        l->overflow = 0;
        l->len = 0;
    }
    if (!l->started) {
        return 0;
    }
    if (c == '\n' || c == '\r') {
        l->started = 0;
        if (l->overflow || l->len == 0) {
            return l->overflow ? -1 : 0;
        }
        l->buf[l->len] = 0;
        return 1;
    }
    if (l->len >= AFET_HELP_LINE_MAX - 1) {
        l->overflow = 1;
        return 0;
    }
    l->buf[l->len++] = c;
    return 0;
}

/* 0-10 haneli işaretli tamsayı; boş veya bozuksa 0 döner */
static int parse_int(const char *s, size_t n, int32_t lo, int32_t hi, int32_t *out)
{
    size_t i = 0;
    int neg = 0;
    int64_t v = 0;
    if (n == 0) {
        return 0;
    }
    if (s[0] == '-') {
        neg = 1;
        i = 1;
    }
    if (i >= n || n - i > 10) {
        return 0;
    }
    for (; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') {
            return 0;
        }
        v = v * 10 + (s[i] - '0');
    }
    if (neg) {
        v = -v;
    }
    if (v < lo || v > hi) {
        return 0;
    }
    *out = (int32_t)v;
    return 1;
}

afet_help_err_t afet_help_parse(const char *line, afet_help_msg_t *m)
{
    size_t n = strlen(line);
    if (n < 6 || line[0] != '$') {
        return AFET_HELP_E_FORMAT;
    }
    const char *star = NULL;
    for (size_t i = n; i-- > 1;) {
        if (line[i] == '*') {
            star = line + i;
            break;
        }
    }
    if (!star || (size_t)(line + n - star) != 3) {
        return AFET_HELP_E_FORMAT;
    }
    int h1 = hex_val(star[1]), h2 = hex_val(star[2]);
    if (h1 < 0 || h2 < 0) {
        return AFET_HELP_E_FORMAT;
    }
    size_t blen = (size_t)(star - line) - 1;
    if (xor_sum(line + 1, blen) != (uint8_t)((h1 << 4) | h2)) {
        return AFET_HELP_E_SUM;
    }
    const char *b = line + 1;
    if (blen < 4 || memcmp(b, "MSG,", 4) != 0) {
        return AFET_HELP_E_TYPE;
    }
    /* alanlar: seq,kod,kisi,enlem,boylam,not (not son alan; kalan her şey nottur) */
    const char *f[6];
    size_t fl[6];
    const char *p = b + 4, *end = b + blen;
    for (int i = 0; i < 6; i++) {
        f[i] = p;
        if (i == 5) {
            fl[i] = (size_t)(end - p);
            break;
        }
        const char *c = p;
        while (c < end && *c != ',') {
            c++;
        }
        if (c >= end) {
            return AFET_HELP_E_FIELD; /* alan eksik */
        }
        fl[i] = (size_t)(c - p);
        p = c + 1;
    }
    int32_t seq, code, people, lat = 0, lon = 0;
    if (!parse_int(f[0], fl[0], 0, 255, &seq) || !parse_int(f[1], fl[1], 1, 6, &code) ||
        !parse_int(f[2], fl[2], 1, 255, &people)) {
        return AFET_HELP_E_FIELD;
    }
    memset(m, 0, sizeof(*m));
    if (fl[3] || fl[4]) {
        if (!parse_int(f[3], fl[3], -90000000, 90000000, &lat) || !parse_int(f[4], fl[4], -180000000, 180000000, &lon)) {
            return AFET_HELP_E_FIELD;
        }
        m->has_pos = 1;
        m->lat_udeg = lat;
        m->lon_udeg = lon;
    }
    for (size_t i = 0; i < fl[5]; i++) {
        uint8_t ch = (uint8_t)f[5][i];
        if (ch < 0x20 || ch == 0x7F) {
            return AFET_HELP_E_FIELD;
        }
    }
    size_t tl = fl[5];
    if (tl > AFET_HELP_TEXT_MAX) { /* UTF-8 karakterin ortasından kesme */
        tl = AFET_HELP_TEXT_MAX;
        while (tl > 0 && ((uint8_t)f[5][tl] & 0xC0u) == 0x80u) {
            tl--;
        }
    }
    memcpy(m->text, f[5], tl);
    m->text[tl] = 0;
    m->text_len = (uint8_t)tl;
    m->seq = (uint8_t)seq;
    m->code = (uint8_t)code;
    m->people = (uint8_t)people;
    return AFET_HELP_OK;
}

static void put_be32(uint8_t *o, int32_t v)
{
    uint32_t u = (uint32_t)v;
    o[0] = (uint8_t)(u >> 24);
    o[1] = (uint8_t)(u >> 16);
    o[2] = (uint8_t)(u >> 8);
    o[3] = (uint8_t)u;
}

size_t afet_help_pack(const afet_help_msg_t *m, uint8_t *out)
{
    out[0] = AFET_HELP_KIND;
    out[1] = m->code;
    out[2] = m->people;
    out[3] = (uint8_t)((m->has_pos ? AFET_HELP_FLAG_POS : 0) | (m->has_pos && m->node_pos ? AFET_HELP_FLAG_NODE_POS : 0));
    put_be32(out + 4, m->has_pos ? m->lat_udeg : 0);
    put_be32(out + 8, m->has_pos ? m->lon_udeg : 0);
    memcpy(out + AFET_HELP_HEAD_BYTES, m->text, m->text_len);
    return AFET_HELP_HEAD_BYTES + m->text_len;
}

static size_t put_u(char *o, uint32_t v)
{
    char t[10];
    size_t n = 0, k = 0;
    do {
        t[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v);
    while (n) {
        o[k++] = t[--n];
    }
    return k;
}

/* "$<gövde>*HH\r\n" */
static size_t finish(char *out, size_t body_end)
{
    static const char hexd[] = "0123456789ABCDEF";
    uint8_t x = xor_sum(out + 1, body_end - 1);
    out[body_end++] = '*';
    out[body_end++] = hexd[x >> 4];
    out[body_end++] = hexd[x & 15];
    out[body_end++] = '\r';
    out[body_end++] = '\n';
    out[body_end] = 0;
    return body_end;
}

size_t afet_help_ack(uint8_t seq, uint8_t state, char *out)
{
    size_t n = 0;
    memcpy(out, "$ACK,", 5);
    n = 5;
    n += put_u(out + n, seq);
    out[n++] = ',';
    n += put_u(out + n, state);
    return finish(out, n);
}

size_t afet_help_stat(uint8_t route, uint8_t pending, char *out)
{
    size_t n = 0;
    memcpy(out, "$STAT,", 6);
    n = 6;
    n += put_u(out + n, route ? 1u : 0u);
    out[n++] = ',';
    n += put_u(out + n, pending);
    return finish(out, n);
}

/* ---------------- durum izleme ---------------- */

void afet_help_init(afet_help_t *h)
{
    memset(h, 0, sizeof(*h));
}

static int finished(const afet_help_slot_t *s)
{
    return s->state == AFET_HELP_DELIVERED || s->state == AFET_HELP_FAILED;
}

int afet_help_accept(afet_help_t *h, uint8_t esp_seq, const uint8_t *payload, uint8_t len, uint32_t now_ms)
{
    if (len > AFET_HELP_PAYLOAD_MAX) {
        return AFET_HELP_REJECTED;
    }
    afet_help_slot_t *same = NULL;
    for (int i = 0; i < AFET_HELP_SLOTS; i++) {
        if (h->s[i].used && h->s[i].esp_seq == esp_seq) {
            same = &h->s[i];
            break;
        }
    }
    if (same) {
        if (same->len == len && memcmp(same->data, payload, len) == 0) {
            return same->state; /* aynı satır yeniden geldi (ACK kaybolmuştu): yeniden işlenmez */
        }
        /* Aynı seq ama başka içerik: ESP8266 yeniden başlamış olabilir. Eski kayıt bittiyse yeni mesaj sayılır. */
        if (!finished(same)) {
            return AFET_HELP_REJECTED;
        }
        same->used = 0;
    }
    if (h->acc_n == AFET_HELP_RATE_N && now_ms - h->acc_ms[h->acc_head] < AFET_HELP_RATE_MS) {
        return AFET_HELP_REJECTED;
    }
    afet_help_slot_t *slot = NULL;
    for (int i = 0; i < AFET_HELP_SLOTS; i++) {
        afet_help_slot_t *s = &h->s[i];
        if (!s->used) {
            slot = s;
            break;
        }
        if (finished(s) && (!slot || (int32_t)(s->t_ms - slot->t_ms) < 0)) {
            slot = s; /* bitenlerden en eskisi */
        }
    }
    if (!slot) {
        return AFET_HELP_REJECTED;
    }
    if (h->acc_n < AFET_HELP_RATE_N) {
        h->acc_ms[h->acc_n++] = now_ms;
    } else {
        h->acc_ms[h->acc_head] = now_ms;
        h->acc_head = (uint8_t)((h->acc_head + 1) % AFET_HELP_RATE_N);
    }
    memset(slot, 0, sizeof(*slot));
    slot->used = 1;
    slot->esp_seq = esp_seq;
    slot->state = AFET_HELP_QUEUED;
    slot->len = len;
    slot->t_ms = now_ms;
    memcpy(slot->data, payload, len);
    return AFET_HELP_QUEUED;
}

afet_help_slot_t *afet_help_next_unsent(afet_help_t *h)
{
    afet_help_slot_t *best = NULL;
    for (int i = 0; i < AFET_HELP_SLOTS; i++) {
        afet_help_slot_t *s = &h->s[i];
        if (s->used && s->state == AFET_HELP_QUEUED && (!best || (int32_t)(s->t_ms - best->t_ms) < 0)) {
            best = s;
        }
    }
    return best;
}

void afet_help_mark_sent(afet_help_slot_t *s, uint16_t mesh_seq)
{
    s->state = AFET_HELP_SENT;
    s->mesh_seq = mesh_seq;
    s->mesh_valid = 1;
}

int afet_help_on_result(afet_help_t *h, uint16_t mesh_seq, int delivered, uint8_t *esp_seq, uint8_t *state)
{
    for (int i = 0; i < AFET_HELP_SLOTS; i++) {
        afet_help_slot_t *s = &h->s[i];
        if (s->used && s->state == AFET_HELP_SENT && s->mesh_valid && s->mesh_seq == mesh_seq) {
            s->state = delivered ? AFET_HELP_DELIVERED : AFET_HELP_FAILED;
            *esp_seq = s->esp_seq;
            *state = s->state;
            return 1;
        }
    }
    return 0;
}

int afet_help_tick(afet_help_t *h, uint32_t now_ms, uint8_t *esp_seq, uint8_t *state)
{
    for (int i = 0; i < AFET_HELP_SLOTS; i++) {
        afet_help_slot_t *s = &h->s[i];
        if (s->used && (s->state == AFET_HELP_QUEUED || s->state == AFET_HELP_SENT) && now_ms - s->t_ms >= AFET_HELP_EXPIRE_MS) {
            s->state = AFET_HELP_FAILED;
            *esp_seq = s->esp_seq;
            *state = s->state;
            return 1;
        }
    }
    return 0;
}

uint8_t afet_help_pending(const afet_help_t *h)
{
    uint8_t n = 0;
    for (int i = 0; i < AFET_HELP_SLOTS; i++) {
        if (h->s[i].used && (h->s[i].state == AFET_HELP_QUEUED || h->s[i].state == AFET_HELP_SENT)) {
            n++;
        }
    }
    return n;
}
