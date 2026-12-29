#include <string.h>

#include "board.h"
#include "field_report.h"
#include "flash_counter.h"
#include "health_report.h"
#include "help_msg.h"
#include "neigh_report.h"
#include "node.h"
#include "report_queue.h"
#include "spi.h"
#include "stm32f407.h"
#include "sx127x.h"
#include "wdt.h"

/* Saha sensörleri (isteğe bağlı): -DUSE_SENSORS ve derlemede --gps --mpu --ina.
 * GPS: USART2 (PA3 = RX <- modülün TX'i, 9600 baud). IMU ve INA219: I2C1 (PB6 = SCL, PB9 = SDA), 3,3 V.
 * Sensör yoksa veya bozulursa düğüm yine çalışır; rapordaki bayraklar hangi sensörün çalıştığını gösterir. */
#ifdef USE_SENSORS
#include "i2c.h"
#include "ina219.h"
#include "mpu6050.h"
#include "gps_filter.h"
#include "imu_calib.h"
#include "nmea.h"
#include "uart.h"
#endif

/* Wi-Fi portalı (isteğe bağlı): -DUSE_ESP. ESP8266 USART3'e bağlanır (PD8 = TX, PD9 = RX, 9600 baud, 3,3 V).
 * Portaldan gelen yardım mesajı ($MSG satırı) ağ yükü tür 7'ye çevrilip gateway'e yollanır; durum $ACK ile bildirilir.
 * Biçim: docs/mesaj-arayuzu.md. Sensörlü derlemede telefondan konum gelmezse düğümün GPS konumu kullanılır. */
#ifdef USE_ESP
#include "esp_uart.h"
#endif

/* TFT + tuş takımı arayüzü (isteğe bağlı): -DUSE_UI, derlemede --ui. Bağlantılar: docs/kurulum/tft-tus-kurulum.md.
 * PIN, zorlama PIN'i, SOS menüsü, check-in ve radar ekranı. Arayüzden çıkan mesajlar ESP ile aynı yardım sırasına (tür 7) girer. */
#ifdef USE_UI
#include "ui.h"
#include "ui_hw.h"
#endif
#if defined(USE_ESP) || defined(USE_UI)
#define USE_HELP 1
#endif

/* Protokol düğümü gerçek LoRa üzerinde (433,175 MHz, SF7, 10 dBm).
 * Karşı taraf: Pi gateway (MESH_AES_KEY=000102030405060708090a0b0c0d0e0f venv/bin/python -m gateway.radio.run).
 * Derleme: python scripts/build_firmware.py loranode --lora [-DNODE_ID=n]     YAYIN YAPAR: anten takılı olmalı.
 * Sensörlü derleme: ... loranode --lora --gps --mpu --ina -DUSE_SENSORS -DNODE_ID=n  (24 baytlık saha raporu yollar).
 * LED: yeşil yayın bitti, mavi paket alındı, turuncu yol var, kırmızı modül bulunamadı. */

#ifndef NODE_ID
#define NODE_ID 2
#endif

/* Masa üstünde çok sekmeli topolojiyi yazılımla zorlamak için: yalnızca son sekmesi (last_hop) bu maskede olan
 * düğümlerden gelen kareler işlenir. Bit n = n numaralı düğüm. Varsayılan: herkesi duy.
 * Örn. -DHEAR_MASK=8 (yalnızca düğüm 3'ü duy), -DHEAR_MASK=6 (düğüm 1 ve 2'yi duy). */
#ifndef HEAR_MASK
#define HEAR_MASK 0xFFFFFFFFu
#endif
#define AFET_OFF_LAST_HOP 7

/* Yayılma faktörü (7-12). Ağdaki bütün düğümler ve gateway (--sf) aynı SF'de olmalı; farklıysa birbirini duymaz.
 * SF yükseldikçe menzil artar ama yayın süresi katlanır: rapor ve HELLO periyodu buna göre uzatılmalıdır
 * (python scripts/dugum.py bunu kendisi hesaplar ve -DDATA_PERIOD_MS, -DHELLO_PERIOD_MS verir). */
#ifndef LORA_SF
#define LORA_SF 7
#endif
#if LORA_SF < 7 || LORA_SF > 12
#error "LORA_SF 7 ile 12 arasında olmalı"
#endif
#ifndef HELLO_PERIOD_MS
#define HELLO_PERIOD_MS 30000u
#endif
/* Rapor periyodu. Menzil testinde sıklaştırmak için -DDATA_PERIOD_MS=15000u (görev çevrimi: 24 baytlık rapor
 * yaklaşık 82 ms yayın; 15 sn'de %0,55, HELLO ve ACK ile birlikte %1 sınırının altında kalır). */
