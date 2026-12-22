#include "ui_hw.h"

#include <string.h>

#include "board.h"
#include "ili9341.h"
#include "keypad.h"
#include "stm32f407.h"

#define PIN_BASE 0x080C0000u /* sektör 10, 128 KB; sektör 11 güvenlik sayacına ayrılı */
#define PIN_SLOTS (131072u / AFET_PIN_REC_BYTES)
#define ERASED 0xFFFFFFFFu

#define TFT_DC (1u << 9)
#define TFT_RST (1u << 10)
#define TFT_CS (1u << 11)
#define BUZZER (1u << 2)
#define ACCEL_CS (1u << 3)

static ili9341_t tft;
static keypad_t keypad;
static afet_gfx_t gfx;

static void gpio_e_set(uint32_t mask, int level)
{
    GPIOE_BSRR = level ? mask : (mask << 16);
}

static void spi1_write(const uint8_t *b, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        while (!(SPI1_SR & SPI_SR_TXE)) {
        }
        SPI1_DR = b[i];
    }
    while (!(SPI1_SR & SPI_SR_TXE)) {
    }
    while (SPI1_SR & SPI_SR_BSY) {
    }
    (void)SPI1_DR; /* taşma bayrağını temizler (alınan veri kullanılmaz) */
    (void)SPI1_SR;
}

static void hal_cmd(void *ctx, uint8_t c)
{
    (void)ctx;
    gpio_e_set(TFT_DC, 0);
    gpio_e_set(TFT_CS, 0);
    spi1_write(&c, 1);
    gpio_e_set(TFT_CS, 1);
}

static void hal_data(void *ctx, const uint8_t *b, size_t n)
{
    (void)ctx;
    gpio_e_set(TFT_DC, 1);
    gpio_e_set(TFT_CS, 0);
    spi1_write(b, n);
    gpio_e_set(TFT_CS, 1);
}

static void hal_reset(void *ctx, int level)
{
    (void)ctx;
    gpio_e_set(TFT_RST, level);
}

static void hal_delay(void *ctx, uint32_t ms)
{
    (void)ctx;
    uint32_t t = board_millis();
    while (board_millis() - t < ms) {
    }
}

/* Satırlar PD0..PD3: seçilen satır düşük, diğerleri açık-savak gibi bırakılır (yüksek). Sütun girişleri PD6/7/10/11 */
static void kp_select(void *ctx, int row)
{
    (void)ctx;
    uint32_t out = 0xFu;
    if (row >= 0 && row < 4) {
        out &= ~(1u << row);
    }
    GPIOD_BSRR = (out) | ((~out & 0xFu) << 16);
}

static uint8_t kp_read(void *ctx)
{
    (void)ctx;
    for (volatile int i = 0; i < 200; i++) { /* satır değişince hat otursun (birkaç mikrosaniye) */
    }
    uint32_t idr = GPIOD_IDR;
    uint8_t r = 0;
    r |= (uint8_t)(!(idr & (1u << 6)) << 0);
    r |= (uint8_t)(!(idr & (1u << 7)) << 1);
    r |= (uint8_t)(!(idr & (1u << 10)) << 2);
    r |= (uint8_t)(!(idr & (1u << 11)) << 3);
    return r;
}

static void g_fill(void *c, int x, int y, int w, int h, uint16_t col)
{
    (void)c;
    ili9341_fill_rect(&tft, x, y, w, h, col);
}

static int g_text(void *c, int x, int y, const char *s, uint16_t fg, uint16_t bg, int sc)
{
    (void)c;
    return ili9341_text(&tft, x, y, s, fg, bg, sc);
}

static void g_line(void *c, int x0, int y0, int x1, int y1, uint16_t col)
{
    (void)c;
    ili9341_line(&tft, x0, y0, x1, y1, col);
}

static void g_circle(void *c, int cx, int cy, int r, uint16_t col)
{
    (void)c;
    ili9341_circle(&tft, cx, cy, r, col);
}

