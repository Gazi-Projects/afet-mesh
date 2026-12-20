"""GPS (NMEA), MPU-6050 ve INA219 sürücüleri: sahte I2C/UART ile bilgisayarda sınanır."""
import ctypes as C
import os
import subprocess

import pytest

from conftest import BUILD, HERE, PIC, find_gcc

DRV = os.path.join(HERE, "..", "drivers")


def build(name, *sources):
    gcc = find_gcc()
    if not gcc:
        pytest.skip("gcc bulunamadı")
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(BUILD, "lib%s.dll" % name if os.name == "nt" else "lib%s.so" % name)
    incs = []
    for s in sources:
        incs += ["-I", os.path.dirname(s)]
    cmd = [gcc, "-shared", *PIC, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", *incs, "-o", out, *sources]
    env = dict(os.environ)
    env["PATH"] = os.path.dirname(gcc) + os.pathsep + env.get("PATH", "")
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return C.CDLL(out)


# ------------------------------------------------------------------ NMEA
class Fix(C.Structure):
    _fields_ = [("valid", C.c_uint8), ("lat_udeg", C.c_int32), ("lon_udeg", C.c_int32), ("sats", C.c_uint8),
                ("hdop_x10", C.c_uint16), ("alt_dm", C.c_int32), ("utc_s", C.c_uint32)]


class Nmea(C.Structure):
    _fields_ = [("buf", C.c_char * 100), ("len", C.c_size_t), ("overflow", C.c_uint8)]


UPDATED, IGNORED, BAD = 1, 0, -1


def with_checksum(body):
    x = 0
    for ch in body:
        x ^= ord(ch)
    return "$%s*%02X" % (body, x)


GGA = with_checksum("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,")


@pytest.fixture(scope="module")
def nm():
    lib = build("nmea", os.path.join(DRV, "gps", "nmea.c"))
    lib.nmea_checksum_ok.argtypes = [C.c_char_p]
    lib.nmea_parse.argtypes = [C.c_char_p, C.POINTER(Fix)]
    lib.nmea_init.argtypes = [C.POINTER(Nmea)]
    lib.nmea_feed.argtypes = [C.POINTER(Nmea), C.c_char, C.POINTER(Fix)]
    return lib


def test_checksum(nm):
    assert nm.nmea_checksum_ok(GGA.encode()) == 1
    assert nm.nmea_checksum_ok(b"$GPGGA,123519*00") == 0
    assert nm.nmea_checksum_ok(b"GPGGA,1*47") == 0  # '$' yok
    assert nm.nmea_checksum_ok(b"$GPGGA,1") == 0  # '*' yok
    assert nm.nmea_checksum_ok(b"$GPGGA,1*4") == 0  # eksik hex


def test_gga_known_position(nm):
    f = Fix()
    assert nm.nmea_parse(GGA.encode(), C.byref(f)) == UPDATED
    assert f.valid == 1
    assert f.lat_udeg == 48117300  # 48 derece 07.038 dakika
    assert f.lon_udeg == 11516667  # 11 derece 31.000 dakika
    assert (f.sats, f.hdop_x10, f.alt_dm) == (8, 9, 5454)
    assert f.utc_s == 12 * 3600 + 35 * 60 + 19


def test_south_west_negative(nm):
    f = Fix()
    s = with_checksum("GNGGA,000000,3351.500,S,15112.000,W,1,10,1.2,20.0,M,0,M,,")
    assert nm.nmea_parse(s.encode(), C.byref(f)) == UPDATED
    assert f.lat_udeg == -33858333 and f.lon_udeg == -151200000


def test_no_fix_marks_invalid_keeps_position(nm):
    f = Fix()
    nm.nmea_parse(GGA.encode(), C.byref(f))
    s = with_checksum("GPGGA,123520,,,,,0,00,,,M,,M,,")
    assert nm.nmea_parse(s.encode(), C.byref(f)) == UPDATED
    assert f.valid == 0 and f.sats == 0
    assert f.lat_udeg == 48117300  # eski konum silinmez


def test_other_sentence_ignored_and_bad_rejected(nm):
    f = Fix()
    rmc = with_checksum("GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W")
    assert nm.nmea_parse(rmc.encode(), C.byref(f)) == IGNORED
    assert nm.nmea_parse(b"$GPGGA,123519,4807.038,N*00", C.byref(f)) == BAD
    bad = with_checksum("GPGGA,123519,4899.000,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,")  # 99 dakika
    assert nm.nmea_parse(bad.encode(), C.byref(f)) == BAD
    assert f.valid == 0  # bozuk satır fix'i değiştirmez


def test_feed_stream_with_garbage(nm):
    n, f = Nmea(), Fix()
    nm.nmea_init(C.byref(n))
    stream = b"\x00\xffgarbage" + GGA.encode() + b"\r\n" + b"$GPGGA,trunc" + GGA.encode() + b"\r\n"
    results = [nm.nmea_feed(C.byref(n), bytes([b]), C.byref(f)) for b in stream]
    assert results.count(UPDATED) == 2  # kesik satır '$' ile atılır, ikinci tam satır alınır
    assert f.lat_udeg == 48117300


def test_feed_overlong_line_dropped(nm):
    n, f = Nmea(), Fix()
    nm.nmea_init(C.byref(n))
    stream = b"$" + b"A" * 300 + b"\r\n" + GGA.encode() + b"\r\n"
    results = [nm.nmea_feed(C.byref(n), bytes([b]), C.byref(f)) for b in stream]
    assert results.count(UPDATED) == 1 and results.count(BAD) == 0


# ------------------------------------------------------------------ MPU-6050
WRITE = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint8, C.c_uint8, C.POINTER(C.c_uint8), C.c_size_t)
READ = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint8, C.c_uint8, C.POINTER(C.c_uint8), C.c_size_t)


