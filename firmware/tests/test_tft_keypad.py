"""TFT (ILI9341) sürücüsü, yazı tipi, tuş takımı ve radar hesapları bilgisayarda sahte donanımla sınanır."""
import ctypes as C
import math
import os

from conftest import HERE
from test_sensors import build

ROOT = os.path.join(HERE, "..")
u8, u32 = C.c_uint8, C.c_uint32
CMD = C.CFUNCTYPE(None, C.c_void_p, u8)
DATA = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(u8), C.c_size_t)
RESET = C.CFUNCTYPE(None, C.c_void_p, C.c_int)
DELAY = C.CFUNCTYPE(None, C.c_void_p, u32)
W, H = 320, 240


class Hal(C.Structure):
    _fields_ = [("cmd", CMD), ("data", DATA), ("reset", RESET), ("delay_ms", DELAY), ("ctx", C.c_void_p)]


class Tft(C.Structure):
    _fields_ = [("hal", Hal)]


class Panel:
    """ILI9341'in komut/veri akışını çözüp 320x240 bellek görüntüsü tutar."""

    def __init__(self):
        self.fb = [[0] * W for _ in range(H)]
        self.log = []  # (komut, [veri...])
        self.win = [0, 0, W - 1, H - 1]
        self.cx = self.cy = 0
        self.cur = None
        self.half = None
        self.resets = []
        self._cb = (CMD(self.cmd), DATA(self.data), RESET(lambda _c, lv: self.resets.append(lv)), DELAY(lambda *_: None))

    def hal(self):
        return Hal(*self._cb, None)

    def cmd(self, _ctx, c):
        self.cur = c
        self.log.append((c, []))
        if c == 0x2C:
            self.cx, self.cy = self.win[0], self.win[1]
            self.half = None

    def data(self, _ctx, buf, n):
        b = bytes(buf[i] for i in range(n))
        self.log[-1][1].extend(b)
        if self.cur == 0x2A:
            d = self.log[-1][1]
            if len(d) >= 4:
                self.win[0], self.win[2] = (d[0] << 8) | d[1], (d[2] << 8) | d[3]
        elif self.cur == 0x2B:
            d = self.log[-1][1]
            if len(d) >= 4:
                self.win[1], self.win[3] = (d[0] << 8) | d[1], (d[2] << 8) | d[3]
        elif self.cur == 0x2C:
            for v in b:
                if self.half is None:
                    self.half = v
                    continue
                color = (self.half << 8) | v
                self.half = None
                if self.cy <= self.win[3]:
                    self.fb[self.cy][self.cx] = color
                self.cx += 1
                if self.cx > self.win[2]:
                    self.cx = self.win[0]
                    self.cy += 1


_LIB = []


def tft_lib():
    if _LIB:
        return _LIB[0]
    d = build("tft", os.path.join(ROOT, "drivers", "ili9341", "ili9341.c"), os.path.join(ROOT, "drivers", "ili9341", "font5x7.c"))
    d.ili9341_init.argtypes = [C.POINTER(Tft), C.POINTER(Hal)]
    d.ili9341_fill_rect.argtypes = [C.POINTER(Tft), C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint16]
    d.ili9341_pixel.argtypes = [C.POINTER(Tft), C.c_int, C.c_int, C.c_uint16]
    d.ili9341_line.argtypes = [C.POINTER(Tft), C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint16]
    d.ili9341_circle.argtypes = [C.POINTER(Tft), C.c_int, C.c_int, C.c_int, C.c_uint16]
    d.ili9341_text.argtypes = [C.POINTER(Tft), C.c_int, C.c_int, C.c_char_p, C.c_uint16, C.c_uint16, C.c_int]
    d.ili9341_text.restype = C.c_int
    _LIB.append(d)
    return d


def new_tft():
    p = Panel()
    t, h = Tft(), p.hal()
    tft_lib().ili9341_init(C.byref(t), C.byref(h))
    p.t, p.h = t, h  # geri çağrıların yaşaması için tut
    return p


def test_init_sequence_and_clear():
    p = new_tft()
    cmds = [c for c, _ in p.log]
    assert cmds[0] == 0x01 and 0x11 in cmds and 0x29 in cmds and cmds.index(0x11) < cmds.index(0x29)
    assert dict((c, d) for c, d in p.log)[0x3A] == [0x55]  # 16 bit renk
    assert dict((c, d) for c, d in p.log)[0x36] == [0x28]  # yatay yön
    assert p.resets == [1, 0, 1]
    assert all(v == 0 for row in p.fb for v in row)


def test_fill_rect_sets_window_and_pixels():
    p = new_tft()
    tft_lib().ili9341_fill_rect(C.byref(p.t), 10, 20, 30, 5, 0xF800)
    assert p.win == [10, 20, 39, 24]
    assert all(p.fb[y][x] == 0xF800 for y in range(20, 25) for x in range(10, 40))
    assert p.fb[19][10] == 0 and p.fb[20][40] == 0 and p.fb[25][10] == 0


