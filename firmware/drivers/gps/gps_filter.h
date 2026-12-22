#ifndef GPS_FILTER_H
#define GPS_FILTER_H

#include <stdint.h>

#include "nmea.h"

/* GPS konum süzgeci: kötü kalitedeki ve imkânsız sıçrayan konumları eler, hareketsizken örnekleri ortalar.
 * Böylece raporlanan konum (ve GPS'siz konum tahminini ölçtüğümüz yer gerçeği) daha temiz olur.
 *  - Kalite kapısı: HDOP > max_hdop_x10 veya uydu < min_sats ise fix reddedilir.
 *  - Sıçrama kapısı: son kabul edilen konumdan, geçen süreye ve en yüksek insan hızına göre erişilemeyecek kadar
 *    uzak fix reddedilir. Art arda relock_after kez reddedilirse yeni konuma yeniden kilitlenir.
 *  - Hareketsizken (still = 1) kabul edilen konumların kayan ortalaması alınır (en çok avg_window örnek);
 *    hareketliyken ortalama tutulmaz, son kabul edilen konum olduğu gibi kullanılır.
 *  - Son iyi konum hold_ms boyunca tutulur; kalite kötüleşse bile rapor geçerli kalır, sonra geçersiz olur. */

typedef struct {
    uint16_t max_hdop_x10;   /* varsayılan 25 (HDOP 2,5) */
    uint8_t min_sats;        /* varsayılan 5 */
    uint16_t max_speed_dmps; /* en yüksek insan hızı, desimetre/sn (varsayılan 100 = 10 m/sn) */
    uint16_t slack_m;        /* GPS gürültüsü payı, metre (varsayılan 15) */
    uint8_t relock_after;    /* art arda bu kadar sıçrama reddinden sonra yeniden kilitlen (varsayılan 5) */
    uint8_t avg_window;      /* hareketsizken ortalama penceresi (varsayılan 16) */
    uint32_t hold_ms;        /* son iyi konumu tutma süresi (varsayılan 120000) */
} gpsf_cfg_t;

typedef struct {
    gpsf_cfg_t cfg;
    uint8_t have;
    int32_t lat_udeg, lon_udeg; /* süzülmüş konum */
    uint8_t sats;
    uint16_t hdop_x10;
    uint8_t avg_n;              /* ortalamaya giren örnek sayısı */
    uint8_t jump_rejects;
    uint32_t last_ok_ms;
    uint32_t rej_quality, rej_jump, accepted;
} gpsf_t;

#define GPSF_ACCEPTED 1
#define GPSF_REJECT_QUALITY (-1)
#define GPSF_REJECT_JUMP (-2)
#define GPSF_IGNORED 0 /* fix.valid = 0: bu fix süzgece girmez (kalite sayacı artmaz) */

void gpsf_default_cfg(gpsf_cfg_t *cfg);
void gpsf_init(gpsf_t *f, const gpsf_cfg_t *cfg);
/* Yeni bir fix geldiğinde çağrılır. still: düğüm hareketsiz mi (IMU). */
int gpsf_update(gpsf_t *f, const gps_fix_t *fix, int still, uint32_t now_ms);
/* Süzülmüş konum şu an kullanılabilir mi (tutma süresi dolmadıysa 1)? */
int gpsf_valid(const gpsf_t *f, uint32_t now_ms);

#endif
