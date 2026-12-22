#include "neigh_report.h"

static int8_t clamp_i8(float v, int lo, int hi)
{
    int r = (int)(v < 0 ? v - 0.5f : v + 0.5f);
    return (int8_t)(r < lo ? lo : r > hi ? hi : r);
}

size_t afet_neigh_pack(const afet_neigh_t *tbl, size_t tbl_len, uint32_t now_ms, uint32_t timeout_ms, uint8_t code,
                       uint8_t *out)
{
    const afet_neigh_t *pick[AFET_NEIGH_REPORT_MAX];
    size_t count = 0;
    for (size_t i = 0; i < tbl_len; i++) {
        const afet_neigh_t *e = &tbl[i];
        if (!e->used || now_ms - e->last_seen_ms > timeout_ms) {
            continue;
        }
        /* en güçlü AFET_NEIGH_REPORT_MAX komşuyu sıralı tut (ekleme sıralaması) */
        size_t pos = count < AFET_NEIGH_REPORT_MAX ? count : AFET_NEIGH_REPORT_MAX;
        while (pos > 0 && pick[pos - 1]->rssi_avg < e->rssi_avg) {
            if (pos < AFET_NEIGH_REPORT_MAX) {
                pick[pos] = pick[pos - 1];
            }
            pos--;
        }
        if (pos < AFET_NEIGH_REPORT_MAX) {
            pick[pos] = e;
            if (count < AFET_NEIGH_REPORT_MAX) {
                count++;
            }
        }
    }
    out[0] = AFET_NEIGH_KIND;
    out[1] = code;
    out[2] = (uint8_t)count;
    for (size_t i = 0; i < count; i++) {
        uint8_t *p = out + 3 + i * AFET_NEIGH_ENTRY_BYTES;
        uint32_t age_s = (now_ms - pick[i]->last_seen_ms) / 1000u;
        p[0] = pick[i]->id;
        p[1] = (uint8_t)clamp_i8(pick[i]->rssi_avg, -127, 0);
        p[2] = pick[i]->has_snr ? (uint8_t)clamp_i8(pick[i]->snr * 4.0f, -127, 127) : (uint8_t)AFET_NEIGH_SNR_UNKNOWN;
        p[3] = age_s > 255u ? 255u : (uint8_t)age_s;
    }
    return 3 + count * AFET_NEIGH_ENTRY_BYTES;
}
