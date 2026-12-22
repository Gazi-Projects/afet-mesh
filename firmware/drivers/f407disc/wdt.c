#include "wdt.h"
#include "stm32f407.h"

/* LSI nominal 32 kHz, bölücü /256 -> 8 ms/adım, 12 bit sayaç (en çok 4095 adım = 32,7 sn) */
#define WDT_STEP_MS 8u
#define WDT_MAX_RELOAD 4095u

uint32_t wdt_reload_for(uint32_t timeout_ms)
{
    uint32_t r = timeout_ms / WDT_STEP_MS;
    if (r < 1) {
        r = 1;
    }
    return r > WDT_MAX_RELOAD ? WDT_MAX_RELOAD : r;
}

void wdt_start(uint32_t timeout_ms)
{
    DBGMCU_APB1_FZ |= DBGMCU_APB1_FZ_IWDG_STOP; /* durdurulan çekirdekte watchdog da dursun */
    IWDG_KR = 0xCCCC;                           /* başlat (LSI otomatik açılır) */
    IWDG_KR = 0x5555;                           /* PR ve RLR yazma izni */
    IWDG_PR = 6;                                /* /256 */
    IWDG_RLR = wdt_reload_for(timeout_ms);
    while (IWDG_SR & 3u) {                      /* PVU/RVU: güncelleme bitene kadar bekle */
    }
    IWDG_KR = 0xAAAA;
}

void wdt_kick(void)
{
    IWDG_KR = 0xAAAA;
}

uint32_t wdt_reset_cause(void)
{
    uint32_t csr = RCC_CSR, cause = 0;
    if (csr & RCC_CSR_IWDGRSTF) {
        cause |= WDT_RESET_WATCHDOG;
    }
    if (csr & (RCC_CSR_PORRSTF | RCC_CSR_BORRSTF)) {
        cause |= WDT_RESET_POWER;
    }
    if (csr & RCC_CSR_PINRSTF) {
        cause |= WDT_RESET_PIN;
    }
    if (csr & RCC_CSR_SFTRSTF) {
        cause |= WDT_RESET_SOFT;
    }
    RCC_CSR |= RCC_CSR_RMVF;
    return cause;
}
