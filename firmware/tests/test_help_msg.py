"""Yardım mesajı (tür 7): STM32 <-> ESP8266 satır protokolü, ağ yükü, durum izleme ve ağ sonucu bildirimi."""
import ctypes as C
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import c_mesh  # noqa: E402
from c_mesh import build_c_mesh  # noqa: E402
from conftest import HERE  # noqa: E402
from test_sensors import build  # noqa: E402

from gateway.receiver.report import decode_report, encode_help_report  # noqa: E402

CORE = os.path.join(HERE, "..", "core")
KEY = bytes(range(16))  # yalnızca test anahtarı
u8, u16, u32 = C.c_uint8, C.c_uint16, C.c_uint32


class Msg(C.Structure):
    _fields_ = [("seq", u8), ("code", u8), ("people", u8), ("has_pos", u8), ("node_pos", u8), ("lat", C.c_int32),
                ("lon", C.c_int32), ("text_len", u8), ("text", C.c_char * 25)]


class Line(C.Structure):
    _fields_ = [("buf", C.c_char * 96), ("len", u8), ("started", u8), ("overflow", u8)]


class Slot(C.Structure):
    _fields_ = [("used", u8), ("esp_seq", u8), ("state", u8), ("len", u8), ("mesh_valid", u8), ("mesh_seq", u16),
                ("t_ms", u32), ("data", u8 * 36)]


class Help(C.Structure):
    _fields_ = [("s", Slot * 4), ("acc_ms", u32 * 4), ("acc_n", u8), ("acc_head", u8)]


_LIB = []


def lib():
    if _LIB:
        return _LIB[0]
    d = build("help_msg", os.path.join(CORE, "help_msg.c"))
    d.afet_help_line_init.argtypes = [C.POINTER(Line)]
    d.afet_help_line_feed.argtypes = [C.POINTER(Line), C.c_char]
    d.afet_help_parse.argtypes = [C.c_char_p, C.POINTER(Msg)]
    d.afet_help_pack.argtypes = [C.POINTER(Msg), C.c_char_p]
    d.afet_help_pack.restype = C.c_size_t
    d.afet_help_ack.argtypes = [u8, u8, C.c_char_p]
    d.afet_help_ack.restype = C.c_size_t
    d.afet_help_stat.argtypes = [u8, u8, C.c_char_p]
    d.afet_help_stat.restype = C.c_size_t
    d.afet_help_init.argtypes = [C.POINTER(Help)]
    d.afet_help_accept.argtypes = [C.POINTER(Help), u8, C.c_char_p, u8, u32]
    d.afet_help_next_unsent.argtypes = [C.POINTER(Help)]
    d.afet_help_next_unsent.restype = C.POINTER(Slot)
    d.afet_help_mark_sent.argtypes = [C.POINTER(Slot), u16]
    d.afet_help_on_result.argtypes = [C.POINTER(Help), u16, C.c_int, C.POINTER(u8), C.POINTER(u8)]
    d.afet_help_tick.argtypes = [C.POINTER(Help), u32, C.POINTER(u8), C.POINTER(u8)]
    d.afet_help_pending.argtypes = [C.POINTER(Help)]
    d.afet_help_pending.restype = u8
    _LIB.append(d)
    return d


def xor(body: bytes) -> int:
    x = 0
    for b in body:
        x ^= b
    return x


def sentence(body: str) -> bytes:
    raw = body.encode()
    return b"$" + raw + b"*%02X" % xor(raw)


def parse(line: bytes):
    m = Msg()
    return lib().afet_help_parse(line, C.byref(m)), m


def test_parse_with_position_and_text():
    err, m = parse(sentence("MSG,12,2,3,39925000,32850000,2. kat mavi bina"))
    assert err == 0
    assert (m.seq, m.code, m.people, m.has_pos, m.lat, m.lon) == (12, 2, 3, 1, 39925000, 32850000)
    assert m.text == b"2. kat mavi bina"


def test_parse_without_position_negative_and_empty_text():
    err, m = parse(sentence("MSG,0,1,1,,,"))
    assert err == 0 and m.has_pos == 0 and m.text_len == 0
    err, m = parse(sentence("MSG,255,6,255,-33000000,-70000000,x"))
    assert err == 0 and m.lat == -33000000 and m.lon == -70000000


def test_parse_errors():
    assert parse(b"$MSG,1,2,3,,,not*00")[0] == 2  # sağlama toplamı yanlış
    assert parse(b"MSG,1,2,3,,,x*00")[0] == 1  # '$' yok
    assert parse(b"$MSG,1,2,3,,,x")[0] == 1  # '*HH' yok
    assert parse(sentence("PING,1"))[0] == 4  # tür başka
    for bad in ("MSG,256,2,1,,,", "MSG,1,0,1,,,", "MSG,1,7,1,,,", "MSG,1,2,0,,,", "MSG,1,2,1,39925000,,",
                "MSG,1,2,1,99000000,0,", "MSG,1,2,1,0,181000000,", "MSG,1,2,1,abc,0,", "MSG,1,2", "MSG,1,2,1,,,a\x07b"):
        assert parse(sentence(bad))[0] == 3, bad


