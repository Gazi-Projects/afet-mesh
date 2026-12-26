#include "calls.h"

#include <string.h>

#include "help_msg.h"

static int32_t get_be32(const uint8_t *p)
{
    return (int32_t)(((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3]);
}

void afet_calls_init(afet_calls_t *l)
{
    memset(l, 0, sizeof(*l));
}

int afet_calls_urgency(uint8_t code)
{
    switch (code) {
    case 9: return 6; /* check-in kaçırıldı: ekip üyesi kayıp olabilir */
    case 4: return 5; /* enkaz altında */
    case 3: return 4; /* yaralı */
    case 2: return 3; /* yardım lazım */
    case 5: return 2; /* su/yiyecek */
    case 6: return 1; /* diğer */
    default: return 0;
    }
}

static int seen_before(afet_calls_t *l, uint8_t src, uint32_t counter)
{
    for (int i = 0; i < AFET_CALLS_SEEN; i++) {
        if (l->seen[i].used && l->seen[i].src == src && l->seen[i].counter == counter) {
            return 1;
        }
    }
    l->seen[l->seen_head].used = 1;
    l->seen[l->seen_head].src = src;
    l->seen[l->seen_head].counter = counter;
    l->seen_head = (uint8_t)((l->seen_head + 1) % AFET_CALLS_SEEN);
    return 0;
}

void afet_calls_expire(afet_calls_t *l, uint32_t now_ms)
{
    for (int i = 0; i < AFET_CALLS_MAX; i++) {
        if (l->c[i].used && now_ms - l->c[i].t_ms >= AFET_CALLS_EXPIRE_MS) {
            l->c[i].used = 0;
        }
    }
}

int afet_calls_add(afet_calls_t *l, uint8_t src, uint32_t counter, const uint8_t *p, size_t len, uint32_t now_ms)
{
    if (len < AFET_HELP_HEAD_BYTES || p[0] != AFET_HELP_KIND) {
        return 0;
    }
    uint8_t code = p[1], people = p[2], flags = p[3];
    if (code < 1 || code > 9 || code == 7 || code == 8 || people < 1) {
        return 0;
    }
    if (seen_before(l, src, counter)) {
        return 0;
    }
    afet_calls_expire(l, now_ms);
    if (code == 1) { /* güvendeyim: bu kaynağın açık çağrıları kapanır */
        int removed = 0;
        for (int i = 0; i < AFET_CALLS_MAX; i++) {
            if (l->c[i].used && l->c[i].src == src) {
                l->c[i].used = 0;
                removed = 1;
            }
        }
        return removed;
    }
    size_t tl = len - AFET_HELP_HEAD_BYTES;
    if (tl > AFET_CALLS_TEXT) {
        tl = AFET_CALLS_TEXT;
    }
    /* aynı kaynaktan yeni çağrı eskisinin yerine geçer; yer yoksa en eski atılır */
    int slot = -1, oldest = 0;
    for (int i = 0; i < AFET_CALLS_MAX; i++) {
        if (l->c[i].used && l->c[i].src == src) {
            slot = i;
            break;
        }
        if (slot < 0 && !l->c[i].used) {
            slot = i;
        }
        if (l->c[i].used && l->c[oldest].used && l->c[i].t_ms < l->c[oldest].t_ms) {
            oldest = i;
        }
    }
    if (slot < 0) {
        slot = oldest;
    }
    afet_call_t *c = &l->c[slot];
    memset(c, 0, sizeof(*c));
    c->used = 1;
    c->src = src;
    c->code = code;
    c->people = people;
    c->has_pos = (flags & AFET_HELP_FLAG_POS) ? 1 : 0;
    c->node_pos = (c->has_pos && (flags & AFET_HELP_FLAG_NODE_POS)) ? 1 : 0;
    if (c->has_pos) {
        c->lat_udeg = get_be32(p + 4);
        c->lon_udeg = get_be32(p + 8);
    }
    memcpy(c->text, p + AFET_HELP_HEAD_BYTES, tl);
    c->counter = counter;
    c->t_ms = now_ms;
    l->added++;
    return 1;
}

int afet_calls_order(const afet_calls_t *l, uint32_t now_ms, uint8_t *idx, int max)
{
    int n = 0;
    for (int i = 0; i < AFET_CALLS_MAX; i++) {
        if (l->c[i].used && now_ms - l->c[i].t_ms < AFET_CALLS_EXPIRE_MS) {
            idx[n++] = (uint8_t)i;
        }
    }
    for (int a = 1; a < n; a++) { /* küçük liste: ekleme sıralaması */
        uint8_t v = idx[a];
        int b = a - 1;
        while (b >= 0) {
            const afet_call_t *x = &l->c[idx[b]], *y = &l->c[v];
            int ux = afet_calls_urgency(x->code), uy = afet_calls_urgency(y->code);
            if (ux > uy || (ux == uy && x->t_ms >= y->t_ms)) {
                break;
            }
            idx[b + 1] = idx[b];
            b--;
        }
        idx[b + 1] = v;
    }
    return n < max ? n : max;
}
