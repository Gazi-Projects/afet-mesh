#ifndef AFET_HEALTH_REPORT_H
#define AFET_HEALTH_REPORT_H

#include <stddef.h>
#include <stdint.h>

#include "node.h"

/* Sağlık raporu (rapor türü 6): sekme gecikmesi (RTT) ve düğümün kare sayaçları. Sayaçlar açılıştan beri birikir
 * ve 16 bitte döner (fark alınırken modulo 65536 hesaplanır); açılış süresi yeniden başlamayı ayırt etmeye yarar.
 * Düzen (gateway/receiver/report.py ile aynı), büyük uçlu, 31 bayt:
 *   tür(1)=6, kod(1), açılış_sn(4), rtt_son_ms(2), rtt_ort_ms(2), rtt_maks_ms(2), rtt_örnek(2),
 *   gönderilen(2), onaylanan(2), yeniden(2), vazgeçilen(2), yol_yok(2), güvenlik_düşen(2),
 *   crc_hatalı(2), süzülen(2), modül_arızası(1)
 * RTT değerleri 65535 ms'ye kırpılır. */

#define AFET_HEALTH_KIND 6
#define AFET_HEALTH_BYTES 31

typedef struct {
    uint32_t uptime_s;
    uint32_t rx_crc, rx_filtered; /* uygulamanın (radyo sürücüsü katmanının) tuttuğu sayaçlar */
    uint8_t faults;
} afet_health_extra_t;

size_t afet_health_pack(const afet_stats_t *s, const afet_health_extra_t *x, uint8_t code, uint8_t *out);

#endif
