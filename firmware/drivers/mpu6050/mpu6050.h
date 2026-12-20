#ifndef MPU6050_H
#define MPU6050_H

#include <stddef.h>
#include <stdint.h>

/* MPU-6050 (GY-521) ivmeölçer + jiroskop sürücüsü. Donanımdan bağımsız: I2C dışarıdan verilir.
 * Değerler tamsayıdır: ivme mg (1 g = 1000), dönüş hızı mdps (1 derece/sn = 1000), sıcaklık 0.01 C.
 * Aralıklar: ivme +-4 g, jiroskop +-500 derece/sn. */

#define MPU6050_ADDR_AD0_LOW 0x68  /* AD0 pini GND veya boş */
#define MPU6050_ADDR_AD0_HIGH 0x69 /* AD0 pini 3.3 V */

#define MPU6050_OK 0
#define MPU6050_ERR_I2C -1  /* haberleşme hatası: kablo, adres, çekme direnci */
#define MPU6050_ERR_CHIP -2 /* WHO_AM_I beklenen değil */

typedef struct {
    /* Cihaz adresinden reg'e n bayt yazar. 0 = başarılı. */
    int (*write)(void *ctx, uint8_t addr, uint8_t reg, const uint8_t *data, size_t n);
    /* Cihaz adresinin reg'inden n bayt okur. 0 = başarılı. */
    int (*read)(void *ctx, uint8_t addr, uint8_t reg, uint8_t *data, size_t n);
    void *ctx;
} mpu6050_hal_t;

typedef struct {
    mpu6050_hal_t hal;
    uint8_t addr;
} mpu6050_t;

typedef struct {
    int16_t ax_mg, ay_mg, az_mg;
    int32_t gx_mdps, gy_mdps, gz_mdps;
    int16_t temp_c100; /* 0.01 C */
} mpu6050_sample_t;

/* Uyku modundan çıkarır, aralıkları ve süzgeci ayarlar. WHO_AM_I'yi doğrular. */
int mpu6050_init(mpu6050_t *d, const mpu6050_hal_t *hal, uint8_t addr);
/* Tek okumada 14 baytı alır ve birimlere çevirir. */
int mpu6050_read(mpu6050_t *d, mpu6050_sample_t *s);

#endif
