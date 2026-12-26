#include "ui.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

#include "radar.h"

#define W 320
#define H 240
#define C_BG 0x0000
#define C_FG 0xFFFF
#define C_DIM 0x8410
#define C_OK 0x07E0
#define C_BAD 0xF800
#define C_WARN 0xFD20
#define C_ACC 0x34DF
#define ROW_Y0 34
#define ROW_H 24
#define REFRESH_MS 1000u
#define CHECKIN_WARN_FRACTION 5u /* süre biterken son 1/5'inde uyarı */

static const char *const HELP_NAMES[7] = {"", "Guvendeyim", "Yardim lazim", "Yarali var", "Enkaz altindayim", "Su/yiyecek lazim", "Diger"};

static void clear_screen(afet_ui_t *u)
{
    u->gfx.fill(u->gfx.ctx, 0, 0, W, H, C_BG);
}

static void header(afet_ui_t *u, const char *title)
{
    u->gfx.fill(u->gfx.ctx, 0, 0, W, 28, C_ACC);
    u->gfx.text(u->gfx.ctx, 8, 6, title, C_BG, C_ACC, 2);
}

static void footer(afet_ui_t *u, const char *s)
{
    u->gfx.fill(u->gfx.ctx, 0, H - 14, W, 14, C_BG);
    u->gfx.text(u->gfx.ctx, 4, H - 11, s, C_DIM, C_BG, 1);
}

/* Bir metin satırı: bütün bant arka planla silinip yazılır (flicker'sız güncelleme için) */
static void row(afet_ui_t *u, int r, const char *s, uint16_t color)
{
    int y = ROW_Y0 + r * ROW_H;
    u->gfx.fill(u->gfx.ctx, 0, y, W, ROW_H - 2, C_BG);
    u->gfx.text(u->gfx.ctx, 8, y + 2, s, color, C_BG, 2);
}

static void set_msg(afet_ui_t *u, const char *s)
{
    strncpy(u->msg, s, sizeof(u->msg) - 1);
    u->msg[sizeof(u->msg) - 1] = 0;
}

static void go(afet_ui_t *u, afet_ui_screen_t s)
{
    u->screen = (uint8_t)s;
    u->buf_len = 0;
    u->buf[0] = 0;
    u->dirty = 1;
    u->last_draw_ms = 0;
}


static void buzz(afet_ui_t *u, uint32_t now, uint32_t dur_ms)
{
    if (u->gfx.buzz) {
        u->gfx.buzz(u->gfx.ctx, 1);
        u->buzz_off_ms = now + dur_ms;
        if (u->buzz_off_ms == 0) {
            u->buzz_off_ms = 1;
        }
    }
}

static void stars(char *out, uint8_t n)
{
    for (uint8_t i = 0; i < n; i++) {
        out[i] = '*';
    }
    out[n] = 0;
}

static void fmt_coord(char *out, size_t n, const char *tag, int32_t udeg)
{
    int32_t a = udeg < 0 ? -udeg : udeg;
    snprintf(out, n, "%s%s%ld.%06ld", tag, udeg < 0 ? "-" : "", (long)(a / 1000000), (long)(a % 1000000));
}

static uint32_t checkin_remaining_s(const afet_ui_t *u, uint32_t now)
{
    uint32_t period_ms = u->cfg.checkin_period_s * 1000u;
    uint32_t el = now - u->last_checkin_ms;
    return el >= period_ms ? 0 : (period_ms - el) / 1000u;
}

/* ---------------- çizimler ---------------- */
static void draw_pin_entry(afet_ui_t *u, const char *title, const char *hint)
{
    char s[24];
    header(u, title);
    row(u, 0, hint, C_FG);
    stars(s, u->buf_len);
    row(u, 2, s, C_OK);
    row(u, 4, u->msg, C_BAD);
}

