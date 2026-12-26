"""Arayüz (ui.c): kurulum, kilit, zorlama PIN'i, SOS, check-in, otomatik kilit; sahte çizim arayüzü ile."""
import ctypes as C
import os

from conftest import HERE
from test_sensors import build
from test_pin import Flash, Pin, Store, lib as pin_lib

CORE = os.path.join(HERE, "..", "core")
u8, u32, i32 = C.c_uint8, C.c_uint32, C.c_int32
NONE, SEND_HELP, SILENT, CHECKIN, MISSED = range(5)
(SETUP_PIN, SETUP_PIN2, SETUP_DURESS, SETUP_DURESS2, LOCK, HOME, SOS, SOS_STATE, RADAR, CHECKIN_S, STATUS, KIOSK) = range(12)

FILL = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint16)
TEXT = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_int, C.c_int, C.c_char_p, C.c_uint16, C.c_uint16, C.c_int)
LINE = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint16)
CIRC = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_uint16)
BUZZ = C.CFUNCTYPE(None, C.c_void_p, C.c_int)
RAND = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(u8), C.c_size_t)


class Gfx(C.Structure):
    _fields_ = [("fill", FILL), ("text", TEXT), ("line", LINE), ("circle", CIRC), ("buzz", BUZZ), ("ctx", C.c_void_p)]


class Cfg(C.Structure):
    _fields_ = [("autolock_ms", u32), ("checkin_period_s", u32), ("rand_bytes", RAND), ("rand_ctx", C.c_void_p),
                ("rssi_1m", C.c_float), ("n", C.c_float), ("display_only", u8)]


class St(C.Structure):
    _fields_ = [("node_id", u8), ("route_ok", u8), ("next_hop", u8), ("gps_valid", u8), ("sats", u8),
                ("lat", i32), ("lon", i32), ("has_gw", u8), ("gw_lat", i32), ("gw_lon", i32), ("neigh_n", u8),
                ("neigh_id", u8 * 8), ("neigh_rssi", C.c_int8 * 8), ("help_valid", u8), ("help_state", u8),
                ("ack_valid", u8), ("ack_age_s", u32), ("acked_total", u32), ("power_valid", u8), ("bus_mv", C.c_uint16),
                ("cur_ma", C.c_int16), ("uptime_s", u32)]


class Act(C.Structure):
    _fields_ = [("kind", u8), ("code", u8)]


_LIB = []


def lib():
    if not _LIB:
        d = build("ui", *[os.path.join(CORE, f) for f in ("ui.c", "pin.c", "aes128.c", "radar.c")])
        d.afet_ui_init.argtypes = [C.c_void_p, C.POINTER(Gfx), C.POINTER(Cfg), C.POINTER(Pin), u32]
        d.afet_ui_set_status.argtypes = [C.c_void_p, C.POINTER(St)]
        d.afet_ui_key.argtypes = [C.c_void_p, C.c_char, u32, C.POINTER(Act)]
        d.afet_ui_tick.argtypes = [C.c_void_p, u32, C.POINTER(Act)]
        d.afet_ui_screen.argtypes = [C.c_void_p]
        _LIB.append(d)
    return _LIB[0]


class Rig:
    def __init__(self, flash=None, autolock=0, period=0, now=0, display_only=0):
        self.texts, self.buzz = [], []
        self.gfx = Gfx(FILL(lambda *a: None),
                       TEXT(lambda c, x, y, s, fg, bg, sc: self.texts.append(s.decode()) or 0),
                       LINE(lambda *a: None), CIRC(lambda *a: None), BUZZ(lambda c, on: self.buzz.append(on)), None)
        self.rand = RAND(lambda c, out, n: [out.__setitem__(i, 10 + i) for i in range(n)])
        self.cfg = Cfg(autolock, period, self.rand, None, -30.0, 2.7, display_only)
        self.flash = flash or Flash()
        self.pin, self.store = Pin(), self.flash.store()
        pin_lib().afet_pin_init(C.byref(self.pin), C.byref(self.store), now)
        self.ui = C.create_string_buffer(2048)
        self.now = now
        lib().afet_ui_init(self.ui, C.byref(self.gfx), C.byref(self.cfg), C.byref(self.pin), now)

    def key(self, ch, dt=100):
        self.now += dt
        a = Act()
        r = lib().afet_ui_key(self.ui, ch.encode(), self.now, C.byref(a))
        return (a.kind, a.code) if r else None

    def keys(self, s):
        out = [self.key(c) for c in s]
        return [o for o in out if o]

    def tick(self, dt=0):
        self.now += dt
        a = Act()
        r = lib().afet_ui_tick(self.ui, self.now, C.byref(a))
        return (a.kind, a.code) if r else None

    def screen(self):
        return lib().afet_ui_screen(self.ui)

    def screen_text(self):
        self.texts.clear()
        self.tick(5000)
        return " | ".join(self.texts)