def test_text_truncated_on_utf8_boundary():
    err, m = parse(sentence("MSG,1,2,1,,," + "ğ" * 20))  # 40 bayt; 24 bayta kesilir (12 karakter)
    assert err == 0 and m.text_len == 24 and m.text.decode("utf-8") == "ğ" * 12
    err, m = parse(sentence("MSG,1,2,1,,," + "a" + "ğ" * 12))  # 25 bayt; 'ğ' ikinci baytı sınırı aşar: 23'e kesilir
    assert err == 0 and m.text_len == 23 and m.text.decode("utf-8") == "a" + "ğ" * 11


def feed(line: bytes, tail=b"\r\n"):
    d, l = lib(), Line()
    d.afet_help_line_init(C.byref(l))
    out = [d.afet_help_line_feed(C.byref(l), bytes([c])) for c in line + tail]
    return out, l


def test_line_assembler():
    out, l = feed(sentence("MSG,1,2,1,,,x"))
    assert out.count(1) == 1 and l.buf.startswith(b"$MSG,1,2,1,,,x*")
    out, _ = feed(b"gurultu" + sentence("MSG,1,2,1,,,x"))  # '$' öncesi çöp yok sayılır
    assert out.count(1) == 1
    out, _ = feed(b"$MSG,1,2,1,,," + b"a" * 200)  # çok uzun satır atılır
    assert out.count(-1) == 1 and out.count(1) == 0
    out, _ = feed(b"$MSG,1,yarim$MSG,2,1,1,,,y*" + b"%02X" % xor(b"MSG,2,1,1,,,y"))  # yarım satır yeni '$' ile iptal
    assert out.count(1) == 1


def test_pack_matches_python_encoder_and_decoder():
    d = lib()
    for line, expect in (
        ("MSG,5,4,3,39925000,32850000,enkaz", encode_help_report(4, 3, 39925000, 32850000, False, "enkaz")),
        ("MSG,6,1,1,,,", encode_help_report(1, 1)),
    ):
        err, m = parse(sentence(line))
        assert err == 0
        out = C.create_string_buffer(40)
        n = d.afet_help_pack(C.byref(m), out)
        assert out.raw[:n] == expect
        assert decode_report(out.raw[:n])["kind"] == 7
    err, m = parse(sentence("MSG,7,2,2,,,not"))
    m.has_pos, m.node_pos, m.lat, m.lon = 1, 1, 40000000, 30000000  # düğümün kendi GPS'i
    out = C.create_string_buffer(40)
    n = d.afet_help_pack(C.byref(m), out)
    r = decode_report(out.raw[:n])
    assert r["node_pos"] is True and r["lat"] == 40.0 and r["people"] == 2


def test_ack_and_stat_lines():
    d = lib()
    b = C.create_string_buffer(32)
    n = d.afet_help_ack(12, 2, b)
    body = b"ACK,12,2"
    assert b.raw[:n] == b"$" + body + b"*%02X\r\n" % xor(body)
    n = d.afet_help_stat(1, 3, b)
    body = b"STAT,1,3"
    assert b.raw[:n] == b"$" + body + b"*%02X\r\n" % xor(body)
    assert d.afet_help_stat(7, 0, b) and b.value.startswith(b"$STAT,1,0*")  # yol bayrağı 0/1


# ---------------- durum izleme ----------------
def new_help():
    d, h = lib(), Help()
    d.afet_help_init(C.byref(h))
    return d, h


def accept(d, h, seq, now, data=b"x" * 14):
    return d.afet_help_accept(C.byref(h), seq, data, len(data), now)


def test_duplicate_seq_returns_existing_state_without_requeue():
    d, h = new_help()
    assert accept(d, h, 9, 1000) == 0
    assert accept(d, h, 9, 2000) == 0  # ACK kaybolup ESP8266 tekrar yolladı
    assert d.afet_help_pending(C.byref(h)) == 1
    s = d.afet_help_next_unsent(C.byref(h))
    d.afet_help_mark_sent(s, 77)
    assert accept(d, h, 9, 3000) == 1  # artık "yollandı" durumu bildirilir