#ifndef DATA_PERIOD_MS
#define DATA_PERIOD_MS 30000u
#endif
#define SUMMARY_AT_MS 80000u
#define HEALTH_PERIOD_MS 1000u
#define TXQ_SLOTS 4
#define WDT_TIMEOUT_MS 10000u /* nominal; RC saat yüzünden gerçek süre 6-16 sn. En uzun bekleme: flash sektör silme (~2 sn) */
#define DRAIN_PERIOD_MS 2000u /* kuyruktaki raporlar bu aralıkla boşaltılır (görev çevrimini zorlamamak için) */
#define HEALTH_EVERY 8u /* her 8. raporda bir sağlık raporu (RTT ve sayaçlar) */
#define NEIGH_EVERY 4u /* her 4. raporda bir komşu raporu (görev çevrimi: ek yayın payı küçük kalır) */
#define STILL_CAL_S 3u /* bu kadar sn hareketsizse IMU kalibrasyonu öğrenir */
#define STILL_AVG_S 10u /* bu kadar sn hareketsizse GPS konumları ortalanır */
#define IMU_PERIOD_MS 200u
#define INA_PERIOD_MS 1000u
#define SENSOR_MAX_FAILS 5 /* üst üste bu kadar okuma hatasında sensör kapalı sayılır */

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
    char tmp[11];
    int n = 0;
    do {
        tmp[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v);
    while (n) {
        log_c(tmp[--n]);
    }
}

static void log_hex(uint8_t v)
{
    static const char digits[] = "0123456789ABCDEF";
    log_s("0x");
    log_c(digits[v >> 4]);
    log_c(digits[v & 15]);
}

static void delay_ms(uint32_t ms)
{
    uint32_t t0 = board_millis();
    while (board_millis() - t0 < ms) {
    }
}

#ifdef USE_SENSORS
static const mpu6050_hal_t mpu_hal = {i2c_hal_write, i2c_hal_read, 0};
static const ina219_hal_t ina_hal = {i2c_hal_write16, i2c_hal_read16, 0};
static mpu6050_t mpu;
static ina219_t ina;
static nmea_t nmea;
static gps_fix_t fix;
static gpsf_t gpsf;
static afet_motion_t motion;
static imucal_t imucal;
static ina219_sample_t ina_last;
static int mpu_ok, ina_ok, mpu_fails, ina_fails;

static void sensors_init(uint32_t now)
{
    uart_init_baud(9600, 0);
    nmea_init(&nmea);
    gpsf_cfg_t gcfg;
    gpsf_default_cfg(&gcfg);
    gpsf_init(&gpsf, &gcfg);
    i2c_init();
    mpu_ok = mpu6050_init(&mpu, &mpu_hal, MPU6050_ADDR_AD0_LOW) == MPU6050_OK;
    ina_ok = ina219_init(&ina, &ina_hal, INA219_ADDR_DEFAULT) == INA219_OK;
    afet_motion_init(&motion, now);
    imucal_init(&imucal);
    log_s(mpu_ok ? "IMU hazır\n" : "IMU yok (0x68)\n");
    log_s(ina_ok ? "INA219 hazır\n" : "INA219 yok (0x40)\n");
}

/* Ana döngüden sık çağrılır: GPS baytlarını işler, IMU ve INA219'u kendi periyoduyla okur. */
static void sensors_poll(uint32_t now)
{
    static uint32_t next_imu, next_ina;
    int c;
    while ((c = uart_read_byte()) >= 0) {
        if (nmea_feed(&nmea, (char)c, &fix) == NMEA_UPDATED) {
            /* hareketsizken (IMU) konumlar ortalanır; IMU yoksa ortalama yapılmaz */
            int still = mpu_ok && afet_motion_still_s(&motion, now) >= STILL_AVG_S;
            gpsf_update(&gpsf, &fix, still, now);
        }
    }
    if (mpu_ok && now >= next_imu) {
        next_imu = now + IMU_PERIOD_MS;
        mpu6050_sample_t s;
        if (mpu6050_read(&mpu, &s) == MPU6050_OK) {
            mpu_fails = 0;
            int16_t raw_acc[3] = {s.ax_mg, s.ay_mg, s.az_mg};
            int32_t raw_gyro[3] = {s.gx_mdps, s.gy_mdps, s.gz_mdps};
            int16_t acc[3];
            int32_t gyro[3];
            imucal_apply(&imucal, raw_acc, raw_gyro, acc, gyro); /* ofset ve ölçek düzeltmesi */
            afet_motion_update(&motion, acc, gyro, now);
            /* hareketsizken (3 sn) ham veriden ofset ve ölçek öğrenilir */
            imucal_update(&imucal, raw_acc, raw_gyro, afet_motion_still_s(&motion, now) >= STILL_CAL_S);
        } else if (++mpu_fails >= SENSOR_MAX_FAILS) {
            mpu_ok = 0;
            log_s("IMU okunamıyor, kapatıldı\n");
        }
    }
    if (ina_ok && now >= next_ina) {
        next_ina = now + INA_PERIOD_MS;
        ina219_sample_t s;
        int r = ina219_read(&ina, &s);
        if (r == INA219_OK) {
            ina_fails = 0;
            ina_last = s;
        } else if (r == INA219_ERR_I2C && ++ina_fails >= SENSOR_MAX_FAILS) {
            ina_ok = 0;
            log_s("INA219 okunamıyor, kapatıldı\n");
        }
    }
}