static void g_buzz(void *c, int on)
{
    (void)c;
    gpio_e_set(BUZZER, on);
}

void ui_hw_init(void)
{
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIOAEN | RCC_AHB1ENR_GPIODEN | RCC_AHB1ENR_GPIOEEN;
    RCC_APB2ENR |= RCC_APB2ENR_SPI1EN;
    RCC_AHB2ENR |= RCC_AHB2ENR_RNGEN;
    (void)RCC_APB2ENR;

    /* PE2 zil, PE3 ivmeölçer CS (yüksek), PE9/10/11 TFT: hepsi çıkış, önce seviye sonra mod */
    GPIOE_BSRR = ACCEL_CS | TFT_CS | TFT_RST;
    GPIOE_MODER = (GPIOE_MODER & ~((3u << 4) | (3u << 6) | (3u << 18) | (3u << 20) | (3u << 22))) |
                  (1u << 4) | (1u << 6) | (1u << 18) | (1u << 20) | (1u << 22);
    GPIOE_OSPEEDR |= (3u << 18) | (3u << 20) | (3u << 22);

    /* PA5 SCK, PA7 MOSI: AF5, yüksek hız */
    GPIOA_AFRL = (GPIOA_AFRL & ~((0xFu << 20) | (0xFu << 28))) | (5u << 20) | (5u << 28);
    GPIOA_OSPEEDR |= (3u << 10) | (3u << 14);
    GPIOA_MODER = (GPIOA_MODER & ~((3u << 10) | (3u << 14))) | (2u << 10) | (2u << 14);

    /* SPI1 (APB2 84 MHz) / 8 = 10,5 MHz, mod 0, yalnızca gönderim */
    SPI1_CR1 = SPI_CR1_MSTR | SPI_CR1_SSM | SPI_CR1_SSI | (2u << 3);
    SPI1_CR1 |= SPI_CR1_SPE;

    /* Tuş takımı: PD0..PD3 çıkış (yüksek), PD6/7/10/11 giriş + yukarı çekme. PD8/PD9 USART3'e (ESP) aittir: dokunulmaz */
    GPIOD_BSRR = 0xFu;
    GPIOD_MODER = (GPIOD_MODER & ~0xFFu) | 0x55u;
    GPIOD_MODER &= ~((3u << 12) | (3u << 14) | (3u << 20) | (3u << 22));
    GPIOD_PUPDR = (GPIOD_PUPDR & ~((3u << 12) | (3u << 14) | (3u << 20) | (3u << 22))) |
                  (1u << 12) | (1u << 14) | (1u << 20) | (1u << 22);

    ili9341_hal_t hal = {hal_cmd, hal_data, hal_reset, hal_delay, 0};
    ili9341_init(&tft, &hal);
    keypad_hal_t khal = {kp_select, kp_read, 0};
    keypad_init(&keypad, &khal);
    gfx.fill = g_fill;
    gfx.text = g_text;
    gfx.line = g_line;
    gfx.circle = g_circle;
    gfx.buzz = g_buzz;
    gfx.ctx = 0;
}

const afet_gfx_t *ui_hw_gfx(void)
{
    return &gfx;
}

char ui_hw_key(void)
{
    return keypad_scan(&keypad);
}

/* ---- PIN deposu: sektör 10'a 64 baytlık kayıtlar eklenir (silmeden); sektör dolunca bir kez silinir ---- */
#define FLASH_SR_BSY (1u << 16)
#define FLASH_CR_PG (1u << 0)
#define FLASH_CR_SER (1u << 1)
#define FLASH_CR_STRT (1u << 16)
#define FLASH_CR_LOCK (1u << 31)
#define FLASH_CR_PSIZE_X32 (2u << 8)
#define FLASH_SECTOR 10u

