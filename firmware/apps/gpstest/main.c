#include "board.h"
#include "nmea.h"
#include "stm32f407.h"
#include "uart.h"

/* GPS modülü denemesi: USART2 (PA3 = RX <- modülün TX'i, PA2 = TX -> modülün RX'i), 9600 baud.
 * 30 saniye çalışır, 5 saniyede bir durum yazar, sonunda <BITTI> yazar.
 * Çıktıyı okumak: python scripts/flash.py gpstest --log --wait 35
 * Derleme: python scripts/build_firmware.py gpstest --gps
 * LED: yeşil = GPS'ten bayt geliyor, turuncu = konum (fix) var. */

#define GPS_BAUD 9600u
#define RUN_MS 30000u
#define REPORT_MS 5000u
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
    char tmp[10];
    int n = 0;
    do {
        tmp[n++] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v);
    while (n) {
        log_c(tmp[--n]);
    }
}

/* mikroderece -> "-12.345678" */
static void log_deg(int32_t udeg)
{
    uint32_t a = (uint32_t)udeg;
    if (udeg < 0) {
        log_c('-');
        a = (uint32_t)(-udeg);
    }
    log_u(a / 1000000u);
    log_c('.');
    uint32_t f = a % 1000000u;
    for (uint32_t d = 100000u; d > 0; d /= 10u) {
        log_c((char)('0' + (f / d) % 10u));
    }
}

int main(void)
{
    board_init();
    uart_init_baud(GPS_BAUD, 0);

    nmea_t nm;
    gps_fix_t fix = {0};
    nmea_init(&nm);
    uint32_t bytes = 0, good = 0, bad = 0;
    uint32_t t0 = board_millis(), last = t0;

    log_s("== GPS denemesi (9600 baud, PA3 = RX) ==\n");
    while (board_millis() - t0 < RUN_MS) {
        int c;
        while ((c = uart_read_byte()) >= 0) {
            bytes++;
            int r = nmea_feed(&nm, (char)c, &fix);
            if (r == NMEA_UPDATED) {
                good++;
            } else if (r == NMEA_BAD) {
                bad++;
            }
        }
        board_led(0, bytes > 0);
        board_led(1, fix.valid);
        if (board_millis() - last >= REPORT_MS) {
            last += REPORT_MS;
            log_u((board_millis() - t0) / 1000u);
            log_s(" sn: bayt ");
            log_u(bytes);
            log_s(", GGA ");
            log_u(good);
            log_s(", bozuk ");
            log_u(bad);
            log_s(", taşma ");
            log_u(uart_overruns());
            if (bytes == 0) {
                log_s(" -> GPS'ten hiç bayt gelmiyor: TX/RX ve besleme?");
            } else if (fix.valid) {
                log_s(", FIX uydu ");
                log_u(fix.sats);
                log_s(" enlem ");
                log_deg(fix.lat_udeg);
                log_s(" boylam ");
                log_deg(fix.lon_udeg);
            } else {
                log_s(", fix yok (açık havada bekleyin)");
            }
            log_c('\n');
        }
    }
    log_s("<BITTI>\n");
    for (;;) {
        __asm volatile("wfi");
    }
}