static size_t sensors_report(uint8_t *out, uint8_t code, uint32_t now)
{
    afet_field_t f = {0};
    f.code = code;
    if (gpsf_valid(&gpsf, now)) { /* ham fix değil, kalite ve sıçrama kapısından geçen süzülmüş konum */
        f.flags |= AFET_FIELD_FLAG_GPS;
        f.lat_udeg = gpsf.lat_udeg;
        f.lon_udeg = gpsf.lon_udeg;
        f.sats = gpsf.sats;
        f.hdop_x10 = gpsf.hdop_x10;
    }
    if (mpu_ok) {
        f.flags |= AFET_FIELD_FLAG_IMU;
        f.still_s = afet_motion_still_s(&motion, now);
        if (imucal.has_bias) {
            f.flags |= AFET_FIELD_FLAG_CAL;
        }
    }
    if (ina_ok) {
        f.flags |= AFET_FIELD_FLAG_INA;
        f.bus_mv = (uint16_t)(ina_last.bus_mv < 0 ? 0 : ina_last.bus_mv > 65535 ? 65535 : ina_last.bus_mv);
        f.cur_ma = (int16_t)(ina_last.current_ua / 1000);
    }
    return afet_field_pack(&f, out);
}
#endif


static void hal_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t n)
{
    (void)ctx;
    spi2_transfer(tx, rx, n);
}

/* RESET = PE7: düşür, bırak */
static void hal_reset(void *ctx)
{
    (void)ctx;
    RCC_AHB1ENR |= RCC_AHB1ENR_GPIOEEN;
    (void)RCC_AHB1ENR;
    GPIOE_BSRR = 1u << 7;
    GPIOE_MODER = (GPIOE_MODER & ~(3u << 14)) | (1u << 14);
    GPIOE_BSRR = 1u << (7 + 16);
    delay_ms(10);
    GPIOE_BSRR = 1u << 7;
    delay_ms(10);
}

static const uint8_t KEY[16] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15}; /* yalnızca deneme anahtarı */

static sx127x_t radio;
static afet_rq_t rq;
static afet_node_t node;
static int radio_ok; /* modül yanıt veriyor mu; vermiyorsa yeniden kurulmaya çalışılır */
static uint32_t rng = 2463534242u + 7919u * NODE_ID;

#ifdef USE_HELP
static afet_help_t help;

/* Arayüz mesajlarının sıra numaraları bu aralıkta; ESP8266 numaralarından ayrı tutulur (sonuç doğru yere gitsin) */
#define UI_SEQ_MIN 192u
#endif

#ifdef USE_ESP
#define ESP_STAT_PERIOD_MS 5000u
static afet_help_line_t hline;
static uint32_t esp_bad_lines;

static void esp_ack(uint8_t seq, uint8_t state)
{
    char b[24];
    size_t n = afet_help_ack(seq, state, b);
    esp_uart_write((const uint8_t *)b, n);
    log_s("ESP ack #");
    log_u(seq);
    log_s(" durum ");
    log_u(state);
    log_c('\n');
}
#endif

