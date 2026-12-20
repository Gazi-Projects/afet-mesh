#ifndef INA219_H
#define INA219_H

#include <stddef.h>
#include <stdint.h>

/* INA219 akım/güç sensörü sürücüsü. Donanımdan bağımsız: I2C dışarıdan verilir.
 * Modüldeki şönt direnci 0.1 ohm, aralık 32 V ve +-3.2 A. Akım çözünürlüğü 100 uA, güç 2 mW.
 * Değerler tamsayıdır: voltaj mV, akım uA, güç uW. */

#define INA219_ADDR_DEFAULT 0x40 /* A0 ve A1 GND */

#define INA219_OK 0
#define INA219_ERR_I2C -1
#define INA219_ERR_OVERFLOW -2 /* ölçüm taştı (OVF biti) */

typedef struct {
    /* Cihazın reg yazmacına 16 bit (büyük uçlu) yazar. 0 = başarılı. */
    int (*write16)(void *ctx, uint8_t addr, uint8_t reg, uint16_t value);
    /* reg yazmacından 16 bit okur. 0 = başarılı. */
    int (*read16)(void *ctx, uint8_t addr, uint8_t reg, uint16_t *value);
    void *ctx;
} ina219_hal_t;

typedef struct {
    ina219_hal_t hal;
    uint8_t addr;
} ina219_t;

typedef struct {
    int32_t bus_mv;      /* yük tarafı voltajı (Vin- ile GND arası) */
    int32_t shunt_uv;    /* şönt üzerindeki düşüm, uV */
    int32_t current_ua;
    int32_t power_uw;
} ina219_sample_t;

/* Kalibrasyonu ve ölçüm ayarlarını yazar (32 V, +-320 mV, 12 bit, sürekli). */
int ina219_init(ina219_t *d, const ina219_hal_t *hal, uint8_t addr);
int ina219_read(ina219_t *d, ina219_sample_t *s);

#endif