static void draw_lock(afet_ui_t *u, uint32_t now)
{
    char s[28];
    header(u, "KILITLI");
    row(u, 0, "PIN girin, # onay", C_FG);
    stars(s, u->buf_len);
    row(u, 2, s, C_OK);
    uint32_t left = afet_pin_lock_remaining_ms(u->pin, now);
    if (left) {
        snprintf(s, sizeof(s), "Bekleyin: %lu sn", (unsigned long)((left + 999u) / 1000u));
        row(u, 4, s, C_BAD);
    } else {
        row(u, 4, u->msg, C_BAD);
    }
    footer(u, "A: acil durum (PIN gerekmez)   C: check-in");
}

static void draw_home(afet_ui_t *u, uint32_t now)
{
    char s[28];
    snprintf(s, sizeof(s), "AFET MESH  #%u", u->st.node_id);
    header(u, s);
    if (u->st.route_ok) {
        snprintf(s, sizeof(s), "Yol: VAR (sekme %u)", u->st.next_hop);
        row(u, 0, s, C_OK);
    } else {
        row(u, 0, "Yol: YOK", C_BAD);
    }
    if (u->st.gps_valid) {
        snprintf(s, sizeof(s), "GPS: %u uydu", u->st.sats);
        row(u, 1, s, C_OK);
    } else {
        row(u, 1, "GPS: konum yok", C_WARN);
    }
    snprintf(s, sizeof(s), "Komsu: %u", u->st.neigh_n);
    row(u, 2, s, C_FG);
    if (u->st.help_valid) {
        static const char *const names[5] = {"kuyrukta", "yollandi", "ULASTI", "reddedildi", "ULASMADI"};
        snprintf(s, sizeof(s), "Mesaj: %s", u->st.help_state < 5 ? names[u->st.help_state] : "?");
        row(u, 3, s, u->st.help_state == 2 ? C_OK : C_FG);
    } else {
        row(u, 3, "Mesaj: -", C_DIM);
    }
    if (u->cfg.checkin_period_s) {
        uint32_t r = checkin_remaining_s(u, now);
        snprintf(s, sizeof(s), "Check-in: %lu:%02lu", (unsigned long)(r / 60u), (unsigned long)(r % 60u));
        int warn = r * CHECKIN_WARN_FRACTION <= u->cfg.checkin_period_s;
        row(u, 4, warn ? "CHECK-IN ZAMANI: C" : s, warn ? C_BAD : C_FG);
    } else {
        row(u, 4, "", C_BG);
    }
    footer(u, "A:SOS B:Radar C:Check-in D:Durum #:Kilitle");
}

static void draw_sos(afet_ui_t *u)
{
    char s[28];
    header(u, "ACIL DURUM");
    for (int i = 1; i <= 6; i++) {
        snprintf(s, sizeof(s), "%c%d %s", u->sos_sel == i ? '>' : ' ', i, HELP_NAMES[i]);
        row(u, i - 1, s, u->sos_sel == i ? (i >= 2 && i <= 4 ? C_BAD : C_OK) : C_FG);
    }
    footer(u, "1-6: sec   #: GONDER   *: geri");
}

static void draw_sos_state(afet_ui_t *u)
{
    static const char *const names[5] = {"Kuyrukta, ag bekleniyor", "Gonderildi, onay bekleniyor", "ULASTI", "Reddedildi (cok sik)", "Ulasmadi"};
    header(u, "MESAJ DURUMU");
    row(u, 0, u->sos_sel >= 1 && u->sos_sel <= 6 ? HELP_NAMES[u->sos_sel] : "", C_FG);
    if (u->st.help_valid && u->st.help_state < 5) {
        row(u, 2, names[u->st.help_state], u->st.help_state == 2 ? C_OK : (u->st.help_state >= 3 ? C_BAD : C_WARN));
    } else {
        row(u, 2, "Gonderiliyor...", C_WARN);
    }
    footer(u, "Herhangi bir tus: geri");
}

static void draw_checkin(afet_ui_t *u)
{
    header(u, "CHECK-IN");
    row(u, 0, "Iyiyim mesaji gonderilsin mi?", C_FG);
    row(u, 2, "#: evet     *: hayir", C_OK);
}

