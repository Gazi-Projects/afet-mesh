#include "i2c.h"
#include "board.h"
#include "stm32f407.h"

#define TIMEOUT_MS 10u

/* Bayrak gelene kadar bekler. Hata bitleri (NACK, hakem kaybı vb.) veya zaman aşımı = -1. */
static int wait_sr1(uint32_t flag)
{
    uint32_t t0 = board_millis();
    for (;;) {
        uint32_t sr1 = I2C1_SR1;
        if (sr1 & flag) {
            return 0;
        }
        if ((sr1 & I2C_SR1_ERR_MASK) || (board_millis() - t0) > TIMEOUT_MS) {
            return -1;
        }
    }
}

static int wait_not_busy(void)
{
    uint32_t t0 = board_millis();
    while (I2C1_SR2 & I2C_SR2_BUSY) {
        if ((board_millis() - t0) > TIMEOUT_MS) {
            return -1;
        }
    }
    return 0;
}

static void periph_setup(void)
{
    I2C1_CR1 = I2C_CR1_SWRST;
    I2C1_CR1 = 0;
    I2C1_CR2 = board_apb1_hz() / 1000000u;                   /* APB1 saati MHz */
    I2C1_CCR = board_apb1_hz() / (2u * 100000u);             /* 100 kHz standart mod: 42 MHz -> 210 */
    I2C1_TRISE = board_apb1_hz() / 1000000u + 1u;            /* 1000 ns yükselme süresi */
    I2C1_CR1 = I2C_CR1_PE;
}

/* Hata sonrası: STOP gönder, çevre birimini sıfırla. Hat takılıysa sonraki çağrı yine dener. */
static void bus_reset(void)
{
    I2C1_CR1 |= I2C_CR1_STOP;
    periph_setup();
}

void i2c_init(void)
{
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIOBEN;
    RCC_APB1ENR |= RCC_APB1ENR_I2C1EN;
    (void)RCC_APB1ENR;

    /* Hat kurtarma: bir cihaz yarım kalmış bir okumada SDA'yı alçakta tutuyor olabilir.
     * SCL'ye 9 darbe verip STOP benzeri bir koşul oluşturarak onu bırakmasını sağlarız. */
    GPIOB_OTYPER |= (1u << 6) | (1u << 9);
    GPIOB_PUPDR = (GPIOB_PUPDR & ~((3u << 12) | (3u << 18))) | (1u << 12) | (1u << 18);
    GPIOB_BSRR = (1u << 6) | (1u << 9);
    GPIOB_MODER = (GPIOB_MODER & ~((3u << 12) | (3u << 18))) | (1u << 12) | (1u << 18);
    for (int i = 0; i < 9 && !(GPIOB_IDR & (1u << 9)); i++) {
        GPIOB_BSRR = 1u << (6 + 16);
        for (volatile int d = 0; d < 400; d++) {
        }
        GPIOB_BSRR = 1u << 6;
        for (volatile int d = 0; d < 400; d++) {
        }
    }

    /* Pinleri I2C1'e ver: PB6 AFRL[27:24], PB9 AFRH[7:4] = 4 */
    GPIOB_AFRL = (GPIOB_AFRL & ~(0xFu << 24)) | (4u << 24);
    GPIOB_AFRH = (GPIOB_AFRH & ~(0xFu << 4)) | (4u << 4);
    GPIOB_OSPEEDR = (GPIOB_OSPEEDR & ~((3u << 12) | (3u << 18))) | (2u << 12) | (2u << 18);
    GPIOB_MODER = (GPIOB_MODER & ~((3u << 12) | (3u << 18))) | (2u << 12) | (2u << 18);

    periph_setup();
}

/* START + adres(+R/W). Sonunda ADDR bayrağı beklenir ama temizlenmez. */
static int start_addr(uint8_t addr, int read)
{
    I2C1_CR1 |= I2C_CR1_START;
    if (wait_sr1(I2C_SR1_SB)) {
        return -1;
    }
    I2C1_DR = (uint32_t)((addr << 1) | (read ? 1u : 0u));
    return wait_sr1(I2C_SR1_ADDR);
}

static void clear_addr(void)
{
    (void)I2C1_SR1;
    (void)I2C1_SR2;
}

int i2c_probe(uint8_t addr)
{
    int r = -1;
    if (wait_not_busy() == 0 && start_addr(addr, 0) == 0) {
        clear_addr();
        r = 0;
    }
    I2C1_CR1 |= I2C_CR1_STOP;
    if (r) {
        bus_reset();
    }
    return r;
}

