#include "ili9341.h"

#include <string.h>

#include "font5x7.h"

static void cmd_data(ili9341_t *t, uint8_t cmd, const uint8_t *d, size_t n)
{
    t->hal.cmd(t->hal.ctx, cmd);
    if (n) {
        t->hal.data(t->hal.ctx, d, n);
    }
}

void ili9341_init(ili9341_t *t, const ili9341_hal_t *hal)
{
    t->hal = *hal;
    t->hal.reset(t->hal.ctx, 1);
    t->hal.delay_ms(t->hal.ctx, 5);
    t->hal.reset(t->hal.ctx, 0);
    t->hal.delay_ms(t->hal.ctx, 20);
    t->hal.reset(t->hal.ctx, 1);
    t->hal.delay_ms(t->hal.ctx, 150);
    cmd_data(t, 0x01, 0, 0); /* yazılım sıfırlama */
    t->hal.delay_ms(t->hal.ctx, 150);
    cmd_data(t, 0x28, 0, 0); /* ekran kapalı */
    static const uint8_t cf[] = {0x00, 0x83, 0x30}, ed[] = {0x64, 0x03, 0x12, 0x81}, e8[] = {0x85, 0x01, 0x79},
                         cb[] = {0x39, 0x2C, 0x00, 0x34, 0x02}, f7[] = {0x20}, ea[] = {0x00, 0x00}, c0[] = {0x26},
                         c1[] = {0x11}, c5[] = {0x35, 0x3E}, c7[] = {0xBE}, madctl[] = {0x28} /* yatay, BGR */,
                         pixfmt[] = {0x55} /* 16 bit */, b1[] = {0x00, 0x1B}, f2[] = {0x08}, gamma_set[] = {0x01},
                         e0[] = {0x0F, 0x31, 0x2B, 0x0C, 0x0E, 0x08, 0x4E, 0xF1, 0x37, 0x07, 0x10, 0x03, 0x0E, 0x09, 0x00},
                         e1[] = {0x00, 0x0E, 0x14, 0x03, 0x11, 0x07, 0x31, 0xC1, 0x48, 0x08, 0x0F, 0x0C, 0x31, 0x36, 0x0F},
                         b7[] = {0x07}, b6[] = {0x0A, 0x82, 0x27, 0x00};
    cmd_data(t, 0xCF, cf, sizeof(cf));
    cmd_data(t, 0xED, ed, sizeof(ed));
    cmd_data(t, 0xE8, e8, sizeof(e8));
    cmd_data(t, 0xCB, cb, sizeof(cb));
    cmd_data(t, 0xF7, f7, sizeof(f7));
    cmd_data(t, 0xEA, ea, sizeof(ea));
    cmd_data(t, 0xC0, c0, sizeof(c0));
    cmd_data(t, 0xC1, c1, sizeof(c1));
    cmd_data(t, 0xC5, c5, sizeof(c5));
    cmd_data(t, 0xC7, c7, sizeof(c7));
    cmd_data(t, 0x36, madctl, sizeof(madctl));
    cmd_data(t, 0x3A, pixfmt, sizeof(pixfmt));
    cmd_data(t, 0xB1, b1, sizeof(b1));
    cmd_data(t, 0xF2, f2, sizeof(f2));
    cmd_data(t, 0x26, gamma_set, sizeof(gamma_set));
    cmd_data(t, 0xE0, e0, sizeof(e0));
    cmd_data(t, 0xE1, e1, sizeof(e1));
    cmd_data(t, 0xB7, b7, sizeof(b7));
    cmd_data(t, 0xB6, b6, sizeof(b6));
    cmd_data(t, 0x11, 0, 0); /* uykudan çık */
    t->hal.delay_ms(t->hal.ctx, 150);
    cmd_data(t, 0x29, 0, 0); /* ekran açık */
    t->hal.delay_ms(t->hal.ctx, 20);
    ili9341_fill_rect(t, 0, 0, ILI_W, ILI_H, ILI_BLACK);
}

static void set_window(ili9341_t *t, int x0, int y0, int x1, int y1)
{
    uint8_t col[4] = {(uint8_t)(x0 >> 8), (uint8_t)x0, (uint8_t)(x1 >> 8), (uint8_t)x1};
    uint8_t pag[4] = {(uint8_t)(y0 >> 8), (uint8_t)y0, (uint8_t)(y1 >> 8), (uint8_t)y1};
    cmd_data(t, 0x2A, col, 4);
    cmd_data(t, 0x2B, pag, 4);
    t->hal.cmd(t->hal.ctx, 0x2C);
}

/* Dikdörtgeni ekrana sığdırır; tamamen dışarıdaysa 0 döner */
static int clip(int *x, int *y, int *w, int *h)
{
    if (*x < 0) {
        *w += *x;
        *x = 0;
    }
    if (*y < 0) {
        *h += *y;
        *y = 0;
    }
    if (*x + *w > ILI_W) {
        *w = ILI_W - *x;
    }
    if (*y + *h > ILI_H) {
        *h = ILI_H - *y;
    }
    return *w > 0 && *h > 0;
}