static void draw_status(afet_ui_t *u)
{
    char s[28];
    header(u, "DURUM");
    if (u->st.gps_valid) {
        fmt_coord(s, sizeof(s), "E ", u->st.lat_udeg);
        row(u, 0, s, C_FG);
        fmt_coord(s, sizeof(s), "B ", u->st.lon_udeg);
        row(u, 1, s, C_FG);
    } else {
        row(u, 0, "GPS konumu yok", C_WARN);
        row(u, 1, "", C_BG);
    }
    for (int i = 0; i < 4; i++) {
        if (i < u->st.neigh_n) {
            float d = afet_radar_dist_from_rssi((float)u->st.neigh_rssi[i], u->cfg.rssi_1m_dbm, u->cfg.pathloss_n);
            snprintf(s, sizeof(s), "#%u %d dBm ~%u m", u->st.neigh_id[i], u->st.neigh_rssi[i], (unsigned)(d + 0.5f));
            row(u, 2 + i, s, C_FG);
        } else {
            row(u, 2 + i, "", C_BG);
        }
    }
    footer(u, "Mesafe RSSI'dan tahmindir (yaklasik)   *: geri");
}

#define R_CX 215
#define R_CY 136
#define R_MAX 88
#define R_RANGE_M 1000.0f

static void draw_radar(afet_ui_t *u, const char *foot)
{
    char s[28];
    afet_gfx_t *g = &u->gfx;
    header(u, "RADAR");
    g->fill(g->ctx, 0, 30, W, H - 30 - 14, C_BG);
    /* halkalar: 10 m, 100 m, 1 km (logaritmik) */
    static const float rings[3] = {10.0f, 100.0f, 1000.0f};
    for (int i = 0; i < 3; i++) {
        g->circle(g->ctx, R_CX, R_CY, afet_radar_radius_px(rings[i], R_RANGE_M, R_MAX), C_DIM);
    }
    g->fill(g->ctx, R_CX - 2, R_CY - 2, 5, 5, C_FG); /* biz */
    g->text(g->ctx, R_CX - 3, R_CY - R_MAX - 12, "K", C_DIM, C_BG, 1);
    g->text(g->ctx, 4, 34, "Halkalar:", C_DIM, C_BG, 1);
    g->text(g->ctx, 4, 44, "10 m / 100 m / 1 km", C_DIM, C_BG, 1);
    /* gateway: yön gerçek (GPS koordinatlarından, kuzey yukarı) */
    if (u->st.gps_valid && u->st.has_gw_pos) {
        float d, b;
        afet_radar_geo(u->st.lat_udeg, u->st.lon_udeg, u->st.gw_lat_udeg, u->st.gw_lon_udeg, &d, &b);
        int r = afet_radar_radius_px(d, R_RANGE_M, R_MAX);
        /* kuzey yukarı: x = sin(b), y = -cos(b); tablo yerine küçük sinüs yaklaşımı yerine libm */
        float rad = b * 0.017453292f;
        int x = R_CX + (int)(r * sinf(rad)), y = R_CY - (int)(r * cosf(rad));
        g->fill(g->ctx, x - 4, y - 4, 9, 9, C_OK);
        snprintf(s, sizeof(s), "GW %u m %s", (unsigned)(d + 0.5f), afet_radar_compass8(b));
        g->text(g->ctx, 4, 70, s, C_OK, C_BG, 1);
    } else {
        g->text(g->ctx, 4, 70, u->st.has_gw_pos ? "GW: GPS bekleniyor" : "GW konumu tanimsiz", C_DIM, C_BG, 1);
    }
    /* komşular: mesafe RSSI'dan, YÖN BİLİNMEZ: halka üzerinde eşit aralıklı dağıtılır */
    for (int i = 0; i < u->st.neigh_n && i < 8; i++) {
        float d = afet_radar_dist_from_rssi((float)u->st.neigh_rssi[i], u->cfg.rssi_1m_dbm, u->cfg.pathloss_n);
        int r = afet_radar_radius_px(d, R_RANGE_M, R_MAX);
        float a = (float)i * 6.2831853f / (float)(u->st.neigh_n > 0 ? u->st.neigh_n : 1) + 0.5f;
        int x = R_CX + (int)(r * sinf(a)), y = R_CY - (int)(r * cosf(a));
        g->circle(g->ctx, x, y, 4, C_WARN);
        snprintf(s, sizeof(s), "#%u", u->st.neigh_id[i]);
        g->text(g->ctx, x + 6, y - 3, s, C_WARN, C_BG, 1);
        snprintf(s, sizeof(s), "#%u ~%u m", u->st.neigh_id[i], (unsigned)(d + 0.5f));
        g->text(g->ctx, 4, 86 + i * 10, s, C_WARN, C_BG, 1);
    }
    footer(u, foot);
}

