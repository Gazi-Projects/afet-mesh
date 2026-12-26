#ifndef AFET_REPLY_H
#define AFET_REPLY_H

#include <stddef.h>
#include <stdint.h>

/* Ekip yanıtı: gateway'den çağrının geldiği düğüme giden kısa mesaj (aşağı yön). Biçim: docs/mesaj-arayuzu.md.
 * Yük: tür (8), kod, tahmini süre (dakika, 0 = yok), bayraklar (0), ardından en çok 24 bayt metin (yalnız kod 7).
 * Hazır yanıtlar sabit kodlarla gider: havada metin taşımaz, TFT (yalnız ASCII) ve telefon sayfası (Türkçe) kendi dilinde yazar. */

#define AFET_REPLY_KIND 8
#define AFET_REPLY_HEAD_BYTES 4
#define AFET_REPLY_TEXT_MAX 24
#define AFET_REPLY_PAYLOAD_MAX (AFET_REPLY_HEAD_BYTES + AFET_REPLY_TEXT_MAX)
#define AFET_REPLY_FREE 7 /* serbest metin */

typedef struct {
    uint8_t code, eta_min, text_len;
    char text[AFET_REPLY_TEXT_MAX + 1];
} afet_reply_t;

/* Çözer: 1 = geçerli. Metin yalnız yazdırılabilir ASCII ve UTF-8 baytlarını taşır; denetim karakterleri atılır. */
int afet_reply_parse(const uint8_t *payload, size_t len, afet_reply_t *r);
size_t afet_reply_pack(const afet_reply_t *r, uint8_t *out);
/* ASCII ekran metni (TFT için): hazır yanıtlar sabittir; serbest metindeki Türkçe harfler ASCII'ye katlanır. */
void afet_reply_text(const afet_reply_t *r, char *out, size_t n);
/* STM32 -> ESP8266 satırı: "$REPLY,<kod>,<sure>,<not>*HH\r\n" (not UTF-8 olarak aynen geçer) */
size_t afet_reply_line(const afet_reply_t *r, char *out, size_t n);

#endif
