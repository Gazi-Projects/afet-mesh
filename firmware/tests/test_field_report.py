"""Saha raporu paketleme ve hareketsizlik izleyici (C) sınanır."""
import ctypes as C
import os
import struct

from conftest import HERE
from test_sensors import build

CORE = os.path.join(HERE, "..", "core")
FORMAT = ">BhhBBiiBBHHhB"


class Field(C.Structure):
    _fields_ = [("code", C.c_uint8), ("flags", C.c_uint8), ("lat_udeg", C.c_int32), ("lon_udeg", C.c_int32),
                ("sats", C.c_uint8), ("hdop_x10", C.c_uint16), ("still_s", C.c_uint16), ("bus_mv", C.c_uint16),
                ("cur_ma", C.c_int16)]


class Motion(C.Structure):
    _fields_ = [("prev", C.c_int16 * 3), ("have_prev", C.c_uint8), ("last_move_ms", C.c_uint32)]


_LIB = []


def lib():
    # Windows'ta yüklü DLL'in üzerine yazılamaz: bir kez derleyip paylaşırız
    if _LIB:
        return _LIB[0]
    d = build("field_report", os.path.join(CORE, "field_report.c"))
    d.afet_field_pack.argtypes = [C.POINTER(Field), C.c_char_p]
    d.afet_field_pack.restype = C.c_size_t
    d.afet_motion_init.argtypes = [C.POINTER(Motion), C.c_uint32]
    d.afet_motion_update.argtypes = [C.POINTER(Motion), C.POINTER(C.c_int16 * 3), C.POINTER(C.c_int32 * 3), C.c_uint32]
    d.afet_motion_still_s.argtypes = [C.POINTER(Motion), C.c_uint32]
    d.afet_motion_still_s.restype = C.c_uint16
    _LIB.append(d)
    return d


def test_pack_matches_python_layout():
    d = lib()
    f = Field(code=9, flags=7, lat_udeg=-33_123_456, lon_udeg=32_654_321, sats=8, hdop_x10=12, still_s=300,
              bus_mv=5012, cur_ma=-45)
    buf = C.create_string_buffer(32)
    n = d.afet_field_pack(C.byref(f), buf)
    assert n == struct.calcsize(FORMAT) == 24
    assert struct.unpack(FORMAT, buf.raw[:n]) == (4, 0, 0, 255, 9, -33_123_456, 32_654_321, 8, 12, 300, 5012, -45, 7)


def test_hdop_saturates():
    d = lib()
    f = Field(hdop_x10=999)
    buf = C.create_string_buffer(32)
    d.afet_field_pack(C.byref(f), buf)
    assert struct.unpack(FORMAT, buf.raw[:24])[8] == 255


def test_motion_still_and_moving():
    d = lib()
    m = Motion()
    d.afet_motion_init(C.byref(m), 0)
    rest = (C.c_int16 * 3)(10, -5, 1000)
    gyro0 = (C.c_int32 * 3)(500, -800, 300)  # jiroskop ofseti hareket sayılmaz
    for t in range(0, 10000, 200):
        d.afet_motion_update(C.byref(m), C.byref(rest), C.byref(gyro0), t)
    assert d.afet_motion_still_s(C.byref(m), 10000) == 10
    shake = (C.c_int16 * 3)(300, -5, 1000)
    d.afet_motion_update(C.byref(m), C.byref(shake), C.byref(gyro0), 10200)
    assert d.afet_motion_still_s(C.byref(m), 10200) == 0
    d.afet_motion_update(C.byref(m), C.byref(shake), C.byref(gyro0), 15200)
    assert d.afet_motion_still_s(C.byref(m), 15200) == 5
    spin = (C.c_int32 * 3)(0, 40000, 0)
    d.afet_motion_update(C.byref(m), C.byref(shake), C.byref(spin), 16000)
    assert d.afet_motion_still_s(C.byref(m), 16000) == 0


def test_tilt_is_not_motion():
    d = lib()
    m = Motion()
    d.afet_motion_init(C.byref(m), 0)
    gyro = (C.c_int32 * 3)(0, 0, 0)
    # çok yavaş eğim: örnekler arası fark küçük
    for i, t in enumerate(range(0, 6000, 200)):
        a = (C.c_int16 * 3)(i * 20, 0, 1000 - i * 5)
        d.afet_motion_update(C.byref(m), C.byref(a), C.byref(gyro), t)
    assert d.afet_motion_still_s(C.byref(m), 6000) == 6
