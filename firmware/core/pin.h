#ifndef AFET_PIN_H
#define AFET_PIN_H

#include <stddef.h>
#include <stdint.h>

/* Cihaz PIN'i: normal PIN, "zorlama" (duress) PIN'i, deneme sınırı ve artan bekleme. Gerekçe: docs/guvenlik.md.
 *
 * - PIN 4-8 rakamdır; saklanan şey PIN değil, tuzlu ve çok turlu AES tabanlı özettir (Davies-Meyer).
 * - Zorlama PIN'i normal PIN gibi kilidi açar, ama sessiz alarm üretilmesi gerektiğini bildirir (AFET_PIN_OK_DURESS).
 * - Yanlış deneme sayısı DOĞRULAMADAN ÖNCE kalıcı belleğe yazılır; kartın gücünü kesmek denemeyi geri almaz.
 * - 5 ardışık yanlıştan sonra bekleme 30 sn'den başlayıp her yanlışta ikiye katlanır (en çok 64 dk).
 * Sınır: 4-8 haneli PIN'in anahtar uzayı küçüktür; flash dökümü alan biri çevrimdışı deneyebilir. Okuma koruması (RDP)
 * açılmadan bu bir kaba kuvvet engeli değil, kurcalamayı zorlaştıran bir önlemdir. */
#define AFET_PIN_MIN 4
#define AFET_PIN_MAX 8
#define AFET_PIN_ROUNDS 2048u
#define AFET_PIN_FREE_TRIES 5u       /* bu kadar yanlışa kadar bekleme yok */
#define AFET_PIN_LOCK_BASE_MS 30000u
#define AFET_PIN_LOCK_MAX_MS (64u * 60u * 1000u)
#define AFET_PIN_REC_BYTES 64

typedef enum {
    AFET_PIN_WRONG = 0,
    AFET_PIN_OK = 1,        /* normal PIN */
    AFET_PIN_OK_DURESS = 2, /* zorlama PIN'i: kilit açılmış görünür, sessiz alarm gerekir */
    AFET_PIN_LOCKED = 3,    /* bekleme süresi dolmadı; deneme sayılmadı */
    AFET_PIN_NOT_SET = 4,
    AFET_PIN_BAD_FORMAT = 5
} afet_pin_result_t;

typedef struct {
    int (*load)(void *ctx, uint8_t rec[AFET_PIN_REC_BYTES]); /* geçerli kayıt varsa 1 */
    void (*save)(void *ctx, const uint8_t rec[AFET_PIN_REC_BYTES]);
    void *ctx;
} afet_pin_store_t;

typedef struct {
    afet_pin_store_t store;
    uint8_t rec[AFET_PIN_REC_BYTES];
    uint8_t has_main, has_duress, fails;
    uint16_t rounds;
    uint32_t lock_until_ms;
    uint8_t locked;
} afet_pin_t;

/* Özet: salt (16 bayt) ve PIN rakamlarından 16 baytlık özet. Python tarafıyla aynı sonucu verir (test). */
void afet_pin_hash(const uint8_t salt[16], const char *digits, uint16_t rounds, uint8_t out[16]);
uint32_t afet_pin_lock_delay_ms(uint8_t fails);

void afet_pin_init(afet_pin_t *p, const afet_pin_store_t *store, uint32_t now_ms);
int afet_pin_is_set(const afet_pin_t *p);
/* PIN ve zorlama PIN'ini ilk kez belirler (ikisi farklı olmalı). salt rastgele 16 bayttır. 1 = kaydedildi */
afet_pin_result_t afet_pin_set(afet_pin_t *p, const char *pin, const char *duress, const uint8_t salt[16], uint32_t now_ms);
afet_pin_result_t afet_pin_check(afet_pin_t *p, const char *digits, uint32_t now_ms);
uint32_t afet_pin_lock_remaining_ms(const afet_pin_t *p, uint32_t now_ms);
uint8_t afet_pin_fails(const afet_pin_t *p);
/* Kaydı siler (fabrika sıfırlama gibi; kalıcı bellek sıfırlanmış kayıt tutar) */
void afet_pin_clear(afet_pin_t *p);

#endif
