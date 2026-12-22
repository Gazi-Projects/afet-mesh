#include "field_report.h"

#define MOVE_ACC_MG 120
#define MOVE_GYRO_MDPS 30000

static void put16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v >> 8);
    p[1] = (uint8_t)v;
}

static void put32(uint8_t *p, uint32_t v)
{
    put16(p, (uint16_t)(v >> 16));
    put16(p + 2, (uint16_t)v);
}

size_t afet_field_pack(const afet_field_t *f, uint8_t *out)
{
    out[0] = AFET_FIELD_KIND;
    put16(out + 1, 0);
    put16(out + 3, 0);
    out[5] = 255;
    out[6] = f->code;
    put32(out + 7, (uint32_t)f->lat_udeg);
    put32(out + 11, (uint32_t)f->lon_udeg);
    out[15] = f->sats;
    out[16] = f->hdop_x10 > 255 ? 255 : (uint8_t)f->hdop_x10;
    put16(out + 17, f->still_s);
    put16(out + 19, f->bus_mv);
    put16(out + 21, (uint16_t)f->cur_ma);
    out[23] = f->flags;
    return AFET_FIELD_BYTES;
}

void afet_motion_init(afet_motion_t *m, uint32_t now_ms)
{
    m->have_prev = 0;
    m->last_move_ms = now_ms;
}

static int32_t iabs(int32_t v)
{
    return v < 0 ? -v : v;
}

void afet_motion_update(afet_motion_t *m, const int16_t acc_mg[3], const int32_t gyro_mdps[3], uint32_t now_ms)
{
    int moved = 0;
    for (int i = 0; i < 3; i++) {
        if (m->have_prev && iabs((int32_t)acc_mg[i] - m->prev[i]) > MOVE_ACC_MG) {
            moved = 1;
        }
        if (iabs(gyro_mdps[i]) > MOVE_GYRO_MDPS) {
            moved = 1;
        }
        m->prev[i] = acc_mg[i];
    }
    m->have_prev = 1;
    if (moved) {
        m->last_move_ms = now_ms;
    }
}

uint16_t afet_motion_still_s(const afet_motion_t *m, uint32_t now_ms)
{
    uint32_t s = (now_ms - m->last_move_ms) / 1000u;
    return s > 65535u ? 65535u : (uint16_t)s;
}
