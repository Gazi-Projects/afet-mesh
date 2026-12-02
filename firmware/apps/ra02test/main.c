#include "board.h"
#include "spi.h"
#include "stm32f407.h"

/* Ra-02 (SX1278) ilk deneme: sürüm yazmacı (0x42) okunur, 0x12 beklenir.
 * Çıktı RAM'deki log_buf tamponunda (scripts/flash.py ra02test --log). */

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

static void log_hex8(uint8_t v)
{
    static const char hex[] = "0123456789ABCDEF";
    log_c('0');
    log_c('x');
    log_c(hex[v >> 4]);
    log_c(hex[v & 15]);
}

static void delay_ms(uint32_t ms)
{
    uint32_t t0 = board_millis();
    while (board_millis() - t0 < ms) {
    }
}

static void ra02_pins_init(void)
{
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIOEEN;
    (void)RCC_AHB1ENR;

    GPIOE_BSRR = 1u << 7;
    GPIOE_MODER = (GPIOE_MODER & ~(3u << 14)) | (1u << 14);
    GPIOE_MODER &= ~(3u << 16);
}

static void ra02_reset(void)
{
    GPIOE_BSRR = 1u << (7 + 16);
    delay_ms(10);
    GPIOE_BSRR = 1u << 7;
    delay_ms(10);
}

int main(void)
{
    board_init();
    ra02_pins_init();
    spi2_init();
    ra02_reset();


    uint8_t tx[2] = {0x42, 0x00};
    uint8_t rx[2] = {0, 0};
    spi2_transfer(tx, rx, 2);

    log_s("RegVersion (0x42): rx[0]= ");
    log_hex8(rx[0]);
    log_s(", rx[1]= ");
    log_hex8(rx[1]);
    log_s(rx[1] == 0x12 ? " -> TAMAM, SX1278 cevap verdi\n" : " -> BEKLENEN 0x12 değil\n");
    log_s("<BITTI>\n");

    
    board_led(0, rx[1] == 0x12);
    board_led(2, rx[1] != 0x12);
    for(;;) {
        __asm volatile("wfi");
    }
}