/* ---- tuşsuz mod: sayfalar sırayla döner (durum, komşular, radar) ---- */
#define KIOSK_PAGES 3
#define KIOSK_PAGE_MS 6000u

static void draw_kiosk(afet_ui_t *u, uint32_t now)
{
    char s[28];
    (void)now;
    if (u->kiosk_page == 2) {
        draw_radar(u, "Tussuz mod 3/3: komsu yonu bilinmez, yalniz mesafe");
        return;
    }
    if (u->kiosk_page == 1) {
        snprintf(s, sizeof(s), "KOMSULAR  #%u", u->st.node_id);
        header(u, s);
        for (int i = 0; i < 6; i++) {
            if (i < u->st.neigh_n) {
                float d = afet_radar_dist_from_rssi((float)u->st.neigh_rssi[i], u->cfg.rssi_1m_dbm, u->cfg.pathloss_n);
                snprintf(s, sizeof(s), "#%u %d dBm ~%um", u->st.neigh_id[i], u->st.neigh_rssi[i], (unsigned)(d + 0.5f));
                row(u, i, s, C_FG);
            } else {
                row(u, i, i == 0 ? "Komsu duyulmuyor" : "", i == 0 ? C_WARN : C_BG);
            }
        }
        footer(u, "Tussuz mod 2/3: mesafe RSSI'dan tahmindir");
        return;
    }
    snprintf(s, sizeof(s), "DURUM  #%u", u->st.node_id);
    header(u, s);
    if (u->st.route_ok) {
        snprintf(s, sizeof(s), "Yol: VAR (sekme %u)", u->st.next_hop);
        row(u, 0, s, C_OK);
    } else {
        row(u, 0, "Yol: YOK (ag araniyor)", C_BAD);
    }
    if (u->st.gps_valid) {
        snprintf(s, sizeof(s), "GPS: %u uydu", u->st.sats);
        row(u, 1, s, C_OK);
    } else {
        row(u, 1, "GPS: konum yok", C_WARN);
    }
    snprintf(s, sizeof(s), "Komsu: %u", u->st.neigh_n);
    row(u, 2, s, u->st.neigh_n ? C_FG : C_WARN);
    if (u->st.ack_valid) {
        snprintf(s, sizeof(s), "ACK: %lu sn once (%lu)", (unsigned long)u->st.ack_age_s, (unsigned long)u->st.acked_total);
        row(u, 3, s, u->st.ack_age_s <= 60u ? C_OK : C_WARN);
    } else {
        row(u, 3, "ACK: henuz yok", C_WARN);
    }
    if (u->st.power_valid) {
        snprintf(s, sizeof(s), "Guc: %u.%02u V %d mA", (unsigned)(u->st.bus_mv / 1000u), (unsigned)((u->st.bus_mv % 1000u) / 10u), (int)u->st.cur_ma);
        row(u, 4, s, u->st.bus_mv >= 4500u ? C_FG : C_WARN);
    } else {
        row(u, 4, "Guc: olculmuyor", C_DIM);
    }
    snprintf(s, sizeof(s), "Calisma: %lu:%02lu:%02lu", (unsigned long)(u->st.uptime_s / 3600u), (unsigned long)((u->st.uptime_s / 60u) % 60u),
             (unsigned long)(u->st.uptime_s % 60u));
    row(u, 5, s, C_DIM);
    footer(u, "Tussuz mod 1/3: sayfalar 6 sn'de bir doner");
}

