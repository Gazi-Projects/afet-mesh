#ifndef AFET_HELP_MSG_H
#define AFET_HELP_MSG_H

#include <stddef.h>
#include <stdint.h>

/* Wi-Fi portalından (ESP8266) gelen yardım mesajı. Biçim ve gerekçe: docs/mesaj-arayuzu.md.
 *
 * ESP8266 -> STM32 satırı:  $MSG,<seq>,<kod>,<kisi>,<enlem_udeg>,<boylam_udeg>,<not>*HH
 * STM32 -> ESP8266 satırları: $ACK,<seq>,<durum>*HH   ve   $STAT,<yol>,<bekleyen>*HH
 * HH: '$' ile '*' arasındaki baytların XOR'u (NMEA gibi), iki onaltılık hane.
 * Ağ yükü (tür 7): tür, kod, kişi, bayraklar, enlem (4 bayt), boylam (4 bayt), not (en çok 24 bayt UTF-8). */

#define AFET_HELP_KIND 7
#define AFET_HELP_TEXT_MAX 24
#define AFET_HELP_HEAD_BYTES 12
#define AFET_HELP_PAYLOAD_MAX (AFET_HELP_HEAD_BYTES + AFET_HELP_TEXT_MAX)
#define AFET_HELP_LINE_MAX 96
#define AFET_HELP_FLAG_POS 1      /* konum var */
#define AFET_HELP_FLAG_NODE_POS 2 /* konum telefondan değil, düğümün GPS'inden (yaklaşık) */

typedef struct {
    uint8_t seq, code, people, has_pos, node_pos;
    int32_t lat_udeg, lon_udeg;
    uint8_t text_len;
    char text[AFET_HELP_TEXT_MAX + 1];
} afet_help_msg_t;

typedef enum { AFET_HELP_OK = 0, AFET_HELP_E_FORMAT, AFET_HELP_E_SUM, AFET_HELP_E_FIELD, AFET_HELP_E_TYPE } afet_help_err_t;

/* ---- satır toplayıcı: baytları tek tek besle ---- */
typedef struct {
    char buf[AFET_HELP_LINE_MAX];
    uint8_t len, started, overflow;
} afet_help_line_t;

void afet_help_line_init(afet_help_line_t *l);
/* 1: tam satır hazır (buf NUL'lu, '$' ile başlar, satır sonu yok); -1: satır çok uzundu, atıldı; 0: bekle */
int afet_help_line_feed(afet_help_line_t *l, char c);

afet_help_err_t afet_help_parse(const char *line, afet_help_msg_t *m);
size_t afet_help_pack(const afet_help_msg_t *m, uint8_t *out);
size_t afet_help_ack(uint8_t seq, uint8_t state, char *out); /* "$ACK,12,2*3F\r\n", NUL'lu; uzunluğu döner */
size_t afet_help_stat(uint8_t route, uint8_t pending, char *out);

/* ---- durum izleme: kuyruk, tekrar gelen satır, hız sınırı, ağdan sonuç ---- */
enum { AFET_HELP_QUEUED = 0, AFET_HELP_SENT = 1, AFET_HELP_DELIVERED = 2, AFET_HELP_REJECTED = 3, AFET_HELP_FAILED = 4 };
#define AFET_HELP_SLOTS 4
#define AFET_HELP_RATE_N 4         /* bu kadar mesaj ... */
#define AFET_HELP_RATE_MS 60000u   /* ... bu sürede kabul edilir; fazlası reddedilir (görev çevrimi ve kötüye kullanım) */
#define AFET_HELP_EXPIRE_MS 180000u /* ağa çıkamayan/onaylanmayan mesaj bu sürede başarısız sayılır */

typedef struct {
    uint8_t used, esp_seq, state, len, mesh_valid;
    uint16_t mesh_seq;
    uint32_t t_ms;
    uint8_t data[AFET_HELP_PAYLOAD_MAX];
} afet_help_slot_t;

typedef struct {
    afet_help_slot_t s[AFET_HELP_SLOTS];
    uint32_t acc_ms[AFET_HELP_RATE_N];
    uint8_t acc_n, acc_head;
} afet_help_t;

void afet_help_init(afet_help_t *h);
/* Mesajı kabul eder. Dönüş: ESP8266'ya bildirilecek durum (QUEUED, ya da aynı seq tekrar geldiyse mevcut durum,
 * ya da REJECTED: hız sınırı veya yer yok). */
int afet_help_accept(afet_help_t *h, uint8_t esp_seq, const uint8_t *payload, uint8_t len, uint32_t now_ms);
/* Yollanmayı bekleyen en eski mesaj (yoksa NULL) */
afet_help_slot_t *afet_help_next_unsent(afet_help_t *h);
void afet_help_mark_sent(afet_help_slot_t *s, uint16_t mesh_seq);
/* Ağ katmanı sonucu: 1 = ilgili mesaj bulundu (*esp_seq ve *state doldurulur) */
int afet_help_on_result(afet_help_t *h, uint16_t mesh_seq, int delivered, uint8_t *esp_seq, uint8_t *state);
/* Süresi dolan bir mesajı FAILED yapar; 1 = bir tane işlendi (ACK yollanmalı) */
int afet_help_tick(afet_help_t *h, uint32_t now_ms, uint8_t *esp_seq, uint8_t *state);
uint8_t afet_help_pending(const afet_help_t *h);

#endif
