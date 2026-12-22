#ifndef AFET_RADAR_H
#define AFET_RADAR_H

#include <stdint.h>

/* Konum ve mesafe hesapları (TFT "radar" ekranı için). Pusula yok: yön yalnızca GPS koordinatlarından, kuzeye göre. */

/* RSSI'dan mesafe tahmini (log-mesafe modeli): d = 10^((rssi_1m - rssi) / (10 n)).
 * Varsayılanlar (rssi_1m = -30 dBm, n = 2,7) yer ölçümlerinden önceki kaba değerlerdir; saha testi sonrası
 * -DRSSI_1M ve -DPATHLOSS_N_X10 ile güncellenir (scripts/saha_analiz.py yol kaybı uyumu verir). */
#define AFET_RADAR_RSSI_1M_DBM (-30.0f)
#define AFET_RADAR_PATHLOSS_N 2.7f

float afet_radar_dist_from_rssi(float rssi_dbm, float rssi_1m_dbm, float n);

/* İki GPS noktası arası mesafe (m) ve ilk yön (derece, kuzey = 0, saat yönü). Kısa mesafeler için düzlemsel yaklaşım. */
void afet_radar_geo(int32_t lat1_udeg, int32_t lon1_udeg, int32_t lat2_udeg, int32_t lon2_udeg, float *dist_m, float *bearing_deg);

/* Mesafeyi ekran yarıçapına çevirir (logaritmik: yakın düğümler ayırt edilir, uzaklar sığar). max_m'de piksel = r_max. */
int afet_radar_radius_px(float dist_m, float max_m, int r_max);

/* Yön derecesini 8 yönlü kısaltmaya çevirir ("K", "KD", "D", ...; ASCII). */
const char *afet_radar_compass8(float bearing_deg);

#endif
