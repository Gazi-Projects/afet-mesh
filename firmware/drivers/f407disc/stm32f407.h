#ifndef STM32F407_H
#define STM32F407_H

#include <stdint.h>

/* STM32F407 için yalnızca kullandığımız yazmaçlar (RM0090). Hazır kitaplık kullanılmaz. */
#define REG32(addr) (*(volatile uint32_t *)(addr))

#define RCC_CR REG32(0x40023800u)
#define RCC_PLLCFGR REG32(0x40023804u)
#define RCC_CFGR REG32(0x40023808u)
#define FLASH_ACR REG32(0x40023C00u)
#define FLASH_KEYR REG32(0x40023C04u)
#define FLASH_SR REG32(0x40023C0Cu)
#define FLASH_CR REG32(0x40023C10u)
#define RCC_AHB1ENR REG32(0x40023830u)
#define RCC_APB1ENR REG32(0x40023840u)
#define RCC_APB1ENR_USART2EN (1u << 17)
#define RCC_AHB1ENR_GPIOAEN (1u << 0)
#define RCC_AHB1ENR_GPIODEN (1u << 3)

#define RCC_AHB1ENR_GPIOBEN (1u << 1)
#define RCC_AHB1ENR_GPIOEEN (1u << 4)
#define RCC_APB1ENR_SPI2EN (1u << 14)

#define GPIOA_MODER REG32(0x40020000u)
#define GPIOA_OTYPER REG32(0x40020004u)
#define GPIOA_PUPDR REG32(0x4002000Cu)
#define GPIOA_AFRL REG32(0x40020020u)
#define GPIOA_IDR REG32(0x40020010u)

#define GPIOB_MODER REG32(0x40020400u)
#define GPIOB_OSPEEDR REG32(0x40020408u)
#define GPIOB_PUPDR REG32(0x4002040Cu)
#define GPIOB_BSRR REG32(0x40020418u)
#define GPIOB_AFRH REG32(0x40020424u)

#define GPIOE_MODER REG32(0x40021000u)
#define GPIOE_PUPDR REG32(0x4002100Cu)
#define GPIOE_IDR REG32(0x40021010u)
#define GPIOE_BSRR REG32(0x40021018u)

#define GPIOD_MODER REG32(0x40020C00u)
#define GPIOD_ODR REG32(0x40020C14u)
#define GPIOD_BSRR REG32(0x40020C18u)

/* Cortex-M4 çekirdek yazmaçları */
#define SYST_CSR REG32(0xE000E010u)
#define SYST_RVR REG32(0xE000E014u)
#define SYST_CVR REG32(0xE000E018u)
#define SCB_CPACR REG32(0xE000ED88u)

/* DBGMCU_CR: işlemci uykuda (sleep/stop/standby) iken de hata ayıklama saati açık kalsın; yoksa SWD bağlantısı koparır */
#define DBGMCU_CR REG32(0xE0042004u)
#define DBGMCU_CR_LOWPOWER_DEBUG 7u


/* USART2 (PA2 = TX, PA3 = RX, AF7) */
#define USART2_SR REG32(0x40004400u)
#define USART2_DR REG32(0x40004404u)
#define USART2_BRR REG32(0x40004408u)
#define USART2_CR1 REG32(0x4000440Cu)
#define USART2_CR3 REG32(0x40004414u)
#define USART_SR_ORE (1u << 3)
#define USART_SR_RXNE (1u << 5)
#define USART_SR_TC (1u << 6)
#define USART_SR_TXE (1u << 7)
#define USART_CR1_RE (1u << 2)
#define USART_CR1_TE (1u << 3)
#define USART_CR1_RXNEIE (1u << 5)
#define USART_CR1_UE (1u << 13)
#define USART_CR3_HDSEL (1u << 3)
#define NVIC_ISER1 REG32(0xE000E104u) /* USART2 kesmesi: IRQ 38 -> bit 6 */

/* SPI2 (PB13 = SCK, PB14 = MISO, PB15 = MOSI, AF5) */
#define SPI2_CR1 REG32(0x40003800u)
#define SPI2_SR REG32(0x40003808u)
#define SPI2_DR REG32(0x4000380Cu)
#define SPI_CR1_CPHA (1u << 0)
#define SPI_CR1_CPOL (1u << 1)
#define SPI_CR1_MSTR (1u << 2)
#define SPI_CR1_SPE (1u << 6)
#define SPI_CR1_SSI (1u << 8)
#define SPI_CR1_SSM (1u << 9)
#define SPI_SR_RXNE (1u << 0)
#define SPI_SR_TXE (1u << 1)
#define SPI_SR_BSY (1u << 7)

/* Hata ayıklama izleme birimi: çevrim sayacı (DWT) ile süre ölçümü */
#define DEMCR REG32(0xE000EDFCu)
#define DWT_CTRL REG32(0xE0001000u)
#define DWT_CYCCNT REG32(0xE0001004u)

#endif