class MpuHal(C.Structure):
    _fields_ = [("write", WRITE), ("read", READ), ("ctx", C.c_void_p)]


class Mpu(C.Structure):
    _fields_ = [("hal", MpuHal), ("addr", C.c_uint8)]


class MpuSample(C.Structure):
    _fields_ = [("ax", C.c_int16), ("ay", C.c_int16), ("az", C.c_int16), ("gx", C.c_int32), ("gy", C.c_int32),
                ("gz", C.c_int32), ("temp", C.c_int16)]


class FakeMpu:
    def __init__(self, who=0x68, fail=False):
        self.regs = {0x75: who}
        self.fail = fail
        self.writes = []
        self.w = WRITE(self._write)
        self.r = READ(self._read)

    def _write(self, ctx, addr, reg, data, n):
        if self.fail or addr != 0x68:
            return -1
        for i in range(n):
            self.regs[reg + i] = data[i]
            self.writes.append((reg + i, data[i]))
        return 0

    def _read(self, ctx, addr, reg, data, n):
        if self.fail or addr != 0x68:
            return -1
        for i in range(n):
            data[i] = self.regs.get(reg + i, 0)
        return 0

    def hal(self):
        return MpuHal(self.w, self.r, None)

    def set_sample(self, ax, ay, az, t, gx, gy, gz):
        raw = b"".join(int(v).to_bytes(2, "big", signed=True) for v in (ax, ay, az, t, gx, gy, gz))
        for i, b in enumerate(raw):
            self.regs[0x3B + i] = b


@pytest.fixture(scope="module")
def mpu():
    lib = build("mpu6050", os.path.join(DRV, "mpu6050", "mpu6050.c"))
    lib.mpu6050_init.argtypes = [C.POINTER(Mpu), C.POINTER(MpuHal), C.c_uint8]
    lib.mpu6050_read.argtypes = [C.POINTER(Mpu), C.POINTER(MpuSample)]
    return lib


def test_mpu_init_writes_config(mpu):
    fake = FakeMpu()
    d = Mpu()
    assert mpu.mpu6050_init(C.byref(d), C.byref(fake.hal()), 0x68) == 0
    assert fake.regs[0x6B] == 0x01  # uyku kapalı
    assert fake.regs[0x1B] == 0x08 and fake.regs[0x1C] == 0x08  # +-500 dps, +-4 g


def test_mpu_rejects_wrong_chip_and_bus_error(mpu):
    d = Mpu()
    assert mpu.mpu6050_init(C.byref(d), C.byref(FakeMpu(who=0x42).hal()), 0x68) == -2
    assert mpu.mpu6050_init(C.byref(d), C.byref(FakeMpu(fail=True).hal()), 0x68) == -1
    assert mpu.mpu6050_init(C.byref(d), C.byref(FakeMpu().hal()), 0x69) == -1  # adres yanlış: cevap yok


def test_mpu_units(mpu):
    fake = FakeMpu()
    d, s = Mpu(), MpuSample()
    hal = fake.hal()
    assert mpu.mpu6050_init(C.byref(d), C.byref(hal), 0x68) == 0
    # durağan kart: z ekseni +1 g (8192), jiroskop 131 LSB = 2 derece/sn... (65.5 LSB = 1 dps)
    fake.set_sample(0, 0, 8192, 0, 0, 0, 0)
    assert mpu.mpu6050_read(C.byref(d), C.byref(s)) == 0
    assert (s.ax, s.ay, s.az) == (0, 0, 1000)
    assert s.temp == 3653  # raw 0: 36.53 C
    fake.set_sample(-4096, 4096, 16384, 340 * 10, 131, -131, 655)
    assert mpu.mpu6050_read(C.byref(d), C.byref(s)) == 0
    assert (s.ax, s.ay, s.az) == (-500, 500, 2000)
    assert s.temp == 3653 + 1000  # +10 C
    assert (s.gx, s.gy) == (2000, -2000)
    assert 9990 <= s.gz <= 10010  # 655 LSB ~ 10 dps


