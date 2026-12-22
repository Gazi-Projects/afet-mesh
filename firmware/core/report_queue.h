#ifndef AFET_REPORT_QUEUE_H
#define AFET_REPORT_QUEUE_H

#include <stddef.h>
#include <stdint.h>

/* Yol yokken (ağ koptuğunda) raporları saklayan küçük FIFO: yol gelince sırayla yollanır, böylece iyileşme sırasında
 * veri kaybolmaz. Kuyruk doluysa EN ESKİ rapor atılır (yeni konum daha değerlidir). RAM'de tutulur: düğüm yeniden
 * başlarsa kuyruk kaybolur (bilinçli sadelik: flash aşınması ve karmaşıklık yok).
 * Geç gönderilen rapor, raporun alındığı yer ile alındığı anın farklı olduğu anlamına gelir; saha raporunda
 * "gecikmeli" bayrağı bunu işaretler, analiz bu raporları RSSI-mesafe ölçümlerine katmaz. */

#define AFET_RQ_SLOTS 8
#define AFET_RQ_MAX_LEN 40

typedef struct {
    uint8_t data[AFET_RQ_SLOTS][AFET_RQ_MAX_LEN];
    uint8_t len[AFET_RQ_SLOTS];
    uint8_t head, count;
    uint32_t pushed, dropped; /* toplam saklanan ve doluluk yüzünden atılan */
} afet_rq_t;

void afet_rq_init(afet_rq_t *q);
/* Sona ekler; doluysa en eskiyi atar. len > AFET_RQ_MAX_LEN ise 0 döner (eklenmez), aksi halde 1. */
int afet_rq_push(afet_rq_t *q, const uint8_t *data, size_t len);
/* En eski raporu verir (çıkarmaz). Boşsa NULL. */
const uint8_t *afet_rq_peek(const afet_rq_t *q, size_t *len);
void afet_rq_pop(afet_rq_t *q);

#endif
