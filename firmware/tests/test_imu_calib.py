"""IMU kendiliğinden kalibrasyonu: jiroskop ofseti ve ivme ölçeği."""
import ctypes as C
import os
import random

from conftest import HERE
from test_sensors import build

MPU = os.path.join(HERE, "..", "drivers", "mpu6050")


class Cal(C.Structure):
    _fields_ = [("bias", C.c_int32 * 3), ("n", C.c_uint16), ("has_bias", C.c_uint8), ("scale_q15", C.c_int32)]


_LIB = []


def lib():
    if _LIB:
        return _LIB[0]
    d = build("imu_calib", os.path.join(MPU, "imu_calib.c"))
    d.imucal_init.argtypes = [C.POINTER(Cal)]
    d.imucal_update.argtypes = [C.POINTER(Cal), C.POINTER(C.c_int16 * 3), C.POINTER(C.c_int32 * 3), C.c_int]
    d.imucal_apply.argtypes = [C.POINTER(Cal), C.POINTER(C.c_int16 * 3), C.POINTER(C.c_int32 * 3),
                               C.POINTER(C.c_int16 * 3), C.POINTER(C.c_int32 * 3)]
    _LIB.append(d)
    return d


def make():
    d = lib()
    c = Cal()
    d.imucal_init(C.byref(c))
    return d, c


def upd(d, c, acc, gyro, still=1):
    a, g = (C.c_int16 * 3)(*acc), (C.c_int32 * 3)(*gyro)
    d.imucal_update(C.byref(c), C.byref(a), C.byref(g), still)


def apply(d, c, acc, gyro):
    a, g = (C.c_int16 * 3)(*acc), (C.c_int32 * 3)(*gyro)
    ao, go = (C.c_int16 * 3)(), (C.c_int32 * 3)()
    d.imucal_apply(C.byref(c), C.byref(a), C.byref(g), C.byref(ao), C.byref(go))
    return list(ao), list(go)


def test_bias_learned_from_noisy_still_samples():
    rnd = random.Random(3)
    d, c = make()
    true = (4200, -7800, 1500)  # tipik ucuz MPU-6050 ofseti, mdps
    for _ in range(80):
        g = [int(t + rnd.gauss(0, 400)) for t in true]
        upd(d, c, (10, -5, 1000), g)
    assert c.has_bias
    for i in range(3):
        assert abs(c.bias[i] - true[i]) < 300
    _, go = apply(d, c, (10, -5, 1000), true)
    assert all(abs(v) < 300 for v in go)  # ofset çıkarılınca hareketsiz okuma ~0


def test_not_learned_while_moving():
    d, c = make()
    for _ in range(50):
        upd(d, c, (10, -5, 1000), (4000, 4000, 4000), still=0)
    assert c.n == 0 and not c.has_bias


def test_rotation_does_not_corrupt_bias():
    d, c = make()
    for _ in range(40):
        upd(d, c, (0, 0, 1000), (3000, 0, 0))
    bias_before = c.bias[0]
    for _ in range(40):
        upd(d, c, (0, 0, 1000), (3000 + 20_000, 0, 0))  # hareketsiz sanılan ama dönen kart (+20 derece/sn)
    assert c.bias[0] == bias_before


def test_huge_first_reading_rejected():
    d, c = make()
    upd(d, c, (0, 0, 1000), (60_000, 0, 0))  # ilk ofset sınırının (25 derece/sn) çok üstünde
    assert c.n == 0


def test_passthrough_before_calibration():
    d, c = make()
    ao, go = apply(d, c, (10, -5, 1000), (4000, -3000, 100))
    assert ao == [10, -5, 1000] and go == [4000, -3000, 100]


def test_accel_scale_normalizes_gravity():
    d, c = make()
    for _ in range(200):
        upd(d, c, (30, -20, 1060), (0, 0, 0))  # |a| = 1,06 g okunuyor: ivme ölçeği %6 yüksek
    ao, _ = apply(d, c, (30, -20, 1060), (0, 0, 0))
    mag = (ao[0] ** 2 + ao[1] ** 2 + ao[2] ** 2) ** 0.5
    assert abs(mag - 1000) < 15


def test_accel_scale_ignores_implausible_magnitude():
    d, c = make()
    for _ in range(50):
        upd(d, c, (0, 0, 3000), (0, 0, 0))  # sarsıntı veya hatalı okuma: 3 g
    assert c.scale_q15 == 32768
