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
#define RCC_APB2ENR REG32(0x40023844u)
#define RCC_AHB2ENR REG32(0x40023834u)
#define RCC_APB2ENR_SPI1EN (1u << 12)
#define RCC_AHB2ENR_RNGEN (1u << 6)
#define RCC_APB1ENR_USART2EN (1u << 17)
#define RCC_APB1ENR_USART3EN (1u << 18)
#define RCC_AHB1ENR_GPIOAEN (1u << 0)
#define RCC_AHB1ENR_GPIODEN (1u << 3)

#define RCC_AHB1ENR_GPIOBEN (1u << 1)
#define RCC_AHB1ENR_GPIOEEN (1u << 4)
#define RCC_APB1ENR_SPI2EN (1u << 14)
#define RCC_APB1ENR_I2C1EN (1u << 21)

#define GPIOA_MODER REG32(0x40020000u)
#define GPIOA_OTYPER REG32(0x40020004u)
#define GPIOA_PUPDR REG32(0x4002000Cu)
#define GPIOA_AFRL REG32(0x40020020u)
#define GPIOA_IDR REG32(0x40020010u)

#define GPIOB_MODER REG32(0x40020400u)
#define GPIOB_OTYPER REG32(0x40020404u)
#define GPIOB_OSPEEDR REG32(0x40020408u)
#define GPIOB_PUPDR REG32(0x4002040Cu)
#define GPIOB_BSRR REG32(0x40020418u)
#define GPIOB_AFRL REG32(0x40020420u)
#define GPIOB_AFRH REG32(0x40020424u)
#define GPIOB_IDR REG32(0x40020410u)

#define GPIOE_MODER REG32(0x40021000u)
#define GPIOE_PUPDR REG32(0x4002100Cu)
#define GPIOE_IDR REG32(0x40021010u)
#define GPIOE_BSRR REG32(0x40021018u)

#define GPIOD_MODER REG32(0x40020C00u)
#define GPIOD_ODR REG32(0x40020C14u)
#define GPIOD_BSRR REG32(0x40020C18u)
#define GPIOD_OTYPER REG32(0x40020C04u)
#define GPIOD_PUPDR REG32(0x40020C0Cu)
#define GPIOD_AFRH REG32(0x40020C24u)

/* Cortex-M4 çekirdek yazmaçları */
#define SYST_CSR REG32(0xE000E010u)
#define SYST_RVR REG32(0xE000E014u)
#define SYST_CVR REG32(0xE000E018u)
#define SCB_CPACR REG32(0xE000ED88u)

/* DBGMCU_CR: işlemci uykuda (sleep/stop/standby) iken de hata ayıklama saati açık kalsın; yoksa SWD bağlantısı koparır */
#define DBGMCU_CR REG32(0xE0042004u)
#define DBGMCU_CR_LOWPOWER_DEBUG 7u


/* USART3 (PD8 = TX, PD9 = RX, AF7): ESP8266 bağlantısı */
#define USART3_SR REG32(0x40004800u)
#define USART3_DR REG32(0x40004804u)
#define USART3_BRR REG32(0x40004808u)
#define USART3_CR1 REG32(0x4000480Cu)
#define USART3_CR3 REG32(0x40004814u)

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

/* I2C1 (PB6 = SCL, PB9 = SDA, AF4, açık-savak) */
#define I2C1_CR1 REG32(0x40005400u)
#define I2C1_CR2 REG32(0x40005404u)
#define I2C1_DR REG32(0x40005410u)
#define I2C1_SR1 REG32(0x40005414u)
#define I2C1_SR2 REG32(0x40005418u)
#define I2C1_CCR REG32(0x4000541Cu)
#define I2C1_TRISE REG32(0x40005420u)
#define I2C_CR1_PE (1u << 0)
#define I2C_CR1_START (1u << 8)
#define I2C_CR1_STOP (1u << 9)
#define I2C_CR1_ACK (1u << 10)
#define I2C_CR1_POS (1u << 11)
#define I2C_CR1_SWRST (1u << 15)
#define I2C_SR1_SB (1u << 0)
#define I2C_SR1_ADDR (1u << 1)
#define I2C_SR1_BTF (1u << 2)
#define I2C_SR1_RXNE (1u << 6)
#define I2C_SR1_TXE (1u << 7)
#define I2C_SR1_ERR_MASK 0xFF00u /* BERR, ARLO, AF, OVR, ... */
#define I2C_SR2_BUSY (1u << 1)

/* Bağımsız watchdog (IWDG) ve sıfırlama nedeni (RCC_CSR) */
#define IWDG_KR REG32(0x40003000u)
#define IWDG_PR REG32(0x40003004u)
#define IWDG_RLR REG32(0x40003008u)
#define IWDG_SR REG32(0x4000300Cu)
#define DBGMCU_APB1_FZ REG32(0xE0042008u)
#define DBGMCU_APB1_FZ_IWDG_STOP (1u << 12)
#define RCC_CSR REG32(0x40023874u)
#define RCC_CSR_RMVF (1u << 24)
#define RCC_CSR_BORRSTF (1u << 25)
#define RCC_CSR_PINRSTF (1u << 26)
#define RCC_CSR_PORRSTF (1u << 27)
#define RCC_CSR_SFTRSTF (1u << 28)
#define RCC_CSR_IWDGRSTF (1u << 29)

/* Hata ayıklama izleme birimi: çevrim sayacı (DWT) ile süre ölçümü */
#define DEMCR REG32(0xE000EDFCu)
#define DWT_CTRL REG32(0xE0001000u)
#define DWT_CYCCNT REG32(0xE0001004u)

/* TFT + tuş takımı (ui_hw.c): SPI1 (PA5 = SCK, PA7 = MOSI, AF5), PE9/PE10/PE11 TFT kontrol, PD0-3 / PD6,7,10,11 tuş takımı */
#define SPI1_CR1 REG32(0x40013000u)
#define SPI1_SR REG32(0x40013008u)
#define SPI1_DR REG32(0x4001300Cu)
#define GPIOA_OSPEEDR REG32(0x40020008u)
#define GPIOA_BSRR REG32(0x40020018u)
#define GPIOE_OTYPER REG32(0x40021004u)
#define GPIOE_OSPEEDR REG32(0x40021008u)
#define GPIOD_IDR REG32(0x40020C10u)

/* Donanım rastgele sayı üreteci (PLL 48 MHz saati gerekir) */
#define RNG_CR REG32(0x50060800u)
#define RNG_SR REG32(0x50060804u)
#define RNG_DR REG32(0x50060808u)

#endif
