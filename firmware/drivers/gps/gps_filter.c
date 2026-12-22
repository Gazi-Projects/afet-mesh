#include "gps_filter.h"

#include <math.h>

#define M_PER_UDEG 0.111195f /* 1 mikroderece enlem yaklaşık 0,111 m */

void gpsf_default_cfg(gpsf_cfg_t *cfg)
{
    cfg->max_hdop_x10 = 25;
    cfg->min_sats = 5;
    cfg->max_speed_dmps = 100;
    cfg->slack_m = 15;
    cfg->relock_after = 5;
    cfg->avg_window = 16;
    cfg->hold_ms = 120000u;
}

void gpsf_init(gpsf_t *f, const gpsf_cfg_t *cfg)
{
    *f = (gpsf_t){0};
    f->cfg = *cfg;
}

/* İki konum arası yaklaşık mesafe (m); birkaç yüz metreye kadar yeterli (düz yaklaşım). */
static float dist_m(int32_t lat1, int32_t lon1, int32_t lat2, int32_t lon2)
{
    float dlat = (float)(lat2 - lat1) * M_PER_UDEG;
    float mid_lat_deg = (float)((int64_t)lat1 + lat2) / 2.0f / 1e6f;
    float dlon = (float)(lon2 - lon1) * M_PER_UDEG * cosf(mid_lat_deg * 0.01745329f);
    return sqrtf(dlat * dlat + dlon * dlon);
}

int gpsf_update(gpsf_t *f, const gps_fix_t *fix, int still, uint32_t now_ms)
{
    if (!fix->valid) {
        return GPSF_IGNORED;
    }
    if (fix->hdop_x10 > f->cfg.max_hdop_x10 || fix->sats < f->cfg.min_sats) {
        f->rej_quality++;
        return GPSF_REJECT_QUALITY;
    }
    if (f->have && gpsf_valid(f, now_ms)) {
        uint32_t dt_ms = now_ms - f->last_ok_ms;
        float dt_s = dt_ms < 1000u ? 1.0f : (float)dt_ms / 1000.0f;
        float reach = (float)f->cfg.max_speed_dmps / 10.0f * dt_s + (float)f->cfg.slack_m;
        if (dist_m(f->lat_udeg, f->lon_udeg, fix->lat_udeg, fix->lon_udeg) > reach) {
            f->rej_jump++;
            if (++f->jump_rejects < f->cfg.relock_after) {
                return GPSF_REJECT_JUMP;
            }
            f->have = 0; /* yeniden kilitlen: bu fix yeni başlangıç olur */
        }
    }
    f->jump_rejects = 0;
    if (f->have && still) {
        uint8_t w = f->avg_n < f->cfg.avg_window ? (uint8_t)(f->avg_n + 1) : f->cfg.avg_window;
        f->lat_udeg += (fix->lat_udeg - f->lat_udeg) / (int32_t)w;
        f->lon_udeg += (fix->lon_udeg - f->lon_udeg) / (int32_t)w;
        f->avg_n = w;
    } else {
        f->lat_udeg = fix->lat_udeg;
        f->lon_udeg = fix->lon_udeg;
        f->avg_n = 1;
    }
    f->have = 1;
    f->sats = fix->sats;
    f->hdop_x10 = fix->hdop_x10;
    f->last_ok_ms = now_ms;
    f->accepted++;
    return GPSF_ACCEPTED;
}

int gpsf_valid(const gpsf_t *f, uint32_t now_ms)
{
    return f->have && (now_ms - f->last_ok_ms) <= f->cfg.hold_ms;
}
