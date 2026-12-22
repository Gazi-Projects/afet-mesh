"""PIN modülü (C): özet Python referansıyla aynı, zorlama PIN'i, kalıcı deneme sayacı ve artan bekleme."""
import ctypes as C
import os

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from conftest import HERE
from test_sensors import build

CORE = os.path.join(HERE, "..", "core")
u8, u16, u32 = C.c_uint8, C.c_uint16, C.c_uint32
LOAD = C.CFUNCTYPE(C.c_int, C.c_void_p, C.POINTER(u8 * 64))
SAVE = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(u8 * 64))
WRONG, OK, DURESS, LOCKED, NOT_SET, BAD = range(6)


class Store(C.Structure):
    _fields_ = [("load", LOAD), ("save", SAVE), ("ctx", C.c_void_p)]


class Pin(C.Structure):
    _fields_ = [("store", Store), ("rec", u8 * 64), ("has_main", u8), ("has_duress", u8), ("fails", u8),
                ("rounds", u16), ("lock_until_ms", u32), ("locked", u8)]


_LIB = []


def lib():
    if _LIB:
        return _LIB[0]
    d = build("pin", os.path.join(CORE, "pin.c"), os.path.join(CORE, "aes128.c"))
    d.afet_pin_hash.argtypes = [C.c_char_p, C.c_char_p, u16, C.c_char_p]
    d.afet_pin_lock_delay_ms.argtypes = [u8]
    d.afet_pin_lock_delay_ms.restype = u32
    d.afet_pin_init.argtypes = [C.POINTER(Pin), C.POINTER(Store), u32]
    d.afet_pin_is_set.argtypes = [C.POINTER(Pin)]
    d.afet_pin_set.argtypes = [C.POINTER(Pin), C.c_char_p, C.c_char_p, C.c_char_p, u32]
    d.afet_pin_check.argtypes = [C.POINTER(Pin), C.c_char_p, u32]
    d.afet_pin_lock_remaining_ms.argtypes = [C.POINTER(Pin), u32]
    d.afet_pin_lock_remaining_ms.restype = u32
    d.afet_pin_fails.argtypes = [C.POINTER(Pin)]
    d.afet_pin_fails.restype = u8
    d.afet_pin_clear.argtypes = [C.POINTER(Pin)]
    _LIB.append(d)
    return d


def py_hash(salt: bytes, digits: str, rounds: int) -> bytes:
    key = bytearray(16)
    key[:len(digits)] = digits.encode()
    key[15] = len(digits)
    key = bytes(a ^ b for a, b in zip(key, salt))
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    h = bytes(16)
    for r in range(rounds):
        x = bytearray(h)
        x[0] ^= r & 0xFF
        x[1] ^= (r >> 8) & 0xFF
        h = bytes(a ^ b for a, b in zip(enc.update(bytes(x)), x))
    return h


class Flash:
    """Kalıcı belleği taklit eder: save son kaydı tutar, load onu verir."""

    def __init__(self):
        self.rec = None
        self.saves = 0
        self.load_cb = LOAD(self._load)
        self.save_cb = SAVE(self._save)

    def _load(self, _ctx, out):
        if self.rec is None:
            return 0
        C.memmove(out, self.rec, 64)
        return 1

    def _save(self, _ctx, rec):
        self.rec = bytes(C.string_at(rec, 64))
        self.saves += 1

    def store(self):
        return Store(self.load_cb, self.save_cb, None)


SALT = bytes(range(100, 116))


def make(flash=None, now=0):
    flash = flash or Flash()
    p, st = Pin(), flash.store()
    lib().afet_pin_init(C.byref(p), C.byref(st), now)
    return p, flash, st


def setup(p, st, pin=b"4321", duress=b"9876"):
    return lib().afet_pin_set(C.byref(p), pin, duress, SALT, 0)


def check(p, digits, now):
    return lib().afet_pin_check(C.byref(p), digits, now)


def test_hash_matches_python_reference():
    for digits in ("1234", "000000", "98765432"):
        out = C.create_string_buffer(16)
        lib().afet_pin_hash(SALT, digits.encode(), 300, out)
        assert out.raw == py_hash(SALT, digits, 300)
    a, b = C.create_string_buffer(16), C.create_string_buffer(16)
    lib().afet_pin_hash(SALT, b"1234", 50, a)
    lib().afet_pin_hash(bytes(16), b"1234", 50, b)
    assert a.raw != b.raw  # tuz özeti değiştirir


