"""Komşu RSSI/SNR ortalaması ve komşu raporu (tür 5): C düğümü ve gateway çözücüsü birlikte sınanır."""
import ctypes as C
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import c_mesh  # noqa: E402
from c_mesh import build_c_mesh  # noqa: E402

from gateway.receiver.report import KIND_NEIGH, decode_report, encode_neigh_report  # noqa: E402
from sim.packet import BROADCAST, PacketType  # noqa: E402
from sim.routing import encode_hello  # noqa: E402
from sim.security import PersistentCounter, Sender  # noqa: E402
from sim.wire import encode  # noqa: E402

KEY = bytes(range(16))  # yalnızca test anahtarı


@pytest.fixture(scope="module")
def L(lib):
    import c_api
    c_api.setup(lib)
    lib.afet_node_set_rx_snr.argtypes = [c_mesh.vp, C.c_float]
    lib.afet_node_neigh_pack.argtypes = [c_mesh.vp, c_mesh.u32, c_mesh.u8, C.c_char_p]
    lib.afet_node_neigh_pack.restype = C.c_size_t
    return c_mesh.setup_node_api(lib)


def pack(L, node, now_ms=None, code=7):
    out = C.create_string_buffer(32)
    n = L.afet_node_neigh_pack(node.buf, node.now_ms() if now_ms is None else now_ms, code, out)
    return out.raw[:n]


def hello_from(src, sender_cache={}):
    s = sender_cache.setdefault(src, Sender(src, KEY, PersistentCounter({}, block=64)))
    return encode(s.seal(BROADCAST, BROADCAST, PacketType.HELLO, encode_hello(1, 1, 1), ttl=1))


def test_average_and_snr_from_real_frames(L):
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (50, 0)], 1, KEY)
    node = mesh[1]
    for rssi, snr in ((-90.0, 4.0), (-100.0, 0.0)):
        L.afet_node_set_rx_snr(node.buf, snr)
        node.inject(hello_from(9), rssi=rssi)
    r = decode_report(pack(L, node))
    assert r["kind"] == KIND_NEIGH
    link = [l for l in r["links"] if l["id"] == 9][0]
    assert link["rssi"] == -93  # -90 ile -100'ün 0,25 ağırlıklı ortalaması: -92,5 -> -93
    assert link["snr"] == 3.0


def test_snr_hint_applies_to_one_frame_only(L):
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (50, 0)], 1, KEY)
    node = mesh[1]
    L.afet_node_set_rx_snr(node.buf, 8.0)
    node.inject(hello_from(8), rssi=-80.0)
    node.inject(hello_from(10), rssi=-80.0)  # ipucu verilmedi: SNR bilinmiyor olmalı
    links = {l["id"]: l for l in decode_report(pack(L, node))["links"]}
    assert links[8]["snr"] == 8.0 and links[10]["snr"] is None


def test_strongest_four_sorted_and_stale_dropped(L):
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (50, 0)], 1, KEY)
    node = mesh[1]
    for src, rssi in ((11, -100.0), (12, -70.0), (13, -90.0), (14, -80.0), (15, -60.0), (16, -110.0)):
        node.inject(hello_from(src), rssi=rssi)
    links = decode_report(pack(L, node))["links"]
    assert [l["id"] for l in links] == [15, 12, 14, 13]  # en güçlü 4, güçten zayıfa
    far = pack(L, node, now_ms=node.now_ms() + 10_000_000)  # çok sonra: hepsi eski
    assert decode_report(far)["links"] == []


def test_mesh_neighbors_follow_distance(L):
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (200, 0), (700, 0)], 1, KEY)
    sim.run(until=100)
    links = {l["id"]: l for l in decode_report(pack(L, mesh[1], now_ms=100_000))["links"]}
    assert 1 in links and 3 in links
    assert links[1]["rssi"] > links[3]["rssi"]  # gateway 200 m'de, düğüm 3 500 m'de


def test_python_roundtrip_and_validation():
    raw = encode_neigh_report(3, [(1, -85, 6.5, 12), (4, -101, None, 40)])
    r = decode_report(raw)
    assert r["links"] == [{"id": 1, "rssi": -85, "snr": 6.5, "age_s": 12}, {"id": 4, "rssi": -101, "snr": None, "age_s": 40}]
    with pytest.raises(ValueError):
        decode_report(raw[:-1])
    with pytest.raises(ValueError):
        decode_report(bytes([5, 0, 5]) + b"\x00" * 20)  # 5 komşu: sınır dışı
    assert decode_report(encode_neigh_report(1, []))["links"] == []
