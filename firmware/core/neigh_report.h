#ifndef AFET_NEIGH_REPORT_H
#define AFET_NEIGH_REPORT_H

#include <stddef.h>
#include <stdint.h>

#include "node.h"

/* Komşu raporu (rapor türü 5): düğümün duyduğu en güçlü komşuların RSSI/SNR ortalaması. GPS'siz konum için:
 * gateway, düğümler arası bağlantı gücünü (çapalara göre) bu rapordan öğrenir.
 * Düzen (gateway/receiver/report.py ile aynı), büyük uçlu:
 *   tür(1)=5, kod(1), sayı(1), sayı kez { komşu kimliği(1), RSSI dBm (int8), SNR*4 (int8, -128 = bilinmiyor), yaş sn (1) }
 * En çok AFET_NEIGH_REPORT_MAX komşu (en güçlü RSSI ortalamasından başlayarak). Yaş, son HELLO'dan beri geçen süredir
 * (255'e kırpılır). timeout_ms'den eski komşular alınmaz. */

#define AFET_NEIGH_KIND 5
#define AFET_NEIGH_REPORT_MAX 4
#define AFET_NEIGH_ENTRY_BYTES 4
#define AFET_NEIGH_REPORT_MAX_BYTES (3 + AFET_NEIGH_REPORT_MAX * AFET_NEIGH_ENTRY_BYTES)
#define AFET_NEIGH_SNR_UNKNOWN (-128)

/* out en az AFET_NEIGH_REPORT_MAX_BYTES bayt olmalı. Yazılan bayt sayısını döndürür. */
size_t afet_neigh_pack(const afet_neigh_t *tbl, size_t tbl_len, uint32_t now_ms, uint32_t timeout_ms, uint8_t code,
                       uint8_t *out);

#endif