def test_same_seq_different_content_after_esp_restart():
    d, h = new_help()
    assert accept(d, h, 1, 0, b"a" * 14) == 0
    assert accept(d, h, 1, 1000, b"b" * 14) == 3  # eski mesaj hâlâ sürüyor: karışmasın
    es, st = u8(), u8()
    d.afet_help_mark_sent(d.afet_help_next_unsent(C.byref(h)), 5)
    d.afet_help_on_result(C.byref(h), 5, 1, C.byref(es), C.byref(st))  # eski mesaj bitti
    assert accept(d, h, 1, 2000, b"b" * 14) == 0  # ESP8266 yeniden başladı, aynı seq yeni mesaj olarak kabul
    assert d.afet_help_next_unsent(C.byref(h)).contents.data[0] == ord("b")


def test_send_result_and_slot_reuse():
    d, h = new_help()
    accept(d, h, 1, 0)
    s = d.afet_help_next_unsent(C.byref(h))
    assert s.contents.esp_seq == 1
    d.afet_help_mark_sent(s, 500)
    es, st = u8(), u8()
    assert d.afet_help_on_result(C.byref(h), 501, 1, C.byref(es), C.byref(st)) == 0  # başka mesajın sonucu
    assert d.afet_help_on_result(C.byref(h), 500, 1, C.byref(es), C.byref(st)) == 1 and (es.value, st.value) == (1, 2)
    assert d.afet_help_next_unsent(C.byref(h)) is None or not d.afet_help_next_unsent(C.byref(h))
    assert d.afet_help_pending(C.byref(h)) == 0


def test_failed_result():
    d, h = new_help()
    accept(d, h, 4, 0)
    d.afet_help_mark_sent(d.afet_help_next_unsent(C.byref(h)), 9)
    es, st = u8(), u8()
    assert d.afet_help_on_result(C.byref(h), 9, 0, C.byref(es), C.byref(st)) == 1 and st.value == 4


def test_rate_limit_and_slots():
    d, h = new_help()
    assert [accept(d, h, i, i * 1000) for i in range(5)] == [0, 0, 0, 0, 3]  # 4 kabul, 5. reddedilir
    es, st = u8(), u8()
    d.afet_help_mark_sent(d.afet_help_next_unsent(C.byref(h)), 1)
    d.afet_help_on_result(C.byref(h), 1, 1, C.byref(es), C.byref(st))  # bir yuva boşalsın
    assert accept(d, h, 9, 5000) == 3  # yer var ama hız sınırı (60 sn'de 4) hâlâ dolu
    assert accept(d, h, 9, 61000) == 0  # 60 sn geçti: kabul


def test_slots_full_rejects_until_finished():
    d, h = new_help()
    for i in range(4):
        assert accept(d, h, i, i * 20000) == 0  # 20 sn aralık: hız sınırına takılmaz
    assert accept(d, h, 10, 100000) == 3  # 4 yuva da QUEUED: yer yok
    es, st = u8(), u8()
    s = d.afet_help_next_unsent(C.byref(h))
    d.afet_help_mark_sent(s, 1)
    d.afet_help_on_result(C.byref(h), 1, 1, C.byref(es), C.byref(st))  # biri bitti
    assert accept(d, h, 10, 100000) == 0


def test_expiry():
    d, h = new_help()
    accept(d, h, 3, 0)
    es, st = u8(), u8()
    assert d.afet_help_tick(C.byref(h), 179000, C.byref(es), C.byref(st)) == 0
    assert d.afet_help_tick(C.byref(h), 180000, C.byref(es), C.byref(st)) == 1 and (es.value, st.value) == (3, 4)
    assert d.afet_help_tick(C.byref(h), 181000, C.byref(es), C.byref(st)) == 0  # bir kez bildirilir


# ---------------- ağ katmanı sonuç bildirimi ----------------
RESULT = C.CFUNCTYPE(None, c_mesh.vp, u16, C.c_int)


@pytest.fixture(scope="module")
def L(lib):
    import c_api
    c_api.setup(lib)
    lib.afet_node_set_on_result.argtypes = [c_mesh.vp, RESULT, c_mesh.vp]
    return c_mesh.setup_node_api(lib)


def test_node_reports_delivery(L):
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (50, 0)], 1, KEY)
    sim.run(until=60)
    got = []
    cb = RESULT(lambda _c, seq, ok: got.append((seq, ok)))
    L.afet_node_set_on_result(mesh[1].buf, cb, None)
    assert mesh[1].send_data(b"\x07" + b"y" * 11)
    sim.run(until=70)
    assert len(got) == 1 and got[0][1] == 1


def test_node_reports_failure_when_gateway_dies(L):
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (50, 0)], 1, KEY)
    sim.run(until=60)
    got = []
    cb = RESULT(lambda _c, seq, ok: got.append((seq, ok)))
    L.afet_node_set_on_result(mesh[1].buf, cb, None)
    mesh[0].kill()
    assert mesh[1].send_data(b"\x07" + b"y" * 11)
    sim.run(until=200)
    assert got and got[0][1] == 0
