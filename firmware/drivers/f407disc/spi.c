#include "spi.h"
#include "stm32f407.h"


void spi2_init(void)
{
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIOBEN;
    RCC_APB1ENR |= RCC_APB1ENR_SPI2EN;
    (void)RCC_APB1ENR;

    GPIOB_BSRR = (1u << 12);
    GPIOB_MODER = (GPIOB_MODER & ~(3u << 24)) | (1u << 24);

    GPIOB_AFRH = (GPIOB_AFRH & ~(0xFFFu << 20)) | (5u << 20) | (5u << 24) | (5u << 28);
    GPIOB_OSPEEDR = (GPIOB_OSPEEDR & ~(0xFFu << 24)) | (0x55u << 24);
    GPIOB_MODER = (GPIOB_MODER & ~(0x3Fu << 26)) | (2u << 26) | (2u << 28) | (2u << 30);

    SPI2_CR1 = SPI_CR1_MSTR | SPI_CR1_SSM | SPI_CR1_SSI | (3u << 3);
    SPI2_CR1 |= SPI_CR1_SPE;
}

void spi2_transfer(const uint8_t *tx, uint8_t *rx, size_t n)
{
    GPIOB_BSRR = 1u << (12 + 16);
    for (size_t i = 0; i < n; i++) {
        while (!(SPI2_SR & SPI_SR_TXE)) {
        }
        SPI2_DR = tx[i];
        while (!(SPI2_SR & SPI_SR_RXNE)) {
        }
        rx[i] = (uint8_t)SPI2_DR;
    }
    while (SPI2_SR & SPI_SR_BSY) {
    }
    GPIOB_BSRR = 1u << 12;
}