#ifdef USE_UI
#ifndef UI_AUTOLOCK_MS
#define UI_AUTOLOCK_MS 60000u
#endif
#ifndef CHECKIN_PERIOD_S
#define CHECKIN_PERIOD_S 0u /* 0: check-in süresi kapalı; örn. -DCHECKIN_PERIOD_S=1800 */
#endif
#ifndef RSSI_1M_X10
#define RSSI_1M_X10 (-300) /* 1 m'deki RSSI (dBm x10); saha ölçümüyle kalibre edilir */
#endif
#ifndef PATHLOSS_N_X10
#define PATHLOSS_N_X10 27 /* yol kaybı üssü x10 */
#endif
static afet_ui_t ui;
#ifndef UI_NO_KEYPAD
static afet_pin_t pin_rec;
#endif
static uint8_t ui_seq = UI_SEQ_MIN, ui_last_seq;
static uint8_t ui_state_valid, ui_state, ui_ack_valid;
static uint32_t ui_ack_ms; /* son ACK'in alındığı an (tuşsuz modda 'son ACK' sayfası) */

/* Arayüz eylemini ağ mesajına çevirir (kod 1-6 SOS menüsü, 7 sessiz alarm, 8 check-in, 9 check-in kaçırıldı) */
static void ui_submit(uint8_t code, uint32_t now)
{
    afet_help_msg_t m;
    memset(&m, 0, sizeof(m));
    ui_seq = (uint8_t)(ui_seq == 255u ? UI_SEQ_MIN : ui_seq + 1u);
    m.seq = ui_seq;
    m.code = code;
    m.people = 1;
#ifdef USE_SENSORS
    if (gpsf_valid(&gpsf, now)) {
        m.has_pos = 1;
        m.node_pos = 1;
        m.lat_udeg = gpsf.lat_udeg;
        m.lon_udeg = gpsf.lon_udeg;
    }
#endif
    uint8_t payload[AFET_HELP_PAYLOAD_MAX];
    size_t plen = afet_help_pack(&m, payload);
    int st = afet_help_accept(&help, m.seq, payload, (uint8_t)plen, now);
    ui_last_seq = m.seq;
    ui_state_valid = 1;
    ui_state = (uint8_t)st;
    log_s("UI mesaj kod ");
    log_u(code);
    log_s(" durum ");
    log_u((uint32_t)st);
    log_c('\n');
}

static void ui_act(const afet_ui_action_t *a, uint32_t now)
{
    if (a->kind != AFET_UI_NONE) {
        ui_submit(a->help_code, now);
    }
}

static void ui_fill_status(uint32_t now)
{
    afet_ui_status_t st;
    memset(&st, 0, sizeof(st));
    st.node_id = NODE_ID;
    st.route_ok = node.routing.route.valid;
    st.next_hop = node.routing.route.next_hop;
#ifdef USE_SENSORS
    st.gps_valid = (uint8_t)gpsf_valid(&gpsf, now);
    st.sats = gpsf.sats;
    st.lat_udeg = gpsf.lat_udeg;
    st.lon_udeg = gpsf.lon_udeg;
#endif
#if defined(GW_LAT_UDEG) && defined(GW_LON_UDEG)
    st.has_gw_pos = 1;
    st.gw_lat_udeg = GW_LAT_UDEG;
    st.gw_lon_udeg = GW_LON_UDEG;
#endif
    for (int i = 0; i < AFET_MAX_NEIGH && st.neigh_n < 8; i++) {
        if (node.neigh[i].used && now - node.neigh[i].last_seen_ms < node.cfg.timeout_ms) {
            st.neigh_id[st.neigh_n] = node.neigh[i].id;
            st.neigh_rssi[st.neigh_n] = (int8_t)node.neigh[i].rssi_avg;
            st.neigh_n++;
        }
    }
    st.help_valid = ui_state_valid;
    st.help_state = ui_state;
    st.ack_valid = ui_ack_valid;
    st.ack_age_s = ui_ack_valid ? (now - ui_ack_ms) / 1000u : 0;
    st.acked_total = node.stats.acked;
    st.uptime_s = now / 1000u;
#ifdef USE_SENSORS
    if (ina_ok) {
        st.power_valid = 1;
        st.bus_mv = (uint16_t)(ina_last.bus_mv < 0 ? 0 : ina_last.bus_mv > 65535 ? 65535 : ina_last.bus_mv);
        st.cur_ma = (int16_t)(ina_last.current_ua / 1000);
    }
#endif
    afet_ui_set_status(&ui, &st);
}

static void ui_poll(uint32_t now)
{
    static uint32_t next_scan, next_status;
    afet_ui_action_t a;
#ifndef UI_NO_KEYPAD
    if (now >= next_scan) {
        next_scan = now + 5u;
        char k = ui_hw_key();
        if (k && afet_ui_key(&ui, k, now, &a)) {
            ui_act(&a, now);
        }
    }
#else
    (void)next_scan;
#endif
    if (now >= next_status) {
        next_status = now + 500u;
        ui_fill_status(now);
    }
    if (afet_ui_tick(&ui, now, &a)) {
        ui_act(&a, now);
    }
}
#endif

