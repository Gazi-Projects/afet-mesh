#ifndef I2C_H
#define I2C_H

#include <stddef.h>
#include <stdint.h>

/* I2C1, ana cihaz, 100 kHz, bekleme (polling) ile. Pinler: PB6 = SCL, PB9 = SDA (AF4, açık-savak).
 * Kart üstündeki CS43L22 ses yongası da bu pinlerdedir; varsayılan olarak reset'te olduğu için karışmaz.
 * Modüllerin (GY-521, INA219) kendi çekme dirençleri yoksa dahili çekme direnci açıktır (zayıf, ~40 k). */

#define I2C_OK 0
#define I2C_ERR -1 /* zaman aşımı, NACK veya hat hatası */

void i2c_init(void);
/* Adrese (7 bit) bir "yaz" başlatıp NACK gelip gelmediğine bakar. 0 = cihaz var. */
int i2c_probe(uint8_t addr);
/* reg'e n bayt yazar. */
int i2c_write(uint8_t addr, uint8_t reg, const uint8_t *data, size_t n);
/* reg'den n bayt okur (tekrarlı START ile). n >= 1. */
int i2c_read(uint8_t addr, uint8_t reg, uint8_t *data, size_t n);

/* Sürücülerin beklediği HAL imzaları (ctx kullanılmaz). */
int i2c_hal_write(void *ctx, uint8_t addr, uint8_t reg, const uint8_t *data, size_t n);
int i2c_hal_read(void *ctx, uint8_t addr, uint8_t reg, uint8_t *data, size_t n);
int i2c_hal_write16(void *ctx, uint8_t addr, uint8_t reg, uint16_t value);
int i2c_hal_read16(void *ctx, uint8_t addr, uint8_t reg, uint16_t *value);

#endif