static void draw(afet_ui_t *u, uint32_t now)
{
    switch (u->screen) {
    case UI_SETUP_PIN: draw_pin_entry(u, "PIN BELIRLE", "Yeni PIN (4-8 hane), #"); break;
    case UI_SETUP_PIN2: draw_pin_entry(u, "PIN BELIRLE", "PIN'i tekrar girin, #"); break;
    case UI_SETUP_DURESS: draw_pin_entry(u, "ZORLAMA PIN", "Baski PIN'i (farkli), #"); break;
    case UI_SETUP_DURESS2: draw_pin_entry(u, "ZORLAMA PIN", "Tekrar girin, #"); break;
    case UI_LOCK: draw_lock(u, now); break;
    case UI_HOME: draw_home(u, now); break;
    case UI_SOS: draw_sos(u); break;
    case UI_SOS_STATE: draw_sos_state(u); break;
    case UI_RADAR: draw_radar(u, "Komsu yonu bilinmez (pusula yok), yalniz mesafe   *: geri"); break;
    case UI_CHECKIN: draw_checkin(u); break;
    case UI_STATUS: draw_status(u); break;
    case UI_KIOSK: draw_kiosk(u, now); break;
    default: break;
    }
}

/* ---------------- mantık ---------------- */
void afet_ui_init(afet_ui_t *u, const afet_gfx_t *gfx, const afet_ui_cfg_t *cfg, afet_pin_t *pin, uint32_t now_ms)
{
    memset(u, 0, sizeof(*u));
    u->gfx = *gfx;
    u->cfg = *cfg;
    u->pin = pin;
    u->last_key_ms = now_ms;
    u->last_checkin_ms = now_ms;
    u->sos_sel = 2;
    if (u->cfg.pathloss_n < 1.0f) {
        u->cfg.pathloss_n = AFET_RADAR_PATHLOSS_N;
        u->cfg.rssi_1m_dbm = AFET_RADAR_RSSI_1M_DBM;
    }
    u->drawn_screen = 255;
    if (u->cfg.display_only) {
        go(u, UI_KIOSK);
        return;
    }
    go(u, afet_pin_is_set(pin) ? UI_LOCK : UI_SETUP_PIN);
}

void afet_ui_set_status(afet_ui_t *u, const afet_ui_status_t *st)
{
    u->st = *st;
}

int afet_ui_screen(const afet_ui_t *u)
{
    return u->screen;
}

static void act(afet_ui_action_t *a, uint8_t kind, uint8_t code)
{
    a->kind = kind;
    a->help_code = code;
}

static void lock_now(afet_ui_t *u)
{
    u->duress_session = 0;
    u->locked_sos = 0;
    u->after_unlock_checkin = 0;
    u->msg[0] = 0;
    go(u, UI_LOCK);
}

static int enter_digit(afet_ui_t *u, char key)
{
    if (key >= '0' && key <= '9') {
        if (u->buf_len < AFET_PIN_MAX) {
            u->buf[u->buf_len++] = key;
            u->buf[u->buf_len] = 0;
        }
        u->msg[0] = 0;
        u->dirty = 1;
        return 1;
    }
    if (key == '*') {
        if (u->buf_len) {
            u->buf[--u->buf_len] = 0;
        }
        u->dirty = 1;
        return 1;
    }
    return 0;
}