void ili9341_fill_rect(ili9341_t *t, int x, int y, int w, int h, uint16_t color)
{
    if (!clip(&x, &y, &w, &h)) {
        return;
    }
    set_window(t, x, y, x + w - 1, y + h - 1);
    uint8_t line[64];
    for (size_t i = 0; i < sizeof(line); i += 2) {
        line[i] = (uint8_t)(color >> 8);
        line[i + 1] = (uint8_t)color;
    }
    uint32_t left = (uint32_t)w * (uint32_t)h * 2u;
    while (left) {
        size_t n = left > sizeof(line) ? sizeof(line) : left;
        t->hal.data(t->hal.ctx, line, n);
        left -= n;
    }
}

void ili9341_pixel(ili9341_t *t, int x, int y, uint16_t color)
{
    ili9341_fill_rect(t, x, y, 1, 1, color);
}

void ili9341_line(ili9341_t *t, int x0, int y0, int x1, int y1, uint16_t color)
{
    int dx = x1 > x0 ? x1 - x0 : x0 - x1, sx = x0 < x1 ? 1 : -1;
    int dy = y1 > y0 ? y0 - y1 : y1 - y0, sy = y0 < y1 ? 1 : -1; /* dy negatif */
    int err = dx + dy;
    for (;;) {
        ili9341_pixel(t, x0, y0, color);
        if (x0 == x1 && y0 == y1) {
            break;
        }
        int e2 = 2 * err;
        if (e2 >= dy) {
            err += dy;
            x0 += sx;
        }
        if (e2 <= dx) {
            err += dx;
            y0 += sy;
        }
    }
}

void ili9341_circle(ili9341_t *t, int cx, int cy, int r, uint16_t color)
{
    int x = r, y = 0, err = 1 - r;
    while (x >= y) {
        ili9341_pixel(t, cx + x, cy + y, color);
        ili9341_pixel(t, cx - x, cy + y, color);
        ili9341_pixel(t, cx + x, cy - y, color);
        ili9341_pixel(t, cx - x, cy - y, color);
        ili9341_pixel(t, cx + y, cy + x, color);
        ili9341_pixel(t, cx - y, cy + x, color);
        ili9341_pixel(t, cx + y, cy - x, color);
        ili9341_pixel(t, cx - y, cy - x, color);
        y++;
        if (err < 0) {
            err += 2 * y + 1;
        } else {
            x--;
            err += 2 * (y - x) + 1;
        }
    }
}

int ili9341_text(ili9341_t *t, int x, int y, const char *s, uint16_t fg, uint16_t bg, int scale)
{
    if (scale < 1) {
        scale = 1;
    }
    if (scale > ILI_MAX_TEXT_SCALE) {
        scale = ILI_MAX_TEXT_SCALE;
    }
    int cw = 6 * scale, ch = 8 * scale;
    uint8_t cell[6 * ILI_MAX_TEXT_SCALE * 8 * ILI_MAX_TEXT_SCALE * 2];
    int drawn = 0;
    for (; *s; s++) {
        unsigned c = (unsigned char)*s;
        if (c < FONT5X7_FIRST || c > FONT5X7_LAST) {
            c = '?';
        }
        const uint8_t *g = &font5x7[(c - FONT5X7_FIRST) * 5];
        int px = x + drawn;
        drawn += cw;
        if (px >= ILI_W || px + cw <= 0 || y >= ILI_H || y + ch <= 0) {
            continue;
        }
        size_t k = 0;
        for (int row = 0; row < ch; row++) {
            int gr = row / scale; /* 0..7; 7. satır boşluk */
            for (int col = 0; col < cw; col++) {
                int gc = col / scale; /* 0..5; 5. sütun boşluk */
                int on = gc < 5 && gr < 7 && ((g[gc] >> gr) & 1);
                uint16_t v = on ? fg : bg;
                cell[k++] = (uint8_t)(v >> 8);
                cell[k++] = (uint8_t)v;
            }
        }
        int x0 = px, y0 = y, w = cw, h = ch;
        if (x0 >= 0 && y0 >= 0 && x0 + w <= ILI_W && y0 + h <= ILI_H) {
            set_window(t, x0, y0, x0 + w - 1, y0 + h - 1);
            t->hal.data(t->hal.ctx, cell, k);
        } else { /* kenarda kırpılan karakter: piksel piksel */
            for (int row = 0; row < ch; row++) {
                for (int col = 0; col < cw; col++) {
                    size_t o = ((size_t)row * (size_t)cw + (size_t)col) * 2u;
                    ili9341_pixel(t, px + col, y + row, (uint16_t)((cell[o] << 8) | cell[o + 1]));
                }
            }
        }
    }
    return drawn;
}