def test_mpu_read_bus_error(mpu):
    fake = FakeMpu()
    d, s = Mpu(), MpuSample()
    hal = fake.hal()
    mpu.mpu6050_init(C.byref(d), C.byref(hal), 0x68)
    fake.fail = True
    assert mpu.mpu6050_read(C.byref(d), C.byref(s)) == -1


# ------------------------------------------------------------------ INA219
W16 = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint8, C.c_uint8, C.c_uint16)
R16 = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_uint8, C.c_uint8, C.POINTER(C.c_uint16))


class InaHal(C.Structure):
    _fields_ = [("write16", W16), ("read16", R16), ("ctx", C.c_void_p)]


class Ina(C.Structure):
    _fields_ = [("hal", InaHal), ("addr", C.c_uint8)]


class InaSample(C.Structure):
    _fields_ = [("bus_mv", C.c_int32), ("shunt_uv", C.c_int32), ("current_ua", C.c_int32), ("power_uw", C.c_int32)]


class FakeIna:
    def __init__(self, fail=False):
        self.regs = {}
        self.fail = fail
        self.w = W16(self._w)
        self.r = R16(self._r)

    def _w(self, ctx, addr, reg, v):
        if self.fail or addr != 0x40:
            return -1
        self.regs[reg] = v
        return 0

    def _r(self, ctx, addr, reg, out):
        if self.fail or addr != 0x40:
            return -1
        out[0] = self.regs.get(reg, 0)
        return 0

    def hal(self):
        return InaHal(self.w, self.r, None)


@pytest.fixture(scope="module")
def ina():
    lib = build("ina219", os.path.join(DRV, "ina219", "ina219.c"))
    lib.ina219_init.argtypes = [C.POINTER(Ina), C.POINTER(InaHal), C.c_uint8]
    lib.ina219_read.argtypes = [C.POINTER(Ina), C.POINTER(InaSample)]
    return lib


def test_ina_init_and_units(ina):
    fake = FakeIna()
    d, s = Ina(), InaSample()
    hal = fake.hal()
    assert ina.ina219_init(C.byref(d), C.byref(hal), 0x40) == 0
    assert fake.regs[0x00] == 0x399F and fake.regs[0x05] == 4096
    # 5.000 V, 100 mA (=1000 LSB*100uA) -> şönt 10 mV, güç 500 mW = 250 LSB
    fake.regs[0x02] = (5000 // 4) << 3
    fake.regs[0x01] = 1000
    fake.regs[0x04] = 1000
    fake.regs[0x03] = 250
    assert ina.ina219_read(C.byref(d), C.byref(s)) == 0
    assert s.bus_mv == 5000 and s.shunt_uv == 10000
    assert s.current_ua == 100000 and s.power_uw == 500000


def test_ina_negative_current_and_overflow(ina):
    fake = FakeIna()
    d, s = Ina(), InaSample()
    hal = fake.hal()
    ina.ina219_init(C.byref(d), C.byref(hal), 0x40)
    fake.regs[0x02] = (3300 // 4) << 3
    fake.regs[0x01] = (-200) & 0xFFFF
    fake.regs[0x04] = (-200) & 0xFFFF
    assert ina.ina219_read(C.byref(d), C.byref(s)) == 0
    assert s.shunt_uv == -2000 and s.current_ua == -20000
    fake.regs[0x02] |= 1  # OVF
    assert ina.ina219_read(C.byref(d), C.byref(s)) == -2


def test_ina_bus_error_and_calibration_refresh(ina):
    fake = FakeIna()
    d, s = Ina(), InaSample()
    hal = fake.hal()
    ina.ina219_init(C.byref(d), C.byref(hal), 0x40)
    fake.regs[0x05] = 0  # güç dalgalanması kalibrasyonu sildi
    ina.ina219_read(C.byref(d), C.byref(s))
    assert fake.regs[0x05] == 4096
    fake.fail = True
    assert ina.ina219_read(C.byref(d), C.byref(s)) == -1
    assert ina.ina219_init(C.byref(Ina()), C.byref(FakeIna(fail=True).hal()), 0x40) == -1