def provisioned(**kw):
    r = Rig(**kw)
    assert r.screen() == SETUP_PIN
    r.keys("1234#1234#9876#9876#")
    assert r.screen() == HOME
    return r


def test_first_boot_goes_to_setup_and_stores_hashes():
    r = Rig()
    assert r.screen() == SETUP_PIN
    r.keys("1234#")
    assert r.screen() == SETUP_PIN2
    r.keys("1234#")
    assert r.screen() == SETUP_DURESS
    r.keys("9876#9876#")
    assert r.screen() == HOME
    assert r.flash.rec is not None and b"1234" not in r.flash.rec and b"9876" not in r.flash.rec
    r2 = Rig(flash=r.flash)  # yeniden açılış: kilit ekranı
    assert r2.screen() == LOCK


def test_setup_rejects_mismatch_short_and_same_duress():
    r = Rig()
    r.keys("12#")
    assert r.screen() == SETUP_PIN
    r.keys("1234#5555#")
    assert r.screen() == SETUP_PIN and "uyusmadi" in r.screen_text()
    r.keys("1234#1234#")
    assert r.screen() == SETUP_DURESS
    r.keys("1234#")  # normal PIN ile aynı olamaz
    assert r.screen() == SETUP_DURESS and r.flash.saves == 0
    r.keys("7777#7778#")  # eşleşmiyor
    assert r.screen() == SETUP_DURESS
    r.keys("7777#7777#")
    assert r.screen() == HOME and r.flash.saves == 1


def test_backspace_and_max_length():
    r = Rig()
    r.keys("12*3")  # 1,3 -> "13"
    r.keys("45678912345")  # en fazla 8 hane
    r.keys("#")
    assert r.screen() == SETUP_PIN2


def test_unlock_normal_and_wrong_pin():
    r = provisioned()
    assert r.key("#") is None and r.screen() == LOCK
    assert r.keys("1111#") == [] and r.screen() == LOCK and "Yanlis" in r.screen_text()
    assert r.keys("1234#") == [] and r.screen() == HOME


def test_duress_pin_unlocks_and_raises_silent_alarm_once():
    r = provisioned()
    r.key("#")
    assert r.keys("9876#") == [(SILENT, 7)]
    assert r.screen() == HOME  # ekran normal görünür
    assert r.keys("C#") == [(CHECKIN, 7)]  # baskı altında check-in da sessiz alarm kodu taşır
    r.key("#")
    assert r.keys("1234#C#") == [(CHECKIN, 8)]  # normal oturum: gerçek check-in


def test_lockout_message_after_many_failures():
    r = provisioned()
    r.key("#")
    for _ in range(5):
        r.keys("1111#")
    assert r.keys("1111#") == []
    assert "Bekleyin" in r.screen_text()
    assert r.keys("1234#") == [] and r.screen() == LOCK  # bekleme sırasında doğru PIN de kabul edilmez


def test_sos_from_lock_screen_needs_no_pin():
    r = provisioned()
    r.key("#")
    assert r.key("A") is None and r.screen() == SOS
    assert r.keys("4#") == [(SEND_HELP, 4)]
    assert r.screen() == SOS_STATE
    r.key("1")
    assert r.screen() == LOCK  # kilitli başlatıldıysa tekrar kilide döner, ana menüye girilmez


def test_sos_from_home_default_and_codes():
    r = provisioned()
    r.key("A")
    assert r.keys("#") == [(SEND_HELP, 2)]  # varsayılan: yardım lazım
    r.key("x")
    assert r.screen() == HOME
    for k in "123456":
        r.key("A")
        assert r.keys(k + "#") == [(SEND_HELP, int(k))]
        r.key("x")
    r.key("A")
    r.key("*")
    assert r.screen() == HOME