#ifdef USE_HELP
/* Yardım mesajının durumu değişti: arayüz mesajıysa ekrana, değilse ESP8266'ya bildirilir */
static void help_notify(uint8_t seq, uint8_t state)
{
#ifdef USE_UI
    if (seq >= UI_SEQ_MIN) {
        if (seq == ui_last_seq) {
            ui_state = state;
            ui_state_valid = 1;
        }
        return;
    }
#endif
#ifdef USE_ESP
    esp_ack(seq, state);
#else
    (void)seq;
    (void)state;
#endif
}

/* Ağ katmanı kendi DATA'mızın sonucunu bildirir: ACK geldi (delivered) ya da vazgeçildi */
static void on_result(void *ctx, uint16_t seq, int delivered)
{
    (void)ctx;
    uint8_t es, st;
    if (afet_help_on_result(&help, seq, delivered, &es, &st)) {
        help_notify(es, st);
    }
}

static void help_poll(uint32_t now)
{
    afet_help_slot_t *slot = afet_help_next_unsent(&help);
    if (slot && node.routing.route.valid && afet_node_send_data(&node, slot->data, slot->len, now)) {
        afet_help_mark_sent(slot, node.last_sent_seq);
        help_notify(slot->esp_seq, AFET_HELP_SENT);
    }
    uint8_t es, st;
    if (afet_help_tick(&help, now, &es, &st)) {
        help_notify(es, st);
    }
}
#endif

#ifdef USE_ESP
static void esp_handle_line(const char *line, uint32_t now)
{
    afet_help_msg_t m;
    if (afet_help_parse(line, &m) != AFET_HELP_OK) {
        esp_bad_lines++; /* sağlama toplamı veya alan hatası: yanıt verilmez, ESP8266 yeniden dener */
        return;
    }
#ifdef USE_SENSORS
    if (!m.has_pos && gpsf_valid(&gpsf, now)) { /* telefon konum vermediyse düğümün konumu (yaklaşık) */
        m.has_pos = 1;
        m.node_pos = 1;
        m.lat_udeg = gpsf.lat_udeg;
        m.lon_udeg = gpsf.lon_udeg;
    }
#endif
    uint8_t payload[AFET_HELP_PAYLOAD_MAX];
    size_t plen = afet_help_pack(&m, payload);
    int st = afet_help_accept(&help, m.seq, payload, (uint8_t)plen, now);
    log_s("ESP mesaj #");
    log_u(m.seq);
    log_s(" kod ");
    log_u(m.code);
    log_c('\n');
    esp_ack(m.seq, (uint8_t)st);
}

static void esp_poll(uint32_t now)
{
    static uint32_t next_stat, rx_bytes, last_logged_bytes;
    int c;
    while ((c = esp_uart_read_byte()) >= 0) {
        rx_bytes++;
        if (afet_help_line_feed(&hline, (char)c) == 1) {
            esp_handle_line(hline.buf, now);
        }
    }
    if (now >= next_stat) {
        next_stat = now + ESP_STAT_PERIOD_MS;
        /* Hat tanısı: ESP8266'dan bayt geliyor mu (PD9 hattı), bozuk satır var mı. Yalnızca değişince yazılır. */
        if (rx_bytes != last_logged_bytes) {
            last_logged_bytes = rx_bytes;
            log_s("ESP rx bayt ");
            log_u(rx_bytes);
            log_s(" bozuk satir ");
            log_u(esp_bad_lines);
            log_s(" tasma ");
            log_u(esp_uart_overruns());
            log_c('\n');
        }
        char b[24];
        size_t n = afet_help_stat(node.routing.route.valid, afet_help_pending(&help), b);
        esp_uart_write((const uint8_t *)b, n);
    }
}
#endif

/* Düğüm yayın istediğinde radyo meşgul olabilir: kareyi küçük bir kuyruğa koyarız, ana döngü sırası gelince yollar. */
static struct {
    uint8_t data[AFET_MAX_FRAME];
    uint8_t len;
} txq[TXQ_SLOTS];
static uint8_t txq_head, txq_count;
static uint32_t tx_queued, tx_dropped, tx_done;
/* Görev çevrimi: jeton kovası. Bütçe (mikrosaniye yayın süresi) saniyede 10 ms (%1) dolar, en çok 3,6 sn birikir. */
#define DUTY_REFILL_US_PER_MS 10u
#define DUTY_CAP_US 3600000u
static uint32_t duty_tokens_us = DUTY_CAP_US, duty_last_ms;

