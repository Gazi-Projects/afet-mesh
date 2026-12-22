"""GPS süzgeci (kalite kapısı, sıçrama kapısı, hareketsizken ortalama, tutma süresi)."""
import ctypes as C
import math
import os
import random

import pytest

from conftest import HERE
from test_sensors import Fix, build

GPS = os.path.join(HERE, "..", "drivers", "gps")
LAT0, LON0 = 40_000_000, 32_000_000  # 40,0 / 32,0 derece
M_PER_UDEG = 0.111195


class Cfg(C.Structure):
    _fields_ = [("max_hdop_x10", C.c_uint16), ("min_sats", C.c_uint8), ("max_speed_dmps", C.c_uint16),
                ("slack_m", C.c_uint16), ("relock_after", C.c_uint8), ("avg_window", C.c_uint8), ("hold_ms", C.c_uint32)]


class Filt(C.Structure):
    _fields_ = [("cfg", Cfg), ("have", C.c_uint8), ("lat_udeg", C.c_int32), ("lon_udeg", C.c_int32), ("sats", C.c_uint8),
                ("hdop_x10", C.c_uint16), ("avg_n", C.c_uint8), ("jump_rejects", C.c_uint8), ("last_ok_ms", C.c_uint32),
                ("rej_quality", C.c_uint32), ("rej_jump", C.c_uint32), ("accepted", C.c_uint32)]


_LIB = []


def lib():
    if _LIB:
        return _LIB[0]
    d = build("gps_filter", os.path.join(GPS, "gps_filter.c"))
    d.gpsf_default_cfg.argtypes = [C.POINTER(Cfg)]
    d.gpsf_init.argtypes = [C.POINTER(Filt), C.POINTER(Cfg)]
    d.gpsf_update.argtypes = [C.POINTER(Filt), C.POINTER(Fix), C.c_int, C.c_uint32]
    d.gpsf_update.restype = C.c_int
    d.gpsf_valid.argtypes = [C.POINTER(Filt), C.c_uint32]
    d.gpsf_valid.restype = C.c_int
    _LIB.append(d)
    return d


def make():
    d = lib()
    cfg = Cfg()
    d.gpsf_default_cfg(C.byref(cfg))
    f = Filt()
    d.gpsf_init(C.byref(f), C.byref(cfg))
    return d, f


def fix(lat=LAT0, lon=LON0, sats=8, hdop=10, valid=1):
    return Fix(valid=valid, lat_udeg=lat, lon_udeg=lon, sats=sats, hdop_x10=hdop)


def update(d, f, x, still, t):
    return d.gpsf_update(C.byref(f), C.byref(x), still, t)


def metres_north(m):
    return int(m / M_PER_UDEG)


def test_quality_gate():
    d, f = make()
    assert update(d, f, fix(hdop=26), 0, 1000) == -1  # HDOP 2,6 > 2,5
    assert update(d, f, fix(sats=4), 0, 2000) == -1
    assert not d.gpsf_valid(C.byref(f), 2000)
    assert update(d, f, fix(hdop=25, sats=5), 0, 3000) == 1  # sınır değerleri kabul
    assert d.gpsf_valid(C.byref(f), 3000) and f.rej_quality == 2


def test_invalid_fix_ignored():
    d, f = make()
    assert update(d, f, fix(valid=0), 0, 1000) == 0
    assert f.rej_quality == 0 and not f.have


def test_jump_rejected_then_relocks():
    d, f = make()
    update(d, f, fix(), 0, 1000)
    far = fix(lat=LAT0 + metres_north(500))  # 1 sn'de 500 m: imkânsız
    for i in range(4):
        assert update(d, f, far, 0, 2000 + i * 1000) == -2
    assert f.lat_udeg == LAT0  # eski konum korunuyor
    assert update(d, f, far, 0, 6000) == 1  # 5. ret sonrası yeniden kilit
    assert abs(f.lat_udeg - (LAT0 + metres_north(500))) < 5


def test_plausible_move_accepted():
    d, f = make()
    update(d, f, fix(), 0, 1000)
    # 10 sn'de 60 m (6 m/sn, koşu hızı): kabul
    assert update(d, f, fix(lat=LAT0 + metres_north(60)), 0, 11000) == 1


def test_moving_uses_latest_fix_no_averaging():
    d, f = make()
    update(d, f, fix(lat=LAT0), 0, 1000)
    update(d, f, fix(lat=LAT0 + metres_north(5)), 0, 2000)
    assert f.avg_n == 1 and abs(f.lat_udeg - (LAT0 + metres_north(5))) <= 1


def test_stationary_averaging_reduces_error():
    rnd = random.Random(7)
    d, f = make()
    raw_err, filt_err = [], []
    for i in range(120):
        n_m, e_m = rnd.gauss(0, 5), rnd.gauss(0, 5)  # sabit noktada 5 m'lik GPS gürültüsü
        lat = LAT0 + int(n_m / M_PER_UDEG)
        lon = LON0 + int(e_m / (M_PER_UDEG * math.cos(math.radians(40))))
        update(d, f, fix(lat=lat, lon=lon), 1, 1000 + i * 1000)
        if i >= 20:  # pencere dolduktan sonra
            raw_err.append(math.hypot(n_m, e_m))
            fn = (f.lat_udeg - LAT0) * M_PER_UDEG
            fe = (f.lon_udeg - LON0) * M_PER_UDEG * math.cos(math.radians(40))
            filt_err.append(math.hypot(fn, fe))
    rms = lambda v: math.sqrt(sum(x * x for x in v) / len(v))
    assert rms(filt_err) < 0.5 * rms(raw_err)


def test_hold_then_expire():
    d, f = make()
    update(d, f, fix(), 0, 1000)
    assert update(d, f, fix(hdop=90), 0, 60_000) == -1  # kalite kötü ama son iyi konum tutuluyor
    assert d.gpsf_valid(C.byref(f), 60_000)
    assert d.gpsf_valid(C.byref(f), 121_000)
    assert not d.gpsf_valid(C.byref(f), 122_000)


def test_no_unsigned_wrap_after_relock_when_time_passes():
    d, f = make()
    update(d, f, fix(), 0, 1000)
    # 3 dk sonra konum 400 m uzakta: tutma süresi dolmuş, sıçrama kapısı uygulanmaz, kabul
    assert update(d, f, fix(lat=LAT0 + metres_north(400)), 0, 181_000) == 1
