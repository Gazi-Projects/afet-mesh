"""Rapor kuyruğu (store-and-forward) ve watchdog süre hesabı."""
import ctypes as C
import os

import pytest

from conftest import HERE
from test_sensors import build

CORE = os.path.join(HERE, "..", "core")
DRV = os.path.join(HERE, "..", "drivers", "f407disc")


class Rq(C.Structure):
    _fields_ = [("data", (C.c_uint8 * 40) * 8), ("len", C.c_uint8 * 8), ("head", C.c_uint8), ("count", C.c_uint8),
                ("pushed", C.c_uint32), ("dropped", C.c_uint32)]


_L = {}


def rq_lib():
    if "rq" not in _L:
        d = build("report_queue", os.path.join(CORE, "report_queue.c"))
        d.afet_rq_init.argtypes = [C.POINTER(Rq)]
        d.afet_rq_push.argtypes = [C.POINTER(Rq), C.c_char_p, C.c_size_t]
        d.afet_rq_push.restype = C.c_int
        d.afet_rq_peek.argtypes = [C.POINTER(Rq), C.POINTER(C.c_size_t)]
        d.afet_rq_peek.restype = C.c_void_p
        d.afet_rq_pop.argtypes = [C.POINTER(Rq)]
        _L["rq"] = d
    return _L["rq"]


def peek(d, q):
    n = C.c_size_t()
    p = d.afet_rq_peek(C.byref(q), C.byref(n))
    return None if p is None else C.string_at(p, n.value)


def make():
    d = rq_lib()
    q = Rq()
    d.afet_rq_init(C.byref(q))
    return d, q


def test_fifo_order():
    d, q = make()
    for i in range(5):
        assert d.afet_rq_push(C.byref(q), bytes([i]) * 24, 24)
    out = []
    while peek(d, q) is not None:
        out.append(peek(d, q)[0])
        d.afet_rq_pop(C.byref(q))
    assert out == [0, 1, 2, 3, 4] and q.count == 0


def test_overflow_drops_oldest():
    d, q = make()
    for i in range(12):
        d.afet_rq_push(C.byref(q), bytes([i]) * 10, 10)
    assert q.count == 8 and q.dropped == 4 and q.pushed == 12
    firsts = []
    while peek(d, q) is not None:
        firsts.append(peek(d, q)[0])
        d.afet_rq_pop(C.byref(q))
    assert firsts == [4, 5, 6, 7, 8, 9, 10, 11]  # en yeni 8 rapor kaldı


def test_rejects_oversized_and_wraps():
    d, q = make()
    assert d.afet_rq_push(C.byref(q), b"x" * 41, 41) == 0 and q.count == 0
    for round_ in range(5):  # halka tamponun başa dönmesi
        for i in range(6):
            d.afet_rq_push(C.byref(q), bytes([round_ * 10 + i]) * 5, 5)
        for i in range(6):
            assert peek(d, q)[0] == round_ * 10 + i
            d.afet_rq_pop(C.byref(q))
    assert q.count == 0 and d.afet_rq_peek(C.byref(q), C.byref(C.c_size_t())) is None


def test_pop_empty_is_safe():
    d, q = make()
    d.afet_rq_pop(C.byref(q))
    assert q.count == 0


def test_watchdog_reload_clamped():
    d = build("wdt", os.path.join(DRV, "wdt.c"))
    d.wdt_reload_for.argtypes = [C.c_uint32]
    d.wdt_reload_for.restype = C.c_uint32
    assert d.wdt_reload_for(10_000) == 1250  # 8 ms adım
    assert d.wdt_reload_for(0) == 1
    assert d.wdt_reload_for(10_000_000) == 4095
