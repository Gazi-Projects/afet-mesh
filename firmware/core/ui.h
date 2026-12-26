#ifndef AFET_UI_H
#define AFET_UI_H

#include <stddef.h>
#include <stdint.h>

#include "pin.h"

/* TFT + 4x4 tuş takımı arayüzü (donanımdan bağımsız; çizim ve zil gfx arayüzü üzerinden yapılır).
 *
 * Tuşlar: rakamlar PIN ve seçim için, '#' onay, '*' sil/geri.  Ana ekranda A = acil durum (SOS), B = radar,
 * C = check-in, D = ayrıntılı durum. Kilit ekranında A (SOS) PIN GEREKTİRMEZ: yardım istemek kilitlenmemelidir.
 * Ekranda yalnızca ASCII (5x7 yazı tipinde Türkçe harf yok).
 * Tuş takımı yoksa cfg.display_only = 1: PIN ve menü yok, yol/GPS/komşu/ACK/güç sayfaları ile radar sırayla döner.
 *
 * Çıktı eylemleri (ana program ağa yollar): yardım mesajı kodları docs/mesaj-arayuzu.md ile aynı:
 * 1 güvendeyim, 2 yardım lazım, 3 yaralı var, 4 enkaz altındayım, 5 su/yiyecek, 6 diğer,
 * 7 sessiz alarm (zorlama PIN'i), 8 check-in, 9 check-in kaçırıldı. */

#define AFET_HELP_CODE_SILENT 7
#define AFET_HELP_CODE_CHECKIN 8
#define AFET_HELP_CODE_MISSED 9

typedef struct {
    void (*fill)(void *ctx, int x, int y, int w, int h, uint16_t color);
    int (*text)(void *ctx, int x, int y, const char *s, uint16_t fg, uint16_t bg, int scale);
    void (*line)(void *ctx, int x0, int y0, int x1, int y1, uint16_t color);
    void (*circle)(void *ctx, int cx, int cy, int r, uint16_t color);
    void (*buzz)(void *ctx, int on); /* NULL olabilir */
    void *ctx;
} afet_gfx_t;

typedef struct {
    uint32_t autolock_ms;       /* son tuştan bu kadar sonra kilitlenir (0 = kilitlenmez) */
    uint32_t checkin_period_s;  /* 0 = check-in zorunluluğu yok; >0: bu sürede bir check-in beklenir */
    void (*rand_bytes)(void *ctx, uint8_t *out, size_t n); /* PIN tuzu için rastgele bayt */
    void *rand_ctx;
    float rssi_1m_dbm, pathloss_n; /* mesafe tahmini (radar.h) */
    uint8_t display_only;       /* 1: tuş takımı yok; PIN istemez, kilitlenmez; durum sayfaları sırayla gösterilir (kiosk) */
} afet_ui_cfg_t;

typedef struct {
    uint8_t node_id, route_ok, next_hop;
    uint8_t gps_valid, sats;
    int32_t lat_udeg, lon_udeg;
    uint8_t has_gw_pos;
    int32_t gw_lat_udeg, gw_lon_udeg;
    uint8_t neigh_n;
    uint8_t neigh_id[8];
    int8_t neigh_rssi[8];
    uint8_t help_valid, help_state; /* arayüzden son yollanan mesajın durumu (help_msg.h durumları) */
    uint8_t ack_valid;              /* en az bir kendi mesajımız ACK aldı */
    uint32_t ack_age_s, acked_total; /* son ACK'ten beri geçen süre, toplam ACK */
    uint8_t power_valid;            /* INA219 verisi var */
    uint16_t bus_mv;
    int16_t cur_ma;
    uint32_t uptime_s;
} afet_ui_status_t;

typedef enum { AFET_UI_NONE = 0, AFET_UI_SEND_HELP, AFET_UI_SILENT_ALARM, AFET_UI_CHECKIN, AFET_UI_MISSED_CHECKIN } afet_ui_action_kind_t;

typedef struct {
    uint8_t kind;
    uint8_t help_code; /* yollanacak tür 7 kodu */
} afet_ui_action_t;

typedef enum {
    UI_SETUP_PIN, UI_SETUP_PIN2, UI_SETUP_DURESS, UI_SETUP_DURESS2, UI_LOCK, UI_HOME, UI_SOS, UI_SOS_STATE,
    UI_RADAR, UI_CHECKIN, UI_STATUS, UI_KIOSK
} afet_ui_screen_t;

typedef struct {
    afet_gfx_t gfx;
    afet_ui_cfg_t cfg;
    afet_pin_t *pin;
    afet_ui_status_t st;
    uint8_t screen, drawn_screen, dirty, duress_session, locked_sos, after_unlock_checkin, sos_sel;
    char buf[AFET_PIN_MAX + 1];
    uint8_t buf_len;
    char first[AFET_PIN_MAX + 1]; /* kurulumda ilk girilen (doğrulanacak) PIN */
    char pin1[AFET_PIN_MAX + 1];  /* kurulumda doğrulanmış normal PIN (zorlama PIN'i ile birlikte kaydedilir) */
    char msg[28];                 /* tek satırlık uyarı (yanlış PIN, bekleme ...) */
    uint32_t last_key_ms, last_draw_ms, last_checkin_ms, buzz_off_ms, last_warn_ms;
    uint8_t missed_sent, kiosk_page;
} afet_ui_t;

void afet_ui_init(afet_ui_t *u, const afet_gfx_t *gfx, const afet_ui_cfg_t *cfg, afet_pin_t *pin, uint32_t now_ms);
void afet_ui_set_status(afet_ui_t *u, const afet_ui_status_t *st);
/* Bir tuş basıldı. Dönüş 1: ana programın yapması gereken bir eylem var (*act dolu). */
int afet_ui_key(afet_ui_t *u, char key, uint32_t now_ms, afet_ui_action_t *act);
/* Ana döngüden sık çağrılır: zamanlayıcılar (otomatik kilit, check-in), ekran yenileme, zil. */
int afet_ui_tick(afet_ui_t *u, uint32_t now_ms, afet_ui_action_t *act);
int afet_ui_screen(const afet_ui_t *u);

#endif