static void setup_confirm(afet_ui_t *u, uint32_t now)
{
    uint8_t salt[16];
    switch (u->screen) {
    case UI_SETUP_PIN:
        if (u->buf_len < AFET_PIN_MIN) {
            set_msg(u, "En az 4 hane");
            u->dirty = 1;
            return;
        }
        memcpy(u->first, u->buf, sizeof(u->first));
        u->msg[0] = 0;
        go(u, UI_SETUP_PIN2);
        return;
    case UI_SETUP_PIN2:
        if (strcmp(u->first, u->buf) != 0) {
            set_msg(u, "PIN'ler uyusmadi");
            go(u, UI_SETUP_PIN);
            return;
        }
        memcpy(u->pin1, u->first, sizeof(u->pin1));
        u->msg[0] = 0;
        go(u, UI_SETUP_DURESS);
        return;
    case UI_SETUP_DURESS:
        if (u->buf_len < AFET_PIN_MIN) {
            set_msg(u, "En az 4 hane");
            u->dirty = 1;
            u->buf_len = 0;
            u->buf[0] = 0;
            return;
        }
        if (strcmp(u->pin1, u->buf) == 0) {
            set_msg(u, "PIN ile ayni olamaz");
            u->dirty = 1;
            u->buf_len = 0;
            u->buf[0] = 0;
            return;
        }
        memcpy(u->first, u->buf, sizeof(u->first));
        u->msg[0] = 0;
        go(u, UI_SETUP_DURESS2);
        return;
    case UI_SETUP_DURESS2:
        if (strcmp(u->first, u->buf) != 0) {
            set_msg(u, "PIN'ler uyusmadi");
            go(u, UI_SETUP_DURESS);
            return;
        }
        if (u->cfg.rand_bytes) {
            u->cfg.rand_bytes(u->cfg.rand_ctx, salt, sizeof(salt));
        } else {
            memset(salt, 0xA5, sizeof(salt)); /* rastgele kaynak yoksa sabit tuz (yalnızca deneme): gerçek derlemede verilir */
        }
        if (afet_pin_set(u->pin, u->pin1, u->first, salt, now) != AFET_PIN_OK) {
            set_msg(u, "Kaydedilemedi");
            go(u, UI_SETUP_PIN);
            return;
        }
        memset(u->pin1, 0, sizeof(u->pin1));
        memset(u->first, 0, sizeof(u->first));
        u->msg[0] = 0;
        u->last_checkin_ms = now;
        go(u, UI_HOME);
        return;
    default:
        return;
    }
}

static int lock_confirm(afet_ui_t *u, uint32_t now, afet_ui_action_t *a)
{
    int r = afet_pin_check(u->pin, u->buf, now);
    u->buf_len = 0;
    u->buf[0] = 0;
    u->dirty = 1;
    if (r == AFET_PIN_OK || r == AFET_PIN_OK_DURESS) {
        int duress = r == AFET_PIN_OK_DURESS;
        u->duress_session = (uint8_t)duress;
        u->msg[0] = 0;
        u->last_key_ms = now;
        go(u, u->after_unlock_checkin ? UI_CHECKIN : UI_HOME);
        u->after_unlock_checkin = 0;
        if (duress) {
            act(a, AFET_UI_SILENT_ALARM, AFET_HELP_CODE_SILENT); /* ekranda hiçbir fark yok: baskı altındaki kişi güvende kalsın */
            return 1;
        }
        return 0;
    }
    if (r == AFET_PIN_LOCKED) {
        set_msg(u, "Beklemede");
    } else if (r == AFET_PIN_BAD_FORMAT) {
        set_msg(u, "PIN 4-8 hane");
    } else if (r == AFET_PIN_WRONG) {
        char m[28];
        snprintf(m, sizeof(m), "Yanlis PIN (%u)", afet_pin_fails(u->pin));
        set_msg(u, m);
    } else {
        set_msg(u, "PIN yok");
    }
    return 0;
}

