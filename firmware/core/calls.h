#ifndef AFET_CALLS_H
#define AFET_CALLS_H

#include <stddef.h>
#include <stdint.h>

/* Düğümün çevresindeki yardım çağrıları (tür 7). Düğüm, kendi üzerinden geçen ve radyo menzilinde duyduğu çağrıları
 * burada tutar; ekranda "Çağrılar" listesi buradan çizilir. Tam liste yalnızca gateway'dedir (panel).
 * Sessiz alarm (kod 7) ve check-in (kod 8) listeye alınmaz: baskı altındaki biri varken yakındaki ekranda
 * görünmemelidir, check-in ise yardım çağrısı değildir. */

#define AFET_CALLS_MAX 8
#define AFET_CALLS_SEEN 16
#define AFET_CALLS_TEXT 24
#define AFET_CALLS_EXPIRE_MS (30u * 60u * 1000u) /* 30 dk sonra liste dışı */

typedef struct {
    uint8_t used, src, code, people, has_pos, node_pos;
    int32_t lat_udeg, lon_udeg;
    char text[AFET_CALLS_TEXT + 1];
    uint32_t counter;
    uint32_t t_ms; /* alındığı an (yerel saat) */
} afet_call_t;

typedef struct {
    afet_call_t c[AFET_CALLS_MAX];
    struct { uint8_t src; uint32_t counter; uint8_t used; } seen[AFET_CALLS_SEEN]; /* aynı kareyi iki kez saymamak için */
    uint8_t seen_head;
    uint32_t added; /* eklenen toplam çağrı: arayüz "yeni çağrı var" için sayar */
} afet_calls_t;

void afet_calls_init(afet_calls_t *l);
/* Ağdan çözülmüş bir yük (tür 7) gelince çağrılır. Dönüş: 1 = listeye yeni çağrı eklendi/güncellendi,
 * 0 = yok sayıldı (başka tür, sessiz alarm, kopya, bozuk). Kod 1 (güvendeyim) aynı kaynağın çağrılarını siler. */
int afet_calls_add(afet_calls_t *l, uint8_t src, uint32_t counter, const uint8_t *payload, size_t len, uint32_t now_ms);
/* Süresi dolanları atar. */
void afet_calls_expire(afet_calls_t *l, uint32_t now_ms);
/* Acillik sırasına dizer (kaçırılan check-in, enkaz, yaralı, yardım, su/yiyecek, diğer; eşitse yeni önce).
 * idx'e en çok max indeks yazar, sayıyı döner. */
int afet_calls_order(const afet_calls_t *l, uint32_t now_ms, uint8_t *idx, int max);
int afet_calls_urgency(uint8_t code);

#endif
