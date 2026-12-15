#include "board.h"
#include "spi.h"
#include "stm32f407.h"
#include "sx127x.h"

/* Airtime ölçümü: farklı uzunlukta paketler yollar, send() ile TX_DONE arasındaki süreyi ölçer
 * ve sx127x_airtime_us() formülüyle karşılaştırır.
 * Derleme: python scripts/build_firmware.py airtime --lora     YAYIN YAPAR: anten takılı olmalı.
 * Toplam yayın süresi yaklaşık 1 saniye (görev çevrimi sınırının çok altında). */

#define LOG_SIZE 2048
volatile char log_buf[LOG_SIZE];
volatile uint32_t log_head;

static void log_c(char c)
{
    log_buf[log_head % LOG_SIZE] = c;
    log_head++;
}

static void log_s(const char *s)
{
    while (*s) {
        log_c(*s++);
    }
}

static void log_u(uint32_t v)
{
    char tmp[11];
    int n = 0;
    do {
        tmp[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v);
    while (n) {
        log_c(tmp[--n]);
    }
}

/* mikrosaniyeyi "ms,x" biçiminde yazar (bir ondalık) */
static void log_ms(uint32_t us)
{
    log_u(us / 1000);
    log_c(',');
    log_u((us % 1000) / 100);
}

static void delay_ms(uint32_t ms)
{
    uint32_t t0 = board_millis();
    while (board_millis() - t0 < ms) {
    }
}

static void hal_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t n)
{
    (void)ctx;
    spi2_transfer(tx, rx, n);
}

/* RESET = PE7: düşür, bırak */
static void hal_reset(void *ctx)
{
    (void)ctx;
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIOEEN;
    (void)RCC_AHB1ENR;
    GPIOE_BSRR = 1u << 7;
    GPIOE_MODER = (GPIOE_MODER & ~(3u << 14)) | (1u << 14);
    GPIOE_BSRR = 1u << (7 + 16);
    delay_ms(10);
    GPIOE_BSRR = 1u << 7;
    delay_ms(10);
}

int main(void)
{
    static sx127x_t radio;
    sx127x_hal_t hal = {hal_xfer, hal_reset, 0};
    sx127x_cfg_t cfg;
    static const uint8_t lengths[] = {8, 19, 32, 48, 64};
    uint8_t buf[64];

    board_init();
    spi2_init();
    sx127x_default_cfg(&cfg);
    log_s("== Airtime ölçümü (SF7, 125 kHz, CR 4/5) ==\n");
    if (sx127x_init(&radio, &hal, &cfg) != SX127X_OK) {
        log_s("modül bulunamadı\n<BITTI>\n");
        board_led(2, 1);
        for (;;) {
        }
    }
    for (unsigned i = 0; i < sizeof(buf); i++) {
        buf[i] = (uint8_t)(0xA0 + i);
    }

    delay_ms(1000);
    for (unsigned k = 0; k < sizeof(lengths); k++) {
        uint32_t len = lengths[k];
        uint32_t sum = 0, n_ok = 0;
        for (int rep = 0; rep < 3; rep++) {
            uint32_t t0 = board_millis();
            if (sx127x_send(&radio, buf, len) != SX127X_OK) {
                continue;
            }
            uint8_t rxb[8];
            size_t rl;
            float rssi;
            while (sx127x_poll(&radio, rxb, sizeof(rxb), &rl, &rssi) != SX127X_EV_TX_DONE) {
                if (board_millis() - t0 > 2000) {
                    break;
                }
            }
            sum += board_millis() - t0;
            n_ok++;
            delay_ms(3000);
        }
        log_s("uzunluk ");
        log_u(len);
        log_s(" bayt: ölçülen ort. ");
        log_u(n_ok ? sum / n_ok : 0);
        log_s(" ms, formül ");
        log_ms(sx127x_airtime_us(&radio, len));
        log_s(" ms\n");
    }
    log_s("<BITTI>\n");
    for (;;) {
    }
}
