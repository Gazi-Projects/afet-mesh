#ifndef KEYPAD_H
#define KEYPAD_H

#include <stdint.h>

/* 4x4 matris tuş takımı: satırlar çıkış (sırayla düşük çekilir), sütunlar girdi (yukarı çekmeli).
 * Yerleşim (satır, sütun):   1 2 3 A / 4 5 6 B / 7 8 9 C / * 0 # D
 * Gürültü için her tuş KEYPAD_DEBOUNCE_SCANS ardışık taramada aynı görünmeden basılmış sayılmaz. */
#define KEYPAD_ROWS 4
#define KEYPAD_COLS 4
#define KEYPAD_DEBOUNCE_SCANS 3
#define KEYPAD_NONE 0

typedef struct {
    void (*select_row)(void *ctx, int row); /* row = 0..3 satırı düşük çeker, diğerlerini yüksek; -1 hepsini bırakır */
    uint8_t (*read_cols)(void *ctx);        /* bit c = 1: sütun c düşük (tuş basılı) */
    void *ctx;
} keypad_hal_t;

typedef struct {
    keypad_hal_t hal;
    uint16_t raw;       /* son taramadaki basılı tuşlar (bit = satır*4 + sütun) */
    uint16_t candidate; /* kararlı olma sürecindeki durum */
    uint8_t stable_n;
    uint16_t stable;    /* debounce'dan geçmiş durum */
} keypad_t;

void keypad_init(keypad_t *k, const keypad_hal_t *hal);
/* Bir tarama yapar (ana döngüden en az ~5 ms'de bir çağrılır). Yeni basılan tuşun karakteri, yoksa KEYPAD_NONE. */
char keypad_scan(keypad_t *k);
/* Şu an basılı kararlı tuş sayısı (aynı anda birden fazla basılmışsa) */
int keypad_pressed_count(const keypad_t *k);

#endif
