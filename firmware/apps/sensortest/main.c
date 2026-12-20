#include "board.h"
#include "i2c.h"
#include "ina219.h"
#include "mpu6050.h"
#include "stm32f407.h"

/* I2C sensör denemesi: I2C1 (PB6 = SCL, PB9 = SDA), 3.3 V.
 * Önce 0x08-0x77 adreslerini tarar (hangi cihaz bağlı?), sonra MPU-6050 (0x68) ve INA219 (0x40)
 * varsa 20 sn boyunca saniyede 2 kez okur. Sonunda <BITTI> yazar.
 * Çıktıyı okumak: python scripts/flash.py sensortest --log --wait 25
 * Derleme: python scripts/build_firmware.py sensortest --mpu --ina
 * LED: yeşil = MPU-6050 çalışıyor, turuncu = INA219 çalışıyor, kırmızı = hata. */

#define RUN_MS 20000u
#define PERIOD_MS 500u
#define LOG_SIZE 4096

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

static void log_i(int32_t v)
{
    char tmp[11];
    int n = 0;
    uint32_t a = (uint32_t)v;
    if (v < 0) {
        log_c('-');
        a = 0u - a;
    }
    do {
        tmp[n++] = (char)('0' + a % 10u);
        a /= 10u;
    } while (a);
    while (n) {
        log_c(tmp[--n]);
    }
}

static void log_hex(uint8_t v)
{
    const char *h = "0123456789ABCDEF";
    log_s("0x");
    log_c(h[v >> 4]);
    log_c(h[v & 15u]);
}

int main(void)
{
    board_init();
    i2c_init();

    log_s("== I2C taramasi ==\n");
    int found = 0;
    for (uint8_t a = 0x08; a <= 0x77; a++) {
        if (i2c_probe(a) == 0) {
            log_s("  cihaz ");
            log_hex(a);
            log_c('\n');
            found++;
        }
    }
    if (!found) {
        log_s("  hiç cihaz yok: VCC/GND, SCL=PB6, SDA=PB9 ve çekme dirençleri?\n");
    }

    static const mpu6050_hal_t mh = {i2c_hal_write, i2c_hal_read, 0};
    static const ina219_hal_t ih = {i2c_hal_write16, i2c_hal_read16, 0};
    mpu6050_t mpu;
    ina219_t ina;
    int mpu_ok = (mpu6050_init(&mpu, &mh, MPU6050_ADDR_AD0_LOW) == MPU6050_OK);
    int ina_ok = (ina219_init(&ina, &ih, INA219_ADDR_DEFAULT) == INA219_OK);
    log_s(mpu_ok ? "MPU-6050 hazir\n" : "MPU-6050 yok/hatali (0x68)\n");
    log_s(ina_ok ? "INA219 hazir\n" : "INA219 yok/hatali (0x40)\n");
    board_led(0, mpu_ok);
    board_led(1, ina_ok);

    uint32_t t0 = board_millis(), next = t0;
    while (board_millis() - t0 < RUN_MS) {
        if (board_millis() < next) {
            continue;
        }
        next += PERIOD_MS;
        if (mpu_ok) {
            mpu6050_sample_t s;
            if (mpu6050_read(&mpu, &s) == MPU6050_OK) {
                log_s("IMU mg ");
                log_i(s.ax_mg);
                log_c(' ');
                log_i(s.ay_mg);
                log_c(' ');
                log_i(s.az_mg);
                log_s(" | mdps ");
                log_i(s.gx_mdps);
                log_c(' ');
                log_i(s.gy_mdps);
                log_c(' ');
                log_i(s.gz_mdps);
                log_s(" | C/100 ");
                log_i(s.temp_c100);
                log_c('\n');
            } else {
                log_s("IMU okuma hatasi\n");
                board_led(3, 1);
            }
        }
        if (ina_ok) {
            ina219_sample_t s;
            int r = ina219_read(&ina, &s);
            if (r == INA219_OK) {
                log_s("INA mV ");
                log_i(s.bus_mv);
                log_s(" | uA ");
                log_i(s.current_ua);
                log_s(" | uW ");
                log_i(s.power_uw);
                log_c('\n');
            } else {
                log_s(r == INA219_ERR_OVERFLOW ? "INA tasma\n" : "INA okuma hatasi\n");
                board_led(3, 1);
            }
        }
    }
    log_s("<BITTI>\n");
    for (;;) {
        __asm volatile("wfi");
    }
}
