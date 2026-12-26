"""Çağrı listesi (calls.c) ve ekip yanıtı biçimi (reply.c)."""
import ctypes as C

import pytest

from gateway.receiver.report import encode_help_report

MIN = 60_000


@pytest.fixture(scope="module")
def L(lib):
    vp, u8, u32, i32 = C.c_void_p, C.c_uint8, C.c_uint32, C.c_int32
    lib.afet_sizeof_calls.restype = C.c_size_t
    lib.afet_calls_init.argtypes = [vp]
    lib.afet_calls_add.argtypes = [vp, u8, u32, C.c_char_p, C.c_size_t, u32]
    lib.afet_calls_add.restype = C.c_int
    lib.afet_calls_order.argtypes = [vp, u32, C.POINTER(u8), C.c_int]
    lib.afet_calls_order.restype = C.c_int
    lib.afet_calls_expire.argtypes = [vp, u32]
    lib.afet_call_get.argtypes = [vp, C.c_int, C.POINTER(u8), C.POINTER(i32), C.POINTER(i32), C.c_char_p, C.POINTER(u32),
                                  C.POINTER(u32)]
    lib.afet_reply_parse.argtypes = [C.c_char_p, C.c_size_t, vp]
    lib.afet_reply_parse.restype = C.c_int
    lib.afet_reply_pack.argtypes = [vp, C.c_char_p]
    lib.afet_reply_pack.restype = C.c_size_t
    lib.afet_reply_text.argtypes = [vp, C.c_char_p, C.c_size_t]
    lib.afet_reply_line.argtypes = [vp, C.c_char_p, C.c_size_t]
    lib.afet_reply_line.restype = C.c_size_t
    lib.afet_sizeof_reply.restype = C.c_size_t
    return lib


def new_list(L):
    b = C.create_string_buffer(L.afet_sizeof_calls())
    L.afet_calls_init(b)
    return b


def add(L, lst, src, counter, code, people=1, lat=None, lon=None, text="", now=0):
    raw = encode_help_report(code, people, None if lat is None else round(lat * 1e6),
                             None if lon is None else round(lon * 1e6), False, text)
    return L.afet_calls_add(lst, src, counter, raw, len(raw), now)


def rows(L, lst, now=0):
    idx = (C.c_uint8 * 8)()
    n = L.afet_calls_order(lst, now, idx, 8)
    out = []
    for k in range(n):
        f, lat, lon, t, tm, ctr = (C.c_uint8 * 6)(), C.c_int32(), C.c_int32(), C.create_string_buffer(25), C.c_uint32(), C.c_uint32()
        L.afet_call_get(lst, idx[k], f, C.byref(lat), C.byref(lon), t, C.byref(tm), C.byref(ctr))
        out.append({"src": f[1], "code": f[2], "people": f[3], "pos": bool(f[4]), "lat": lat.value / 1e6,
                    "lon": lon.value / 1e6, "text": t.value.decode(), "t": tm.value})
    return out


def test_call_is_stored_with_position_and_text(L):
    lst = new_list(L)
    assert add(L, lst, 4, 10, 3, 2, 39.9, 32.8, "mavi bina", now=1000) == 1
    r = rows(L, lst, 1000)
    assert r == [{"src": 4, "code": 3, "people": 2, "pos": True, "lat": 39.9, "lon": 32.8, "text": "mavi bina", "t": 1000}]


def test_duress_checkin_and_garbage_are_not_listed(L):
    lst = new_list(L)
    assert add(L, lst, 4, 1, 7) == 0       # sessiz alarm yakındaki ekranda görünmemeli
    assert add(L, lst, 4, 2, 8) == 0       # check-in yardım çağrısı değil
    assert L.afet_calls_add(lst, 4, 3, b"\x02\x01\x01", 3, 0) == 0   # başka tür
    assert L.afet_calls_add(lst, 4, 4, b"\x07\x02", 2, 0) == 0       # kısa
    assert rows(L, lst) == []