def test_checkin_requires_pin_from_lock():
    r = provisioned()
    r.key("#")
    r.key("C")
    assert r.screen() == LOCK and "Check-in" in r.screen_text()
    assert r.keys("1234#") == [] and r.screen() == CHECKIN_S
    assert r.key("#") == (CHECKIN, 8) and r.screen() == HOME


def test_autolock_after_inactivity():
    r = provisioned(autolock=10000)
    assert r.tick(5000) is None and r.screen() == HOME
    r.tick(6000)
    assert r.screen() == LOCK
    r.keys("1234#")
    r.key("B")
    assert r.screen() == RADAR


def test_navigation_between_screens():
    r = provisioned()
    for k, s in (("B", RADAR), ("D", STATUS)):
        r.key(k)
        assert r.screen() == s
        r.key("5")
        assert r.screen() == HOME


def test_missed_checkin_alarm_and_reset():
    r = provisioned(period=60)
    assert r.tick(30_000) is None
    got = r.tick(31_000)
    assert got == (MISSED, 9)
    assert r.tick(1000) is None  # süre yeniden başladı
    r.key("C")
    assert r.key("#") == (CHECKIN, 8)
    assert r.tick(59_000) is None
    assert r.tick(2000) == (MISSED, 9)


def test_buzzer_turns_off():
    r = provisioned(period=60)
    r.key("A")
    r.key("#")
    assert 1 in r.buzz
    r.tick(500)
    assert r.buzz[-1] == 0


def test_status_and_radar_render_without_crash():
    r = provisioned()
    st = St(node_id=5, route_ok=1, next_hop=1, gps_valid=1, sats=7, lat=39_900_000, lon=32_800_000, has_gw=1,
            gw_lat=39_901_000, gw_lon=32_801_000, neigh_n=3)
    for i, (nid, rssi) in enumerate(((2, -60), (3, -85), (4, -110))):
        st.neigh_id[i], st.neigh_rssi[i] = nid, rssi
    lib().afet_ui_set_status(r.ui, C.byref(st))
    r.key("B")
    t = r.screen_text()
    assert "GW" in t and "KB" not in t
    r.key("5")
    r.key("D")
    assert "5" in r.screen_text()


# ---- tuşsuz mod (cfg.display_only): TFT var, tuş takımı yok ----
def kiosk(**st):
    r = Rig(display_only=1)
    status = St(node_id=4, **st)
    lib().afet_ui_set_status(r.ui, C.byref(status))
    return r


def test_display_only_skips_pin_setup_and_ignores_keys():
    r = kiosk(route_ok=1, next_hop=2)
    assert r.screen() == KIOSK and r.flash.saves == 0
    assert r.keys("1234#A9") == []          # tuş yok sayılır: ne PIN, ne SOS
    assert r.screen() == KIOSK
    for _ in range(40):                      # saatlerce de kilitlenmez
        r.tick(60_000)
    assert r.screen() == KIOSK


def test_display_only_never_emits_actions_even_with_checkin_configured():
    r = Rig(display_only=1, period=60)
    for _ in range(30):
        assert r.tick(10_000) is None


def test_display_only_pages_rotate_status_neighbours_radar():
    r = kiosk(route_ok=1, next_hop=2, gps_valid=1, sats=7, neigh_n=2, ack_valid=1, ack_age_s=12, acked_total=34,
              power_valid=1, bus_mv=5040, cur_ma=120, uptime_s=3725)
    r.neigh = None
    page0 = r.screen_text()                  # now = 5000 -> sayfa 0
    assert "Yol: VAR (sekme 2)" in page0 and "GPS: 7 uydu" in page0 and "Komsu: 2" in page0
    assert "ACK: 12 sn once (34)" in page0 and "Guc: 5.04 V 120 mA" in page0 and "Calisma: 1:02:05" in page0
    r.texts.clear()
    r.tick(6000)                             # now = 11000 -> sayfa 1
    assert "KOMSULAR" in " | ".join(r.texts)
    r.texts.clear()
    r.tick(6000)                             # now = 17000 -> sayfa 2 (radar)
    assert "RADAR" in " | ".join(r.texts)


def test_display_only_shows_no_route_and_no_ack_clearly():
    r = kiosk(route_ok=0)
    t = r.screen_text()
    assert "Yol: YOK" in t and "ACK: henuz yok" in t and "GPS: konum yok" in t and "Guc: olculmuyor" in t
