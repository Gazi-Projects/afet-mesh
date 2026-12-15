#include "flash_counter.h"

#include "stm32f407.h"

#define STORE_BASE 0x080E0000u /* sektör 11, 128 KB; program bunun altında kalır */
#define STORE_SLOTS 32768u     /* 128 KB / 4 bayt */
#define ERASED 0xFFFFFFFFu

#define SLOT(i) (*(volatile uint32_t *)(STORE_BASE + 4u * (i)))

#define FLASH_SR_BSY (1u << 16)
#define FLASH_CR_PG (1u << 0)
#define FLASH_CR_SER (1u << 1)
#define FLASH_CR_STRT (1u << 16)
#define FLASH_CR_LOCK (1u << 31)
#define FLASH_CR_PSIZE_X32 (2u << 8) /* 2,7-3,6 V beslemede 32 bit yazma */
#define FLASH_SECTOR 11u

static void wait_idle(void)
{
    while (FLASH_SR & FLASH_SR_BSY) {
    }
}

static void unlock(void)
{
    if (FLASH_CR & FLASH_CR_LOCK) {
        FLASH_KEYR = 0x45670123u;
        FLASH_KEYR = 0xCDEF89ABu;
    }
}

/* Veri önbelleği silme/yazma sonrası eski değeri tutabilir: boşaltılır. */
static void flush_dcache(void)
{
    uint32_t acr = FLASH_ACR;
    FLASH_ACR = acr & ~(1u << 10);
    FLASH_ACR |= (1u << 12);
    FLASH_ACR &= ~(1u << 12);
    FLASH_ACR = acr;
}

static uint32_t first_free(void)
{
    uint32_t i = 0;
    while (i < STORE_SLOTS && SLOT(i) != ERASED) {
        i++;
    }
    return i;
}

uint32_t flash_counter_load(void)
{
    uint32_t n = first_free();
    return n ? SLOT(n - 1) : 0;
}

void flash_counter_store(uint32_t value)
{
    uint32_t n = first_free();
    unlock();
    wait_idle();
    FLASH_SR = 0xF3u; /* eski hata bayraklarını temizle */
    if (n >= STORE_SLOTS) {
        FLASH_CR = FLASH_CR_SER | (FLASH_SECTOR << 3) | FLASH_CR_PSIZE_X32;
        FLASH_CR |= FLASH_CR_STRT;
        wait_idle();
        FLASH_CR = FLASH_CR_PSIZE_X32;
        n = 0;
    }
    FLASH_CR = FLASH_CR_PG | FLASH_CR_PSIZE_X32;
    SLOT(n) = value;
    wait_idle();
    FLASH_CR &= ~FLASH_CR_PG;
    FLASH_CR |= FLASH_CR_LOCK;
    flush_dcache();
}
