#ifndef ILI9341_H
#define ILI9341_H

#include <stddef.h>
#include <stdint.h>

/* ILI9341 2,8" TFT (SPI, 4 telli: SCK, MOSI, CS, DC + RESET). Yatay yön, 320x240, RGB565.
 * Donanım erişimi hal ile verilir (SPI + DC/CS/RESET pinleri); böylece sürücü bilgisayarda sahte HAL ile sınanır. */
#define ILI_W 320
#define ILI_H 240
#define ILI_RGB(r, g, b) ((uint16_t)((((r) & 0xF8) << 8) | (((g) & 0xFC) << 3) | (((b) & 0xF8) >> 3)))
#define ILI_BLACK 0x0000
#define ILI_WHITE 0xFFFF
#define ILI_MAX_TEXT_SCALE 3

typedef struct {
    void (*cmd)(void *ctx, uint8_t cmd);                      /* DC = 0, bir bayt */
    void (*data)(void *ctx, const uint8_t *buf, size_t len);  /* DC = 1; CS komutla birlikte çerçevelenir */
    void (*reset)(void *ctx, int level);                      /* RESET pinini sürer */
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} ili9341_hal_t;

typedef struct {
    ili9341_hal_t hal;
} ili9341_t;

void ili9341_init(ili9341_t *t, const ili9341_hal_t *hal);
void ili9341_fill_rect(ili9341_t *t, int x, int y, int w, int h, uint16_t color);
void ili9341_pixel(ili9341_t *t, int x, int y, uint16_t color);
void ili9341_line(ili9341_t *t, int x0, int y0, int x1, int y1, uint16_t color);
void ili9341_circle(ili9341_t *t, int cx, int cy, int r, uint16_t color); /* çember çizgisi */
/* Yazı: karakter hücresi (6*scale) x (8*scale), arka plan bg ile doldurulur. ASCII dışı karakter '?' çizilir.
 * Dönüş: çizilen genişlik (piksel). */
int ili9341_text(ili9341_t *t, int x, int y, const char *s, uint16_t fg, uint16_t bg, int scale);

#endif
