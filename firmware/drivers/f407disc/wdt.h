#ifndef WDT_H
#define WDT_H

#include <stdint.h>

/* Bağımsız watchdog (IWDG): kendi 32 kHz'lik RC saatiyle çalışır, ana program takılsa bile işler.
 * wdt_start'tan sonra wdt_kick() düzenli çağrılmazsa kart sıfırlanır. Bir kez başlayınca yalnızca sıfırlamayla durur.
 * RC saat +-%40 oynar; gerçek zaman aşımı nominalin 0,6-1,6 katı arasındadır, bu yüzden süreyi bol seçin.
 * Hata ayıklayıcı programı durdurunca watchdog da durur (flash.py'nin RAM okuması kartı sıfırlamasın). */

#define WDT_RESET_WATCHDOG 0x01u
#define WDT_RESET_POWER 0x02u
#define WDT_RESET_PIN 0x04u
#define WDT_RESET_SOFT 0x08u

/* timeout_ms nominal süre; 8 ms ile 32768 ms arasına kırpılır. Sayaç yükleme değerini döndürür. */
uint32_t wdt_reload_for(uint32_t timeout_ms);
void wdt_start(uint32_t timeout_ms);
void wdt_kick(void);
/* Son sıfırlamanın nedeni (WDT_RESET_* bit maskesi) ve bayrakları temizler. wdt_start'tan ÖNCE bir kez çağrılır. */
uint32_t wdt_reset_cause(void);

#endif
