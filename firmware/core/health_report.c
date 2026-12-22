#include "health_report.h"

static void put16(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v >> 8);
    p[1] = (uint8_t)v;
}

static uint32_t sat16(uint32_t v)
{
    return v > 65535u ? 65535u : v;
}

size_t afet_health_pack(const afet_stats_t *s, const afet_health_extra_t *x, uint8_t code, uint8_t *out)
{
    out[0] = AFET_HEALTH_KIND;
    out[1] = code;
    out[2] = (uint8_t)(x->uptime_s >> 24);
    out[3] = (uint8_t)(x->uptime_s >> 16);
    out[4] = (uint8_t)(x->uptime_s >> 8);
    out[5] = (uint8_t)x->uptime_s;
    put16(out + 6, sat16(s->rtt_last_ms));
    put16(out + 8, sat16(s->rtt_avg_ms));
    put16(out + 10, sat16(s->rtt_max_ms));
    put16(out + 12, sat16(s->rtt_samples));
    put16(out + 14, s->tx_frames);
    put16(out + 16, s->acked);
    put16(out + 18, s->retx);
    put16(out + 20, s->drop_retry);
    put16(out + 22, s->drop_no_route);
    put16(out + 24, s->drop_security);
    put16(out + 26, x->rx_crc);
    put16(out + 28, x->rx_filtered);
    out[30] = x->faults;
    return AFET_HEALTH_BYTES;
}
