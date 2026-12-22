#include "radar.h"

#include <math.h>

#define DEG2RAD 0.017453292519943295f
#define EARTH_R_M 6371000.0f

float afet_radar_dist_from_rssi(float rssi_dbm, float rssi_1m_dbm, float n)
{
    if (n < 1.0f) {
        n = 1.0f;
    }
    float e = (rssi_1m_dbm - rssi_dbm) / (10.0f * n);
    if (e > 5.0f) {
        e = 5.0f; /* 100 km üstü anlamsız */
    }
    if (e < -1.0f) {
        e = -1.0f;
    }
    return powf(10.0f, e);
}

void afet_radar_geo(int32_t lat1_udeg, int32_t lon1_udeg, int32_t lat2_udeg, int32_t lon2_udeg, float *dist_m, float *bearing_deg)
{
    float lat1 = (float)lat1_udeg * 1e-6f, lat2 = (float)lat2_udeg * 1e-6f;
    float dlat = (float)(lat2_udeg - lat1_udeg) * 1e-6f * DEG2RAD;
    float dlon = (float)(lon2_udeg - lon1_udeg) * 1e-6f * DEG2RAD;
    float east = dlon * cosf(0.5f * (lat1 + lat2) * DEG2RAD) * EARTH_R_M;
    float north = dlat * EARTH_R_M;
    *dist_m = sqrtf(east * east + north * north);
    float b = atan2f(east, north) / DEG2RAD; /* kuzeyden saat yönünde */
    if (b < 0.0f) {
        b += 360.0f;
    }
    *bearing_deg = b;
}

int afet_radar_radius_px(float dist_m, float max_m, int r_max)
{
    if (dist_m <= 1.0f) {
        return 0;
    }
    if (dist_m >= max_m) {
        return r_max;
    }
    return (int)(log10f(dist_m) / log10f(max_m) * (float)r_max + 0.5f);
}

const char *afet_radar_compass8(float bearing_deg)
{
    static const char *const names[8] = {"K", "KD", "D", "GD", "G", "GB", "B", "KB"};
    int i = (int)((bearing_deg + 22.5f) / 45.0f) % 8;
    if (i < 0) {
        i += 8;
    }
    return names[i];
}