int afet_ui_key(afet_ui_t *u, char key, uint32_t now, afet_ui_action_t *a)
{
    a->kind = AFET_UI_NONE;
    a->help_code = 0;
    if (!key || u->cfg.display_only) {
        return 0;
    }
    u->last_key_ms = now;
    switch (u->screen) {
    case UI_SETUP_PIN:
    case UI_SETUP_PIN2:
    case UI_SETUP_DURESS:
    case UI_SETUP_DURESS2:
        if (key == '#') {
            setup_confirm(u, now);
        } else {
            enter_digit(u, key);
        }
        return 0;
    case UI_LOCK:
        if (key == 'A') {
            u->locked_sos = 1;
            u->sos_sel = 2;
            go(u, UI_SOS);
        } else if (key == 'C') {
            u->after_unlock_checkin = 1;
            set_msg(u, "Check-in icin PIN girin");
            u->dirty = 1;
        } else if (key == '#') {
            return lock_confirm(u, now, a);
        } else {
            enter_digit(u, key);
        }
        return 0;
    case UI_HOME:
        if (key == 'A') {
            u->sos_sel = 2;
            go(u, UI_SOS);
        } else if (key == 'B') {
            go(u, UI_RADAR);
        } else if (key == 'C') {
            go(u, UI_CHECKIN);
        } else if (key == 'D') {
            go(u, UI_STATUS);
        } else if (key == '#') {
            lock_now(u);
        }
        return 0;
    case UI_SOS:
        if (key >= '1' && key <= '6') {
            u->sos_sel = (uint8_t)(key - '0');
            u->dirty = 1;
        } else if (key == '#') {
            u->st.help_valid = 0;
            act(a, AFET_UI_SEND_HELP, u->sos_sel);
            buzz(u, now, 150);
            go(u, UI_SOS_STATE);
            return 1;
        } else if (key == '*') {
            if (u->locked_sos) {
                lock_now(u);
            } else {
                go(u, UI_HOME);
            }
        }
        return 0;
    case UI_SOS_STATE:
        if (u->locked_sos) {
            lock_now(u);
        } else {
            go(u, UI_HOME);
        }
        return 0;
    case UI_CHECKIN:
        if (key == '#') {
            u->last_checkin_ms = now;
            u->missed_sent = 0;
            act(a, AFET_UI_CHECKIN, u->duress_session ? AFET_HELP_CODE_SILENT : AFET_HELP_CODE_CHECKIN);
            buzz(u, now, 80);
            go(u, UI_HOME);
            return 1;
        }
        if (key == '*') {
            go(u, UI_HOME);
        }
        return 0;
    case UI_RADAR:
    case UI_STATUS:
        go(u, UI_HOME);
        return 0;
    default:
        return 0;
    }
}

int afet_ui_tick(afet_ui_t *u, uint32_t now, afet_ui_action_t *a)
{
    int ret = 0;
    a->kind = AFET_UI_NONE;
    a->help_code = 0;
    if (u->buzz_off_ms && (int32_t)(now - u->buzz_off_ms) >= 0) {
        u->buzz_off_ms = 0;
        if (u->gfx.buzz) {
            u->gfx.buzz(u->gfx.ctx, 0);
        }
    }
    if (u->cfg.display_only) { /* tuşsuz mod: kilit ve check-in yok, yalnız sayfa döndürme ve yenileme */
        uint8_t page = (uint8_t)((now / KIOSK_PAGE_MS) % KIOSK_PAGES);
        if (page != u->kiosk_page) {
            u->kiosk_page = page;
            u->drawn_screen = 255; /* bir sonraki çizimde ekran silinir */
            u->dirty = 1;
        }
        if (u->dirty || now - u->last_draw_ms >= REFRESH_MS) {
            if (u->drawn_screen != u->screen) {
                clear_screen(u);
                u->drawn_screen = u->screen;
            }
            draw(u, now);
            u->dirty = 0;
            u->last_draw_ms = now;
        }
        return 0;
    }
    int setup = u->screen <= UI_SETUP_DURESS2;
    if (!setup && u->screen != UI_LOCK && u->cfg.autolock_ms && now - u->last_key_ms >= u->cfg.autolock_ms) {
        lock_now(u);
    }
    if (!setup && u->cfg.checkin_period_s) {
        uint32_t rem = checkin_remaining_s(u, now);
        if (rem == 0) {
            act(a, AFET_UI_MISSED_CHECKIN, AFET_HELP_CODE_MISSED);
            u->last_checkin_ms = now; /* süre yeniden başlar; kaçırılan her dönem için bir uyarı gider */
            buzz(u, now, 1000);
            ret = 1;
        } else if (rem * CHECKIN_WARN_FRACTION <= u->cfg.checkin_period_s && now - u->last_warn_ms >= 5000u) {
            u->last_warn_ms = now;
            buzz(u, now, 200);
        }
    }
    int periodic = u->screen == UI_HOME || u->screen == UI_LOCK || u->screen == UI_RADAR || u->screen == UI_STATUS ||
                   u->screen == UI_SOS_STATE;
    if (u->dirty || (periodic && now - u->last_draw_ms >= REFRESH_MS)) {
        if (u->drawn_screen != u->screen) {
            clear_screen(u);
            u->drawn_screen = u->screen;
        }
        draw(u, now);
        u->dirty = 0;
        u->last_draw_ms = now;
    }
    return ret;
}
