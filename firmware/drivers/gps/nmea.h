#ifndef NMEA_H
#define NMEA_H

#include <stddef.h>
#include <stdint.h>

/* NMEA 0183 cümlelerinden konum çıkarır (GGA). Donanımdan bağımsız: baytlar dışarıdan verilir.
 * Konum tamsayıdır: derece * 1e6 (mikroderece), güney ve batı negatif. */

typedef struct {
    uint8_t valid;     /* 1: fix var (GGA kalitesi > 0) */
    int32_t lat_udeg;  /* enlem, mikroderece */
    int32_t lon_udeg;  /* boylam, mikroderece */
    uint8_t sats;      /* kullanılan uydu sayısı */
    uint16_t hdop_x10; /* yatay doğruluk çarpanı * 10 (0.9 -> 9) */
    int32_t alt_dm;    /* deniz seviyesinden yükseklik, desimetre */
    uint32_t utc_s;    /* günün saniyesi (hh*3600 + mm*60 + ss) */
} gps_fix_t;

#define NMEA_IGNORED 0 /* geçerli ama ilgilenmediğimiz cümle */
#define NMEA_UPDATED 1 /* fix güncellendi */
#define NMEA_BAD (-1)  /* bozuk: sağlama toplamı veya biçim hatası */

#define NMEA_MAX_LINE 100 /* standart en çok 82 karakter */

typedef struct {
    char buf[NMEA_MAX_LINE];
    size_t len;
    uint8_t overflow; /* satır çok uzun: bir sonraki '$'a kadar at */
} nmea_t;

/* Sağlama toplamı doğruysa 1, değilse 0. line: '$' ile başlayan, '\0' ile biten satır. */
int nmea_checksum_ok(const char *line);

/* Tek bir satırı ayrıştırır; GGA ise fix'i günceller. */
int nmea_parse(const char *line, gps_fix_t *fix);

void nmea_init(nmea_t *n);
/* UART'tan gelen her bayt için çağrılır. Satır tamamlanınca nmea_parse sonucunu döndürür, aksi halde NMEA_IGNORED. */
int nmea_feed(nmea_t *n, char c, gps_fix_t *fix);

#endif