int i2c_write(uint8_t addr, uint8_t reg, const uint8_t *data, size_t n)
{
    if (wait_not_busy()) {
        bus_reset();
        return I2C_ERR;
    }
    if (start_addr(addr, 0)) {
        goto fail;
    }
    clear_addr();
    if (wait_sr1(I2C_SR1_TXE)) {
        goto fail;
    }
    I2C1_DR = reg;
    for (size_t i = 0; i < n; i++) {
        if (wait_sr1(I2C_SR1_TXE)) {
            goto fail;
        }
        I2C1_DR = data[i];
    }
    if (wait_sr1(I2C_SR1_BTF)) {
        goto fail;
    }
    I2C1_CR1 |= I2C_CR1_STOP;
    return I2C_OK;
fail:
    bus_reset();
    return I2C_ERR;
}

/* Okuma: önce reg adresi yazılır, sonra tekrarlı START ile okuma moduna geçilir.
 * Alıcı tarafta bayt sayısına göre ACK/STOP zamanlaması farklıdır (RM0090 "master receiver"). */
int i2c_read(uint8_t addr, uint8_t reg, uint8_t *data, size_t n)
{
    if (n == 0) {
        return I2C_OK;
    }
    if (wait_not_busy()) {
        bus_reset();
        return I2C_ERR;
    }
    I2C1_CR1 &= ~I2C_CR1_POS;
    I2C1_CR1 |= I2C_CR1_ACK;

    if (start_addr(addr, 0)) {
        goto fail;
    }
    clear_addr();
    if (wait_sr1(I2C_SR1_TXE)) {
        goto fail;
    }
    I2C1_DR = reg;
    if (wait_sr1(I2C_SR1_BTF)) {
        goto fail;
    }

    if (n == 2) {
        I2C1_CR1 |= I2C_CR1_POS; /* ACK biti bir sonraki baytı etkilesin */
    }
    if (start_addr(addr, 1)) {
        goto fail;
    }

    if (n == 1) {
        I2C1_CR1 &= ~I2C_CR1_ACK;
        clear_addr();
        I2C1_CR1 |= I2C_CR1_STOP;
        if (wait_sr1(I2C_SR1_RXNE)) {
            goto fail;
        }
        data[0] = (uint8_t)I2C1_DR;
    } else if (n == 2) {
        clear_addr();
        I2C1_CR1 &= ~I2C_CR1_ACK;
        if (wait_sr1(I2C_SR1_BTF)) {
            goto fail;
        }
        I2C1_CR1 |= I2C_CR1_STOP;
        data[0] = (uint8_t)I2C1_DR;
        data[1] = (uint8_t)I2C1_DR;
    } else {
        clear_addr();
        size_t i = 0;
        while (n - i > 3) {
            if (wait_sr1(I2C_SR1_RXNE)) {
                goto fail;
            }
            data[i++] = (uint8_t)I2C1_DR;
        }
        /* Son 3 bayt: BTF = veri N-2 DR'de, N-1 kaydırma yazmacında */
        if (wait_sr1(I2C_SR1_BTF)) {
            goto fail;
        }
        I2C1_CR1 &= ~I2C_CR1_ACK;
        data[i++] = (uint8_t)I2C1_DR;
        I2C1_CR1 |= I2C_CR1_STOP;
        data[i++] = (uint8_t)I2C1_DR;
        if (wait_sr1(I2C_SR1_RXNE)) {
            goto fail;
        }
        data[i] = (uint8_t)I2C1_DR;
    }
    I2C1_CR1 &= ~I2C_CR1_POS;
    return I2C_OK;
fail:
    bus_reset();
    return I2C_ERR;
}

int i2c_hal_write(void *ctx, uint8_t addr, uint8_t reg, const uint8_t *data, size_t n)
{
    (void)ctx;
    return i2c_write(addr, reg, data, n);
}

int i2c_hal_read(void *ctx, uint8_t addr, uint8_t reg, uint8_t *data, size_t n)
{
    (void)ctx;
    return i2c_read(addr, reg, data, n);
}

int i2c_hal_write16(void *ctx, uint8_t addr, uint8_t reg, uint16_t value)
{
    (void)ctx;
    uint8_t b[2] = {(uint8_t)(value >> 8), (uint8_t)value};
    return i2c_write(addr, reg, b, 2);
}

int i2c_hal_read16(void *ctx, uint8_t addr, uint8_t reg, uint16_t *value)
{
    (void)ctx;
    uint8_t b[2];
    if (i2c_read(addr, reg, b, 2)) {
        return I2C_ERR;
    }
    *value = (uint16_t)(((uint16_t)b[0] << 8) | b[1]);
    return I2C_OK;
}
