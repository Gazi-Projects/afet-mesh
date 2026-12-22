#ifndef UI_HW_H
#define UI_HW_H

#include <stddef.h>
#include <stdint.h>

#include "pin.h"
#include "ui.h"

/* TFT (ILI9341, SPI1) + 4x4 tuş takımı + zil + PIN deposu. Bağlantı tablosu: docs/kurulum/tft-tus-kurulum.md.
 * Mantık seviyesi 3,3 V; zil için transistör kullanın (GPIO akım sınırı).
 *   TFT : SCK = PA5, MOSI = PA7, CS = PE11, DC = PE9, RESET = PE10, VCC/GND/LED (modül kartına bakın)
 *   Tuş : satırlar PD0..PD3 (çıkış), sütunlar PD6, PD7, PD10, PD11 (giriş, dahili yukarı çekme)
 *   Zil : PE2 (çıkış, yüksek = ötüyor)
 *   PE3 : kart üzerindeki ivmeölçerin CS'i; SPI1'i paylaştığı için yüksek tutulur */

void ui_hw_init(void);
const afet_gfx_t *ui_hw_gfx(void);
char ui_hw_key(void); /* bir tarama; yeni basılan tuş ya da 0 */
const afet_pin_store_t *ui_hw_pin_store(void);
void ui_hw_rand(void *ctx, uint8_t *out, size_t n);

#endif