static void radio_tx(void *ctx, const uint8_t *frame, size_t len)
{
    (void)ctx;
    if (txq_count >= TXQ_SLOTS || len > AFET_MAX_FRAME) {
        tx_dropped++;
        return;
    }
    uint8_t slot = (uint8_t)((txq_head + txq_count) % TXQ_SLOTS);
    memcpy(txq[slot].data, frame, len);
    txq[slot].len = (uint8_t)len;
    txq_count++;
    tx_queued++;
}

static int radio_busy(void *ctx)
{
    (void)ctx;
    return sx127x_channel_busy(&radio);
}

static uint32_t radio_rand(void *ctx)
{
    (void)ctx;
    uint32_t x = rng;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    rng = x;
    return x;
}

static void persist(void *ctx, uint32_t reserved)
{
    (void)ctx;
    flash_counter_store(reserved); /* yeniden başlatmada sayaç geri dönmesin */
}

/* Kuyruğun başındaki kareyi, radyo boşsa ve görev çevrimi bütçesi yetiyorsa yollar. Uzun vadede yayın payı <= %1;
 * kısa süreli ardışık yayınlara (ACK, iletme) izin verir. */
static void try_send(uint32_t now)
{
    uint32_t dt = now - duty_last_ms;
    duty_last_ms = now;
    duty_tokens_us += dt * DUTY_REFILL_US_PER_MS;
    if (duty_tokens_us > DUTY_CAP_US) {
        duty_tokens_us = DUTY_CAP_US;
    }
    if (!radio_ok || !txq_count || radio.tx_busy) {
        return;
    }
    uint32_t air_us = sx127x_airtime_us(&radio, txq[txq_head].len);
    if (duty_tokens_us < air_us) {
        return;
    }
    if (sx127x_send(&radio, txq[txq_head].data, txq[txq_head].len) == SX127X_OK) {
        duty_tokens_us -= air_us;
        txq_head = (uint8_t)((txq_head + 1) % TXQ_SLOTS);
        txq_count--;
    }
}