def test_same_frame_counted_once_and_same_source_replaces(L):
    lst = new_list(L)
    assert add(L, lst, 4, 10, 2) == 1
    assert add(L, lst, 4, 10, 2) == 0      # aynı (kaynak, sayaç): röle ve dinleme iki kez getirir
    assert add(L, lst, 4, 11, 4, text="enkaz") == 1
    r = rows(L, lst)
    assert len(r) == 1 and r[0]["code"] == 4


def test_safe_message_closes_sources_open_calls(L):
    lst = new_list(L)
    add(L, lst, 4, 1, 3)
    add(L, lst, 5, 1, 2)
    assert add(L, lst, 4, 2, 1) == 1       # güvendeyim
    assert [r["src"] for r in rows(L, lst)] == [5]


def test_urgency_order_then_newest_first(L):
    lst = new_list(L)
    add(L, lst, 6, 1, 9, now=500)     # check-in kaçırıldı: en acil
    add(L, lst, 2, 1, 6, now=1000)    # diğer
    add(L, lst, 3, 1, 2, now=2000)    # yardım lazım
    add(L, lst, 4, 1, 4, now=3000)    # enkaz altında
    add(L, lst, 5, 1, 2, now=4000)    # yardım lazım (daha yeni)
    assert [r["src"] for r in rows(L, lst, 5000)] == [6, 4, 5, 3, 2]


def test_calls_expire_after_30_minutes_and_full_list_drops_oldest(L):
    lst = new_list(L)
    add(L, lst, 2, 1, 2, now=0)
    assert rows(L, lst, 29 * MIN) != []
    assert rows(L, lst, 31 * MIN) == []
    lst = new_list(L)
    for i in range(9):                      # 8 yer var; dokuzuncu en eskiyi atar
        add(L, lst, 2 + i, 1, 2, now=1000 + i)
    srcs = sorted(r["src"] for r in rows(L, lst, 2000))
    assert len(srcs) == 8 and 2 not in srcs


def reply_buf(L):
    return C.create_string_buffer(L.afet_sizeof_reply())


def test_reply_roundtrip_and_ascii_text(L):
    r = reply_buf(L)
    assert L.afet_reply_parse(bytes([8, 2, 15, 0]), 4, r) == 1
    out = C.create_string_buffer(64)
    L.afet_reply_text(r, out, 64)
    assert out.value.decode() == "Ekip yola cikti (~15 dk)"
    raw = bytes([8, 7, 0, 0]) + "Çadırı bulduk".encode()
    assert L.afet_reply_parse(raw, len(raw), r) == 1
    L.afet_reply_text(r, out, 64)
    assert out.value.decode() == "Cadiri bulduk"
    back = C.create_string_buffer(32)
    n = L.afet_reply_pack(r, back)
    assert back.raw[:n] == raw


def test_reply_rejects_bad_codes_and_empty_free_text(L):
    r = reply_buf(L)
    assert L.afet_reply_parse(bytes([8, 0, 0, 0]), 4, r) == 0
    assert L.afet_reply_parse(bytes([8, 9, 0, 0]), 4, r) == 0
    assert L.afet_reply_parse(bytes([8, 7, 0, 0]), 4, r) == 0     # serbest metin boş
    assert L.afet_reply_parse(bytes([7, 2, 0, 0]), 4, r) == 0     # tür yanlış
    assert L.afet_reply_parse(b"\x08\x02", 2, r) == 0


def test_reply_esp_line_has_checksum_and_strips_separators(L):
    r = reply_buf(L)
    raw = bytes([8, 7, 5, 0]) + b"a,b$c*d"
    assert L.afet_reply_parse(raw, len(raw), r) == 1
    line = C.create_string_buffer(96)
    n = L.afet_reply_line(r, line, 96)
    s = line.raw[:n].decode()
    assert s.startswith("$REPLY,7,5,abcd*") and s.endswith("\r\n")
    body = s[1:s.index("*")]
    x = 0
    for ch in body.encode():
        x ^= ch
    assert s[s.index("*") + 1:-2] == f"{x:02X}"