def test_set_and_check_normal_and_duress():
    p, flash, st = make()
    assert not lib().afet_pin_is_set(C.byref(p))
    assert check(p, b"1234", 0) == NOT_SET
    assert setup(p, st) == OK
    assert lib().afet_pin_is_set(C.byref(p))
    assert check(p, b"4321", 1000) == OK
    assert check(p, b"9876", 2000) == DURESS
    assert check(p, b"1111", 3000) == WRONG
    assert b"4321" not in flash.rec and b"9876" not in flash.rec  # PIN düz metin saklanmaz


def test_format_and_equal_pins_rejected():
    p, flash, st = make()
    assert setup(p, st, b"123", b"9876") == BAD
    assert setup(p, st, b"1234", b"1234") == BAD
    assert setup(p, st, b"12a4", b"9876") == BAD
    assert setup(p, st, b"123456789", b"9876") == BAD
    assert flash.saves == 0
    assert setup(p, st) == OK
    assert setup(p, st, b"1111", b"2222") == BAD  # zaten belirli: üzerine yazılamaz


def test_free_tries_then_growing_lockout():
    p, flash, st = make()
    setup(p, st)
    t = 0
    for _ in range(4):
        assert check(p, b"0000", t) == WRONG
        assert lib().afet_pin_lock_remaining_ms(C.byref(p), t) == 0
    assert check(p, b"0000", t) == WRONG  # 5. yanlış: bekleme başlar
    assert lib().afet_pin_lock_remaining_ms(C.byref(p), t) == 30000
    assert check(p, b"4321", t + 1000) == LOCKED  # doğru PIN bile bekleme bitmeden denenemez
    assert lib().afet_pin_fails(C.byref(p)) == 5  # LOCKED deneme sayılmadı
    t += 30001
    assert check(p, b"0000", t) == WRONG  # 6. yanlış: 60 sn
    assert lib().afet_pin_lock_remaining_ms(C.byref(p), t) == 60000
    t += 60001
    assert check(p, b"4321", t) == OK
    assert lib().afet_pin_fails(C.byref(p)) == 0
    assert lib().afet_pin_lock_remaining_ms(C.byref(p), t) == 0


def test_delay_table_capped():
    f = lib().afet_pin_lock_delay_ms
    assert [f(n) for n in (0, 4, 5, 6, 7, 10, 40, 255)] == [0, 0, 30000, 60000, 120000, 960000, 3840000, 3840000]


def test_power_cycle_keeps_fail_count_and_restarts_lock():
    p, flash, st = make()
    setup(p, st)
    for _ in range(5):
        check(p, b"0000", 10_000)
    p2, _, st2 = make(flash, now=500_000)  # kart yeniden başladı (güç kesildi)
    assert lib().afet_pin_fails(C.byref(p2)) == 5
    assert lib().afet_pin_lock_remaining_ms(C.byref(p2), 500_000) == 30000  # bekleme baştan
    assert check(p2, b"4321", 500_000 + 1000) == LOCKED
    assert check(p2, b"4321", 500_000 + 30001) == OK


def test_counter_saved_before_verification():
    """Doğrulama sırasında güç kesilirse bile deneme sayılmış olmalı."""
    p, flash, st = make()
    setup(p, st)
    saves_before = flash.saves
    check(p, b"4321", 0)
    assert flash.saves == saves_before + 2  # deneme öncesi (sayaç+1), başarıdan sonra (sıfırla)


def test_corrupted_record_is_ignored():
    p, flash, st = make()
    setup(p, st)
    bad = bytearray(flash.rec)
    bad[30] ^= 0x01  # özet bozuldu: CRC tutmaz
    flash.rec = bytes(bad)
    p2, _, _ = make(flash)
    assert not lib().afet_pin_is_set(C.byref(p2))


def test_bad_format_not_counted():
    p, flash, st = make()
    setup(p, st)
    assert check(p, b"12", 0) == BAD
    assert lib().afet_pin_fails(C.byref(p)) == 0


def test_clear():
    p, flash, st = make()
    setup(p, st)
    lib().afet_pin_clear(C.byref(p))
    assert not lib().afet_pin_is_set(C.byref(p))
    p2, _, _ = make(flash)
    assert not lib().afet_pin_is_set(C.byref(p2))