int main(void)
{
    sx127x_hal_t hal = {hal_xfer, hal_reset, 0};
    sx127x_cfg_t cfg;

    board_init();
    uint32_t reset_cause = wdt_reset_cause();
    spi2_init();
    sx127x_default_cfg(&cfg);
    cfg.sf = LORA_SF;
    afet_rq_init(&rq);

    log_s("== LoRa düğümü ");
    log_u(NODE_ID);
    log_s(" (433,175 MHz, SF");
    log_u(LORA_SF);
    log_s(", 10 dBm) ==\n");
    radio_ok = sx127x_init(&radio, &hal, &cfg) == SX127X_OK;
    if (radio_ok) {
        sx127x_start_rx(&radio);
    } else {
        log_s("modül bulunamadı: kablo ve beslemeyi kontrol edin (yeniden denenecek)\n");
    }

    afet_node_cfg_t ncfg;
    afet_node_default_cfg(&ncfg);
    ncfg.hello_period_ms = HELLO_PERIOD_MS;
    ncfg.timeout_ms = 3 * HELLO_PERIOD_MS + 10000u; /* üç HELLO kaçarsa komşu düşer */
    ncfg.ack_timeout_ms = 1000u + (1000u << (LORA_SF - 7)); /* SF7'de 2 sn; yayın süresiyle birlikte uzar */
    afet_radio_if_t rif = {radio_tx, radio_busy, radio_rand, 0};
#ifdef USE_SENSORS
    sensors_init(board_millis());
#endif
    afet_node_init(&node, NODE_ID, 0, &ncfg, &rif, KEY, flash_counter_load(), persist, 0, board_millis());
#ifdef USE_HELP
    afet_help_init(&help);
    afet_node_set_on_result(&node, on_result, 0);
#endif
#ifdef USE_ESP
    esp_uart_init();
    afet_help_line_init(&hline);
    log_s("ESP8266 portalı açık (USART3, 9600 baud)\n");
#endif
#ifdef USE_UI
    ui_hw_init();
#ifdef UI_NO_KEYPAD
    /* Tuş takımı yok (--tussuz): PIN ve menü yok, ekran yalnızca durumu gösterir. Mesaj yollayan arayüz kapalıdır. */
    afet_ui_cfg_t ucfg = {0, 0, ui_hw_rand, 0, RSSI_1M_X10 / 10.0f, PATHLOSS_N_X10 / 10.0f, 1};
    afet_ui_init(&ui, ui_hw_gfx(), &ucfg, 0, board_millis());
    log_s("TFT açık (tuşsuz mod: yalnızca durum gösterir)\n");
#else
    afet_pin_init(&pin_rec, ui_hw_pin_store(), board_millis());
    afet_ui_cfg_t ucfg = {UI_AUTOLOCK_MS, CHECKIN_PERIOD_S, ui_hw_rand, 0, RSSI_1M_X10 / 10.0f, PATHLOSS_N_X10 / 10.0f, 0};
    afet_ui_init(&ui, ui_hw_gfx(), &ucfg, &pin_rec, board_millis());
    log_s("TFT + tuş takımı açık (PIN ");
    log_s(afet_pin_is_set(&pin_rec) ? "kayıtlı" : "ilk kurulum");
    log_s(")\n");
#endif
#endif

    uint32_t next_data = DATA_PERIOD_MS, sent_data = 0, rx_ok = 0, rx_crc = 0, rx_filtered = 0, green_until = 0, blue_until = 0;
    uint32_t last_acked = 0, report_no = 0, next_drain = 0;
    int wdt_flag = (reset_cause & WDT_RESET_WATCHDOG) != 0;
    if (wdt_flag) {
        log_s("UYARI: önceki açılış watchdog sıfırlamasıyla bitti (program takılmıştı)\n");
    }
    wdt_start(WDT_TIMEOUT_MS);
    uint32_t next_health = HEALTH_PERIOD_MS, faults = 0;
    int had_route = 0, summarized = 0;
    for (;;) {
        wdt_kick();
        uint32_t now = board_millis();
        uint8_t buf[AFET_MAX_FRAME + 8];
        size_t len = 0;
        float rssi = 0;

        if (now >= next_health) {
            next_health = now + HEALTH_PERIOD_MS;
            uint8_t version, op_mode;
            if (radio_ok && sx127x_health(&radio, &version, &op_mode) != SX127X_OK) {
                radio_ok = 0;
                faults++;
                log_s("modül arızası: ");
                log_u(now / 1000);
                log_s(" sn, sürüm ");
                log_hex(version);
                log_s(", mod ");
                log_hex(op_mode);
                log_c('\n');
            }
            if (!radio_ok && sx127x_init(&radio, &hal, &cfg) == SX127X_OK) {
                sx127x_start_rx(&radio);
                radio_ok = 1;
                log_s("modül yeniden kuruldu: ");
                log_u(board_millis() / 1000);
                log_s(" sn\n");
            }
        }

        int ev = radio_ok ? sx127x_poll(&radio, buf, sizeof(buf), &len, &rssi) : SX127X_EV_NONE;
        if (ev == SX127X_EV_TX_DONE) {
            tx_done++;
            green_until = now + 100;
        } else if (ev == SX127X_EV_RX_DONE) {
            if (len <= AFET_OFF_LAST_HOP || buf[AFET_OFF_LAST_HOP] > 31 || !(HEAR_MASK & (1u << buf[AFET_OFF_LAST_HOP]))) {
                rx_filtered++;
            } else {
                rx_ok++;
                blue_until = now + 100;
                afet_node_set_rx_snr(&node, radio.last_snr_db);
                afet_node_on_rx(&node, buf, len, rssi, now);
            }
        } else if (ev == SX127X_EV_RX_CRC_ERR) {
            rx_crc++;
        }

        if (afet_node_next_wakeup(&node) <= now) {
            afet_node_tick(&node, now);
        }
        try_send(now);
#ifdef USE_SENSORS
        sensors_poll(now);
#endif
#ifdef USE_HELP
        help_poll(now);
#endif
#ifdef USE_ESP
        esp_poll(now);
#endif
#ifdef USE_UI
        ui_poll(now);
#endif

        if (!had_route && node.routing.route.valid) {
            had_route = 1;
            log_s("yol kuruldu: ");
            log_u((uint32_t)(now / 1000));
            log_s(" sn, sonraki sekme ");
            log_u(node.routing.route.next_hop);
            log_s(", maliyet ");
            log_u(node.routing.route.metric);
            log_c('\n');
        }
        if (node.stats.acked != last_acked) {
            last_acked = node.stats.acked;
#ifdef USE_UI
            ui_ack_valid = 1;
            ui_ack_ms = now;
#endif
            log_s("ACK alındı (toplam ");
            log_u(last_acked);
            log_s(")\n");
        }

        if (now >= next_data) {
            next_data += DATA_PERIOD_MS;
            /* Rapor biçimi (gateway/receiver/report.py). Sensörsüz: tür 1 (durum), 7 bayt.
             * Sensörlü: tür 4 (saha raporu, 24 bayt: konum, hareketsizlik, güç).
             * Yol yoksa (veya öncekiler hâlâ kuyruktaysa) rapor kuyruğa alınır ve yol gelince sırayla yollanır. */
#ifdef USE_SENSORS
            uint8_t payload[AFET_FIELD_BYTES];
            size_t plen = sensors_report(payload, (uint8_t)report_no, now);
#else
            uint8_t payload[7] = {1, 0, 0, 0, 0, 100, (uint8_t)report_no};
            size_t plen = sizeof(payload);
#endif
            report_no++;
            int sent = 0;
            if (node.routing.route.valid && !rq.count) {
                sent = afet_node_send_data(&node, payload, plen, now);
            }
            if (sent) {
                sent_data++;
                if (report_no % NEIGH_EVERY == 0) {
                    uint8_t nb[AFET_NEIGH_REPORT_MAX_BYTES];
                    size_t nlen = afet_neigh_pack(node.neigh, AFET_MAX_NEIGH, now, ncfg.timeout_ms, (uint8_t)report_no, nb);
                    afet_node_send_data(&node, nb, nlen, now);
                }
                if (report_no % HEALTH_EVERY == 2) {
                    uint8_t hb[AFET_HEALTH_BYTES];
                    uint8_t flt = (uint8_t)((faults > 127 ? 127 : faults) | (wdt_flag ? 0x80 : 0)); /* bit7 = watchdog sıfırlaması */
                    afet_health_extra_t hx = {now / 1000u, rx_crc, rx_filtered, flt};
                    afet_health_pack(&node.stats, &hx, (uint8_t)report_no, hb);
                    afet_node_send_data(&node, hb, sizeof(hb), now);
                }
                log_s("veri yollandı #");
                log_u(report_no);
            } else {
#ifdef USE_SENSORS
                payload[23] |= AFET_FIELD_FLAG_QUEUED;
#endif
                afet_rq_push(&rq, payload, plen);
                log_s("rapor kuyruğa #");
                log_u(report_no);
                log_s(" (kuyrukta ");
                log_u(rq.count);
                log_s(")");
            }
#ifdef USE_SENSORS
            log_s(payload[23] & AFET_FIELD_FLAG_GPS ? " gps" : " gps-yok");
            log_s(payload[23] & AFET_FIELD_FLAG_IMU ? " imu" : " imu-yok");
            log_s(payload[23] & AFET_FIELD_FLAG_INA ? " ina" : " ina-yok");
#endif
            log_c('\n');
        }

        /* Kuyruğu boşalt: yol varsa en eski rapor, DRAIN_PERIOD_MS aralıkla */
        if (rq.count && node.routing.route.valid && now >= next_drain) {
            size_t qlen = 0;
            const uint8_t *qp = afet_rq_peek(&rq, &qlen);
            if (qp && afet_node_send_data(&node, qp, qlen, now)) {
                afet_rq_pop(&rq);
                sent_data++;
                next_drain = now + DRAIN_PERIOD_MS;
                log_s("kuyruktan yollandı (kalan ");
                log_u(rq.count);
                log_s(")\n");
            }
        }

        if (!summarized && now >= SUMMARY_AT_MS) {
            summarized = 1;
            log_s("rx ");
            log_u(rx_ok);
            log_s(" (CRC hatalı ");
            log_u(rx_crc);
            log_s(", süzülen ");
            log_u(rx_filtered);
            log_s("), tx ");
            log_u(tx_done);
            log_s(" (kuyruğa ");
            log_u(tx_queued);
            log_s(", düşen ");
            log_u(tx_dropped);
            log_s("), veri ");
            log_u(sent_data);
            log_s(", ack ");
            log_u(node.stats.acked);
            log_s(", yeniden ");
            log_u(node.stats.retx);
            log_s(", vazgeç ");
            log_u(node.stats.drop_retry);
            log_s(", güvenlik ");
            log_u(node.stats.drop_security);
            log_s(", arıza ");
            log_u(faults);
            log_s("\n<BITTI>\n");
        }
        board_led(0, now < green_until);
        board_led(1, node.routing.route.valid);
        board_led(2, !radio_ok);
        board_led(3, now < blue_until);
    }
}
