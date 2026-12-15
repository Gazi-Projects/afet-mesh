#ifndef FLASH_COUNTER_H
#define FLASH_COUNTER_H

#include <stdint.h>

/* Güvenlik sayacının üst sınırını (reserved) flash'ın son sektöründe (sektör 11, 0x080E0000) saklar.
 * Kart yeniden başlayınca sayaç geri dönmez; gateway tekrar saldırısı alarmı vermez.
 * Yöntem: her değer yeni bir kelimeye eklenir (silmeden), sektör dolunca bir kez silinir. */

uint32_t flash_counter_load(void);          /* son saklanan değer, hiç yoksa 0 */
void flash_counter_store(uint32_t value);   /* değeri ekler (CPU birkaç yüz mikrosaniye bekler) */

#endif
