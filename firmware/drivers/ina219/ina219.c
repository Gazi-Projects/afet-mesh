#include "ina219.h"

#define REG_CONFIG 0x00
#define REG_SHUNT 0x01
#define REG_BUS 0x02
#define REG_POWER 0x03
#define REG_CURRENT 0x04
#define REG_CALIB 0x05

/* Şönt 0.1 ohm, akım LSB 100 uA: Cal = 0.04096 / (100e-6 * 0.1) = 4096.
 * Güç LSB = 20 * akım LSB = 2 mW. */
#define CALIBRATION 4096
#define CURRENT_LSB_UA 100
#define POWER_LSB_UW 2000

/* Ayar: bus 32 V (BRNG=1), PGA /8 (+-320 mV), 12 bit, 532 us, sürekli şönt ve bus */
#define CONFIG_VALUE 0x399F

int ina219_init(ina219_t *d, const ina219_hal_t *hal, uint8_t addr)
{
    d->hal = *hal;
    d->addr = addr;
    if (d->hal.write16(d->hal.ctx, addr, REG_CONFIG, CONFIG_VALUE) != 0) {
        return INA219_ERR_I2C;
    }
    if (d->hal.write16(d->hal.ctx, addr, REG_CALIB, CALIBRATION) != 0) {
        return INA219_ERR_I2C;
    }
    return INA219_OK;
}

int ina219_read(ina219_t *d, ina219_sample_t *s)
{
    uint16_t bus, shunt, cur, pow;
    /* Kalibrasyon yazmacı silinirse (güç dalgalanması) akım ve güç 0 okunur: yeniden yaz. */
    if (d->hal.write16(d->hal.ctx, d->addr, REG_CALIB, CALIBRATION) != 0 ||
        d->hal.read16(d->hal.ctx, d->addr, REG_BUS, &bus) != 0 ||
        d->hal.read16(d->hal.ctx, d->addr, REG_SHUNT, &shunt) != 0 ||
        d->hal.read16(d->hal.ctx, d->addr, REG_CURRENT, &cur) != 0 ||
        d->hal.read16(d->hal.ctx, d->addr, REG_POWER, &pow) != 0) {
        return INA219_ERR_I2C;
    }
    s->bus_mv = (int32_t)(bus >> 3) * 4;            /* LSB 4 mV */
    s->shunt_uv = (int32_t)(int16_t)shunt * 10;     /* LSB 10 uV, işaretli */
    s->current_ua = (int32_t)(int16_t)cur * CURRENT_LSB_UA;
    s->power_uw = (int32_t)pow * POWER_LSB_UW;
    if (bus & 1u) { /* OVF */
        return INA219_ERR_OVERFLOW;
    }
    return INA219_OK;
}