def test_fill_rect_clipped_to_screen():
    p = new_tft()
    tft_lib().ili9341_fill_rect(C.byref(p.t), -5, 230, 400, 50, 0x07E0)
    assert p.win == [0, 230, W - 1, H - 1]
    assert p.fb[239][319] == 0x07E0 and p.fb[229][0] == 0
    n_before = len(p.log)
    tft_lib().ili9341_fill_rect(C.byref(p.t), 400, 10, 5, 5, 1)  # tamamen dışarıda: hiçbir şey gönderilmez
    assert len(p.log) == n_before


def ascii_glyph(p, x, y, w=5, h=7, on=0xFFFF):
    return ["".join("#" if p.fb[y + r][x + c] == on else "." for c in range(w)) for r in range(h)]


def test_text_glyphs_render_exactly():
    p = new_tft()
    width = tft_lib().ili9341_text(C.byref(p.t), 2, 3, b"AI", 0xFFFF, 0x0000, 1)
    assert width == 12
    assert ascii_glyph(p, 2, 3) == [".###.", "#...#", "#...#", "#...#", "#####", "#...#", "#...#"]  # A
    assert ascii_glyph(p, 8, 3) == [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."]  # I
    assert [p.fb[3 + r][2 + 5] for r in range(8)] == [0] * 8  # karakterler arası boşluk sütunu arka plan
    assert [p.fb[3 + 7][2 + c] for c in range(6)] == [0] * 6  # alt boşluk satırı


def test_text_scale_and_background():
    p = new_tft()
    w = tft_lib().ili9341_text(C.byref(p.t), 0, 0, b"-", 0xFFFF, 0x1234, 2)
    assert w == 12
    # '-' glifi 4. satırda (indeks 3) yatay çizgi: ölçek 2 -> y=6,7 ; x=0..9
    assert all(p.fb[6][x] == 0xFFFF and p.fb[7][x] == 0xFFFF for x in range(10))
    assert p.fb[0][0] == 0x1234 and p.fb[5][3] == 0x1234 and p.fb[6][10] == 0x1234  # arka plan dolgusu


def test_non_ascii_becomes_question_mark():
    p, q = new_tft(), new_tft()
    tft_lib().ili9341_text(C.byref(p.t), 0, 0, "ğ".encode("utf-8")[:1], 0xFFFF, 0, 1)  # tek yüksek bayt
    tft_lib().ili9341_text(C.byref(q.t), 0, 0, b"?", 0xFFFF, 0, 1)
    assert [r[:6] for r in p.fb[:8]] == [r[:6] for r in q.fb[:8]]


def test_line_and_circle():
    p = new_tft()
    tft_lib().ili9341_line(C.byref(p.t), 10, 10, 50, 10, 0xFFFF)
    assert all(p.fb[10][x] == 0xFFFF for x in range(10, 51))
    tft_lib().ili9341_line(C.byref(p.t), 0, 0, 20, 20, 0x001F)
    assert all(p.fb[i][i] == 0x001F for i in range(21))
    tft_lib().ili9341_circle(C.byref(p.t), 100, 100, 30, 0xFFE0)
    assert p.fb[100][130] == 0xFFE0 and p.fb[70][100] == 0xFFE0 and p.fb[100][100] == 0
    assert all(abs(math.hypot(x - 100, y - 100) - 30) < 1.0 for y in range(H) for x in range(W) if p.fb[y][x] == 0xFFE0 and 60 < x < 140 and 60 < y < 140)


def test_text_clipped_at_edges_does_not_crash():
    p = new_tft()
    tft_lib().ili9341_text(C.byref(p.t), 315, 235, b"AB", 0xFFFF, 0, 2)
    tft_lib().ili9341_text(C.byref(p.t), -8, -4, b"AB", 0xFFFF, 0, 3)


# ---------------- tuş takımı ----------------
SELECT = C.CFUNCTYPE(None, C.c_void_p, C.c_int)
READ = C.CFUNCTYPE(u8, C.c_void_p)


class KHal(C.Structure):
    _fields_ = [("select_row", SELECT), ("read_cols", READ), ("ctx", C.c_void_p)]


class Keypad(C.Structure):
    _fields_ = [("hal", KHal), ("raw", C.c_uint16), ("candidate", C.c_uint16), ("stable_n", u8), ("stable", C.c_uint16)]


class Matrix:
    def __init__(self):
        self.down = set()  # (satır, sütun)
        self.row = -1
        self._s, self._r = SELECT(self.sel), READ(self.read)

    def sel(self, _c, r):
        self.row = r

    def read(self, _c):
        return sum(1 << c for (r, c) in self.down if r == self.row) if self.row >= 0 else 0

    def hal(self):
        return KHal(self._s, self._r, None)


_KLIB = []


def key_lib():
    if _KLIB:
        return _KLIB[0]
    d = build("keypad", os.path.join(ROOT, "drivers", "keypad", "keypad.c"))
    d.keypad_init.argtypes = [C.POINTER(Keypad), C.POINTER(KHal)]
    d.keypad_scan.argtypes = [C.POINTER(Keypad)]
    d.keypad_scan.restype = C.c_char
    d.keypad_pressed_count.argtypes = [C.POINTER(Keypad)]
    _KLIB.append(d)
    return d


def new_keypad():
    m, k = Matrix(), Keypad()
    h = m.hal()
    key_lib().keypad_init(C.byref(k), C.byref(h))
    return m, k, h


def scan(k, n=1):
    out = [key_lib().keypad_scan(C.byref(k)) for _ in range(n)]
    return [c for c in out if c != b"\x00"]


def test_every_key_maps_to_layout():
    layout = ["123A", "456B", "789C", "*0#D"]
    for r in range(4):
        for c in range(4):
            m, k, _h = new_keypad()
            m.down = {(r, c)}
            assert scan(k, 6) == [layout[r][c].encode()]
            m.down = set()
            assert scan(k, 6) == []


def test_debounce_ignores_short_glitch_and_reports_once():
    m, k, _h = new_keypad()
    m.down = {(0, 0)}
    assert scan(k, 2) == []  # 2 tarama: henüz kararlı değil
    m.down = set()
    assert scan(k, 5) == []  # kısa parazit tuş sayılmaz
    m.down = {(1, 1)}
    assert scan(k, 10) == [b"5"]  # uzun basış tek olay
    assert key_lib().keypad_pressed_count(C.byref(k)) == 1


def test_two_keys_and_ghosting():
    m, k, _h = new_keypad()
    m.down = {(0, 0), (0, 1)}
    got = scan(k, 6)
    assert len(got) == 1  # ikisi birden basıldı: ilk kararlı olayda tek karakter döner
    m, k, _h = new_keypad()
    m.down = {(0, 0), (0, 1), (1, 0)}  # üç tuş: hayalet olabilir, yok sayılır
    assert scan(k, 6) == []


# ---------------- radar hesapları ----------------
_RLIB = []


def radar_lib():
    if _RLIB:
        return _RLIB[0]
    d = build("radar", os.path.join(ROOT, "core", "radar.c"))
    d.afet_radar_dist_from_rssi.argtypes = [C.c_float] * 3
    d.afet_radar_dist_from_rssi.restype = C.c_float
    d.afet_radar_geo.argtypes = [C.c_int32] * 4 + [C.POINTER(C.c_float)] * 2
    d.afet_radar_radius_px.argtypes = [C.c_float, C.c_float, C.c_int]
    d.afet_radar_compass8.argtypes = [C.c_float]
    d.afet_radar_compass8.restype = C.c_char_p
    _RLIB.append(d)
    return d


def test_rssi_distance_model():
    f = radar_lib().afet_radar_dist_from_rssi
    assert abs(f(-30, -30, 2.7) - 1.0) < 1e-3  # 1 m referansında 1 m
    assert abs(f(-57, -30, 2.7) - 10.0) < 0.05  # 27 dB zayıflama = 10 m (n = 2,7)
    assert f(-90, -30, 2.7) > f(-70, -30, 2.7) > f(-50, -30, 2.7)  # zayıf sinyal = daha uzak
    assert f(-300, -30, 2.7) <= 1e5 + 1  # saçma değerler sınırlanır
    assert f(-60, -30, 0.1) == f(-60, -30, 1.0)  # n alt sınırı


def geo(a, b):
    d, br = C.c_float(), C.c_float()
    radar_lib().afet_radar_geo(a[0], a[1], b[0], b[1], C.byref(d), C.byref(br))
    return d.value, br.value


def test_geo_distance_and_bearing():
    here = (39_900_000, 32_800_000)
    d, b = geo(here, (39_901_000, 32_800_000))  # 0,001 derece kuzey = 111,2 m
    assert abs(d - 111.2) < 1.0 and (b < 1.0 or b > 359.0)
    d, b = geo(here, (39_900_000, 32_801_000))  # doğu: 0,001 derece boylam, enlem 39,9 -> 85,4 m
    assert abs(d - 85.4) < 1.0 and abs(b - 90.0) < 0.5
    d, b = geo(here, (39_899_000, 32_799_000))  # güneybatı
    assert abs(b - 218.0) < 2.0 and abs(d - 140.2) < 1.5
    assert geo(here, here)[0] < 0.01


def test_radius_and_compass():
    r = radar_lib().afet_radar_radius_px
    assert r(0.5, 1000, 100) == 0 and r(5000, 1000, 100) == 100 and r(1000, 1000, 100) == 100
    assert r(10, 1000, 100) == 33 and r(100, 1000, 100) == 67  # logaritmik
    names = [radar_lib().afet_radar_compass8(a) for a in (0, 44, 90, 135, 180, 225, 270, 315, 359)]
    assert names == [b"K", b"KD", b"D", b"GD", b"G", b"GB", b"B", b"KB", b"K"]
