#include "imu_calib.h"

#include <math.h>

#define Q15_ONE 32768

void imucal_init(imucal_t *c)
{
    *c = (imucal_t){0};
    c->scale_q15 = Q15_ONE;
}

static int32_t iabs(int32_t v)
{
    return v < 0 ? -v : v;
}

void imucal_update(imucal_t *c, const int16_t acc_mg[3], const int32_t gyro_mdps[3], int still)
{
    if (!still) {
        return;
    }
    /* jiroskop ofseti */
    int usable = 1;
    for (int i = 0; i < 3; i++) {
        int32_t ref = c->has_bias ? c->bias_mdps[i] : 0;
        int32_t limit = c->has_bias ? IMUCAL_ROTATING_MDPS : IMUCAL_FIRST_MAX_MDPS;
        if (iabs(gyro_mdps[i] - ref) > limit) {
            usable = 0;
        }
    }
    if (usable) {
        int32_t w = c->n + 1 < IMUCAL_WINDOW ? (int32_t)c->n + 1 : IMUCAL_WINDOW;
        for (int i = 0; i < 3; i++) {
            c->bias_mdps[i] += (gyro_mdps[i] - c->bias_mdps[i]) / w;
        }
        if (c->n < 0xFFFF) {
            c->n++;
        }
        if (c->n >= IMUCAL_MIN_SAMPLES) {
            c->has_bias = 1;
        }
    }
    /* ivme ölçeği: hareketsizken |a| = 1000 mg olmalı; makul aralıktaki sapmalar düzeltilir */
    float ax = acc_mg[0], ay = acc_mg[1], az = acc_mg[2];
    float mag = sqrtf(ax * ax + ay * ay + az * az);
    if (mag >= 800.0f && mag <= 1200.0f) {
        int32_t target = (int32_t)(Q15_ONE * 1000.0f / mag);
        c->scale_q15 += (target - c->scale_q15) / 16;
    }
}

void imucal_apply(const imucal_t *c, const int16_t acc_mg[3], const int32_t gyro_mdps[3], int16_t acc_out[3],
                  int32_t gyro_out[3])
{
    for (int i = 0; i < 3; i++) {
        gyro_out[i] = c->has_bias ? gyro_mdps[i] - c->bias_mdps[i] : gyro_mdps[i];
        int32_t a = (int32_t)(((int64_t)acc_mg[i] * c->scale_q15) / Q15_ONE);
        acc_out[i] = (int16_t)(a > 32767 ? 32767 : a < -32768 ? -32768 : a);
    }
}
