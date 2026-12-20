#include "mpu6050.h"

#define REG_SMPLRT_DIV 0x19
#define REG_CONFIG 0x1A
#define REG_GYRO_CONFIG 0x1B
#define REG_ACCEL_CONFIG 0x1C
#define REG_ACCEL_XOUT_H 0x3B
#define REG_PWR_MGMT_1 0x6B
#define REG_WHO_AM_I 0x75

/* WHO_AM_I: gerçek MPU-6050 0x68 verir. 0x70/0x72 bazı uyumlu çiplerde (MPU-6500 vb.) görülür, yazmaç haritası aynıdır. */
static int chip_ok(uint8_t id)
{
    return id == 0x68 || id == 0x70 || id == 0x71 || id == 0x72;
}

int mpu6050_init(mpu6050_t *d, const mpu6050_hal_t *hal, uint8_t addr)
{
    d->hal = *hal;
    d->addr = addr;
    uint8_t id = 0;
    if (d->hal.read(d->hal.ctx, addr, REG_WHO_AM_I, &id, 1) != 0) {
        return MPU6050_ERR_I2C;
    }
    if (!chip_ok(id)) {
        return MPU6050_ERR_CHIP;
    }
    uint8_t v = 0x01; /* uyku kapalı, saat kaynağı: jiroskop X PLL */
    if (d->hal.write(d->hal.ctx, addr, REG_PWR_MGMT_1, &v, 1) != 0) {
        return MPU6050_ERR_I2C;
    }
    v = 0x03; /* sayısal alçak geçiren süzgeç ~44 Hz */
    if (d->hal.write(d->hal.ctx, addr, REG_CONFIG, &v, 1) != 0) {
        return MPU6050_ERR_I2C;
    }
    v = 19; /* örnekleme 1 kHz / (1 + 19) = 50 Hz */
    if (d->hal.write(d->hal.ctx, addr, REG_SMPLRT_DIV, &v, 1) != 0) {
        return MPU6050_ERR_I2C;
    }
    v = 0x08; /* jiroskop +-500 derece/sn */
    if (d->hal.write(d->hal.ctx, addr, REG_GYRO_CONFIG, &v, 1) != 0) {
        return MPU6050_ERR_I2C;
    }
    v = 0x08; /* ivme +-4 g */
    if (d->hal.write(d->hal.ctx, addr, REG_ACCEL_CONFIG, &v, 1) != 0) {
        return MPU6050_ERR_I2C;
    }
    return MPU6050_OK;
}

static int16_t be16(const uint8_t *p)
{
    return (int16_t)(((uint16_t)p[0] << 8) | p[1]);
}

int mpu6050_read(mpu6050_t *d, mpu6050_sample_t *s)
{
    uint8_t b[14];
    if (d->hal.read(d->hal.ctx, d->addr, REG_ACCEL_XOUT_H, b, sizeof b) != 0) {
        return MPU6050_ERR_I2C;
    }
    /* +-4 g: 8192 LSB/g -> mg = raw * 1000 / 8192 = raw * 125 / 1024 */
    s->ax_mg = (int16_t)(((int32_t)be16(b + 0) * 125) / 1024);
    s->ay_mg = (int16_t)(((int32_t)be16(b + 2) * 125) / 1024);
    s->az_mg = (int16_t)(((int32_t)be16(b + 4) * 125) / 1024);
    /* sıcaklık: T = raw / 340 + 36.53 C -> 0.01 C birimi */
    s->temp_c100 = (int16_t)(((int32_t)be16(b + 6) * 100) / 340 + 3653);
    /* +-500 dps: 65.5 LSB/(derece/sn) -> mdps = raw * 1000 / 65.5 = raw * 2000 / 131 */
    s->gx_mdps = ((int32_t)be16(b + 8) * 2000) / 131;
    s->gy_mdps = ((int32_t)be16(b + 10) * 2000) / 131;
    s->gz_mdps = ((int32_t)be16(b + 12) * 2000) / 131;
    return MPU6050_OK;
}
