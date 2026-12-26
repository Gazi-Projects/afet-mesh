#ifndef AFET_CONFIG_H
#define AFET_CONFIG_H

#include <stddef.h>
#include <stdint.h>

/* Paket biçimi (docs/protokol.md ile aynı) */
#define AFET_HEADER_BYTES 8
#define AFET_TAG_BYTES 4
#define AFET_MAX_PAYLOAD 64
#define AFET_MAX_FRAME (AFET_HEADER_BYTES + AFET_MAX_PAYLOAD + AFET_TAG_BYTES)
#define AFET_BROADCAST 255
/* Gateway'in aşağı yön (ekip yanıtı) kareleri için ayrı kaynak kimliği: kendi sayacı vardır, bu yüzden seyrek gelen
 * yanıtlarda sayaç sıçraması (jump) olmaz. Düğüm kimlikleri 2..31 olduğundan çakışmaz. */
#define AFET_DOWNLINK_ID 254

enum { AFET_HELLO = 1, AFET_DATA = 2, AFET_ACK = 3, AFET_RERR = 4 };

/* Güvenlik */
#define AFET_MAX_JUMP 1024u
#define AFET_LATE_WINDOW 32u
/* Sayaç eşitleme (sim/security.py ile aynı): uzun süre sessiz kalan kaynaktan büyük sıçrama, art arda 3 tutarlı kare gelirse kabul */
#define AFET_RESYNC_QUIET_MS 120000u
#define AFET_RESYNC_FRAMES 3u
#define AFET_RESYNC_MAX_WRAPS 9u
#define AFET_DUP_WINDOW_MS 30000u
#define AFET_ALARM_WINDOW_MS 60000u
#define AFET_ALARM_COUNT 3u
#ifndef AFET_HIST
#define AFET_HIST 64
#endif
#ifndef AFET_MAX_SRC
#define AFET_MAX_SRC 16 /* kaynak sayısı; RAM'i belirler (kaynak başına ~1 KB). Derlerken -DAFET_MAX_SRC=n ile değiştirilebilir. */
#endif
#define AFET_EVENTS 8

/* Yönlendirme */
#define AFET_INFINITY 255
#define AFET_MAX_CANDS 8
#define AFET_SEQ_MOD 65536u

#endif
