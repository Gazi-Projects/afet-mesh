#include "board.h"
#include "spi.h"
#include "stm32f407.h"
#include "sx127x.h"

/* İlk gerçek LoRa denemesi: kart 6 saniyede bir "AFET ping N" yollar, arada dinler.
 * Karşı taraf (Pi: python -m gateway.radio.pingtest) "pong N" ile cevaplar.
 * Derleme: python scripts/build_firmware.py loraping --lora     YAYIN YAPAR: anten takılı olmalı.
 * LED: yeşil yayın bitti, mavi paket alındı, kırmızı modül bulunamadı. */

#define PING_PERIOD_MS 6000u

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

static size_t make_ping(uint8_t *out, uint32_t n)
{
    static const char head[] = "AFET ping ";
    size_t len = 0;
    while (head[len]) {
        out[len] = (uint8_t)head[len];
        len++;
    }
    char tmp[11];
    int d = 0;
    do {
        tmp[d++] = (char)('0' + n % 10);
        n /= 10;
    } while (n);
    while (d) {
        out[len++] = (uint8_t)tmp[--d];
    }
    return len;
}

int main(void)
{
    static sx127x_t radio;
    sx127x_hal_t hal = {hal_xfer, hal_reset, 0};
    sx127x_cfg_t cfg;

    board_init();
    spi2_init();
    sx127x_default_cfg(&cfg);

    log_s("== LoRa ping (433,175 MHz, SF7, 10 dBm) ==\n");
    if (sx127x_init(&radio, &hal, &cfg) != SX127X_OK) {
        log_s("modül bulunamadı: kablo ve beslemeyi kontrol edin\n<BITTI>\n");
        board_led(2, 1);
        for (;;) {
        }
    }
    sx127x_start_rx(&radio);

    uint32_t next_ping = 1000, sent = 0, done = 0, received = 0, green_until = 0, blue_until = 0;
    int summarized = 0;
    for (;;) {
        uint32_t now = board_millis();
        uint8_t buf[64];
        size_t len = 0;
        float rssi = 0;

        int ev = sx127x_poll(&radio, buf, sizeof(buf), &len, &rssi);
        if (ev == SX127X_EV_TX_DONE) {
            done++;
            green_until = now + 100;
        } else if (ev == SX127X_EV_RX_DONE) {
            received++;
            blue_until = now + 200;
            log_s("alındı: \"");
            for (size_t i = 0; i < len; i++) {
                log_c(buf[i] >= 32 && buf[i] < 127 ? (char)buf[i] : '.');
            }
            log_s("\" RSSI -");
            log_u((uint32_t)(-rssi));
            log_s(" dBm\n");
        }

        if (now >= next_ping) {
            uint8_t msg[24];
            size_t n = make_ping(msg, sent + 1);
            if (sx127x_send(&radio, msg, n) == SX127X_OK) {
                sent++;
            }
            next_ping += PING_PERIOD_MS;
        }

        if (!summarized && now >= 20000) {
            summarized = 1;
            log_s("yollanan ");
            log_u(sent);
            log_s(", yayını biten ");
            log_u(done);
            log_s(", alınan ");
            log_u(received);
            log_s("\n<BITTI>\n");
        }
        board_led(0, now < green_until);
        board_led(3, now < blue_until);
    }
}
