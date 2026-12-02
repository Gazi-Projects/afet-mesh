#ifndef SPI_H
#define SPI_H

#include <stddef.h>
#include <stdint.h>

/* SPI2: PB13 = SCK, PB14 = MISO, PB15 = MOSI (AF5); PB12 = NSS, elle sürülen çıkış (SPI birimi dokunmaz).
 * Mod 0 (CPOL 0, CPHA 0), MSB önce, 8 bit. Ra-02 (SX1278) için. */

void spi2_init(void);
void spi2_transfer(const uint8_t *tx, uint8_t *rx, size_t n); /* NSS düşer, n bayt aynı anda gider ve gelir, NSS yükselir */

#endif