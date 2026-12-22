#include "keypad.h"

#include <string.h>

static const char LAYOUT[KEYPAD_ROWS][KEYPAD_COLS] = {
    {'1', '2', '3', 'A'}, {'4', '5', '6', 'B'}, {'7', '8', '9', 'C'}, {'*', '0', '#', 'D'}};

void keypad_init(keypad_t *k, const keypad_hal_t *hal)
{
    memset(k, 0, sizeof(*k));
    k->hal = *hal;
    k->hal.select_row(k->hal.ctx, -1);
}

static uint16_t read_matrix(keypad_t *k)
{
    uint16_t m = 0;
    for (int r = 0; r < KEYPAD_ROWS; r++) {
        k->hal.select_row(k->hal.ctx, r);
        uint8_t cols = k->hal.read_cols(k->hal.ctx) & 0x0Fu;
        m |= (uint16_t)((uint16_t)cols << (r * 4));
    }
    k->hal.select_row(k->hal.ctx, -1);
    return m;
}

char keypad_scan(keypad_t *k)
{
    uint16_t now = read_matrix(k);
    k->raw = now;
    if (now != k->candidate) {
        k->candidate = now;
        k->stable_n = 1;
        return KEYPAD_NONE;
    }
    if (k->stable_n < KEYPAD_DEBOUNCE_SCANS) {
        k->stable_n++;
        if (k->stable_n < KEYPAD_DEBOUNCE_SCANS) {
            return KEYPAD_NONE;
        }
    } else {
        return KEYPAD_NONE; /* durum zaten işlendi */
    }
    /* Durum yeni kararlı oldu: yeni basılan tuşlar (önceki kararlı durumda olmayanlar) */
    uint16_t pressed = (uint16_t)(now & ~k->stable);
    k->stable = now;
    if (!pressed) {
        return KEYPAD_NONE;
    }
    /* Hayalet tuş (ghosting) korunması: ikiden fazla eşzamanlı tuş geçersiz sayılır */
    if (keypad_pressed_count(k) > 2) {
        return KEYPAD_NONE;
    }
    for (int i = 0; i < 16; i++) {
        if (pressed & (1u << i)) {
            return LAYOUT[i / 4][i % 4];
        }
    }
    return KEYPAD_NONE;
}

int keypad_pressed_count(const keypad_t *k)
{
    int n = 0;
    for (int i = 0; i < 16; i++) {
        n += (k->stable >> i) & 1;
    }
    return n;
}