static const volatile uint32_t *slot(uint32_t i)
{
    return (const volatile uint32_t *)(PIN_BASE + i * AFET_PIN_REC_BYTES);
}

static int slot_free(uint32_t i)
{
    for (int w = 0; w < AFET_PIN_REC_BYTES / 4; w++) {
        if (slot(i)[w] != ERASED) {
            return 0;
        }
    }
    return 1;
}

static uint32_t first_free(void)
{
    uint32_t i = 0;
    while (i < PIN_SLOTS && !slot_free(i)) {
        i++;
    }
    return i;
}

static void fl_wait(void)
{
    while (FLASH_SR & FLASH_SR_BSY) {
    }
}

static int store_load(void *ctx, uint8_t rec[AFET_PIN_REC_BYTES])
{
    (void)ctx;
    uint32_t n = first_free();
    if (n == 0) {
        return 0;
    }
    memcpy(rec, (const void *)slot(n - 1), AFET_PIN_REC_BYTES); /* geçerliliği (CRC) afet_pin_init denetler */
    return 1;
}

static void store_save(void *ctx, const uint8_t rec[AFET_PIN_REC_BYTES])
{
    (void)ctx;
    uint32_t n = first_free();
    if (FLASH_CR & FLASH_CR_LOCK) {
        FLASH_KEYR = 0x45670123u;
        FLASH_KEYR = 0xCDEF89ABu;
    }
    fl_wait();
    FLASH_SR = 0xF3u;
    if (n >= PIN_SLOTS) { /* sektör dolu: sildikten sonra yalnızca yeni kayıt kalır (watchdog'a dikkat: ~1-2 sn sürebilir) */
        FLASH_CR = FLASH_CR_SER | (FLASH_SECTOR << 3) | FLASH_CR_PSIZE_X32;
        FLASH_CR |= FLASH_CR_STRT;
        fl_wait();
        FLASH_CR = FLASH_CR_PSIZE_X32;
        n = 0;
    }
    FLASH_CR = FLASH_CR_PG | FLASH_CR_PSIZE_X32;
    for (int w = 0; w < AFET_PIN_REC_BYTES / 4; w++) {
        uint32_t v;
        memcpy(&v, rec + 4 * w, 4);
        ((volatile uint32_t *)(PIN_BASE + n * AFET_PIN_REC_BYTES))[w] = v;
        fl_wait();
    }
    FLASH_CR &= ~FLASH_CR_PG;
    FLASH_CR |= FLASH_CR_LOCK;
    uint32_t acr = FLASH_ACR; /* veri önbelleğini boşalt */
    FLASH_ACR = acr & ~(1u << 10);
    FLASH_ACR |= (1u << 12);
    FLASH_ACR &= ~(1u << 12);
    FLASH_ACR = acr;
}

static const afet_pin_store_t store = {store_load, store_save, 0};

const afet_pin_store_t *ui_hw_pin_store(void)
{
    return &store;
}

/* Tuz için rastgelelik: donanım RNG'si (PLL açıkken); yoksa çevrim sayacı + benzersiz çip kimliği karışımı */
void ui_hw_rand(void *ctx, uint8_t *out, size_t n)
{
    (void)ctx;
    RNG_CR |= (1u << 2);
    const volatile uint32_t *uid = (const volatile uint32_t *)0x1FFF7A10u;
    for (size_t i = 0; i < n; i += 4) {
        uint32_t w = 0;
        int got = 0;
        for (uint32_t t = 0; t < 100000u && !got; t++) {
            if (RNG_SR & 1u) {
                w = RNG_DR;
                got = 1;
            }
        }
        if (!got) {
            w = DWT_CYCCNT ^ (board_millis() * 2654435761u) ^ uid[(i / 4) % 3];
        }
        w ^= uid[(i / 4) % 3] * 40503u;
        for (size_t k = 0; k < 4 && i + k < n; k++) {
            out[i + k] = (uint8_t)(w >> (8 * k));
        }
    }
}
