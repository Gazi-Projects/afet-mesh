#include "esp_uart.h"

#include "board.h"
#include "stm32f407.h"

#define RX_SIZE 256 /* 2'nin kuvveti */

static volatile uint8_t rx_buf[RX_SIZE];
static volatile uint32_t rx_head, rx_tail, overruns;

void USART3_IRQHandler(void)
{
    uint32_t sr = USART3_SR;
    if (sr & (USART_SR_RXNE | USART_SR_ORE)) {
        uint8_t b = (uint8_t)USART3_DR; /* DR okumak RXNE ve ORE'yi temizler */
        if (rx_head - rx_tail < RX_SIZE) {
            rx_buf[rx_head % RX_SIZE] = b;
            rx_head++;
        } else {
            overruns++;
        }
        if (sr & USART_SR_ORE) {
            overruns++;
        }
    }
}

void esp_uart_init(void)
{
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIODEN;
    RCC_APB1ENR |= RCC_APB1ENR_USART3EN;
    (void)RCC_APB1ENR;

    /* PD8, PD9: alternatif işlev (10), AF7 (USART3), yukarı çekme (boştaki hat yüksek) */
    GPIOD_MODER = (GPIOD_MODER & ~((3u << 16) | (3u << 18))) | (2u << 16) | (2u << 18);
    GPIOD_AFRH = (GPIOD_AFRH & ~((0xFu << 0) | (0xFu << 4))) | (7u << 0) | (7u << 4);
    GPIOD_PUPDR = (GPIOD_PUPDR & ~((3u << 16) | (3u << 18))) | (1u << 16) | (1u << 18);
    GPIOD_OTYPER &= ~(1u << 8);

    USART3_CR1 = 0;
    USART3_BRR = (board_apb1_hz() + ESP_UART_BAUD / 2u) / ESP_UART_BAUD;
    USART3_CR3 = 0;
    USART3_CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;
    NVIC_ISER1 = (1u << 7); /* USART3: IRQ 39 -> ISER1 biti 7 */
}

void esp_uart_write(const uint8_t *data, size_t len)
{
    for (size_t i = 0; i < len; i++) {
        while (!(USART3_SR & USART_SR_TXE)) {
        }
        USART3_DR = data[i];
    }
    while (!(USART3_SR & USART_SR_TC)) {
    }
}

int esp_uart_read_byte(void)
{
    if (rx_head == rx_tail) {
        return -1;
    }
    uint8_t b = rx_buf[rx_tail % RX_SIZE];
    rx_tail++;
    return b;
}

uint32_t esp_uart_overruns(void)
{
    return overruns;
}
