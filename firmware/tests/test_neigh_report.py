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


# ---------------- sağlık raporu ve RTT (adım 40-41) ----------------
def test_rtt_measured_on_first_transmission_ack(L):
    # zincir: gateway - düğüm 2 - düğüm 3. Düğüm 3 rapor yollar; ACK geri gelince sekme gecikmesi ölçülür
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (300, 0), (600, 0)], 1, KEY)
    sim.run(until=60)
    for k in range(5):
        mesh[2].send_data(bytes([1, 0, 0, 0, 0, 90, k]))
        sim.run(until=sim.now + 10)
    st = mesh[2].info()["stats"]
    assert st.rtt_samples >= 3
    assert 0 < st.rtt_last_ms < 2000 and st.rtt_avg_ms > 0 and st.rtt_max_ms >= st.rtt_avg_ms
    assert st.acked >= st.rtt_samples


def test_retransmitted_frames_not_counted_in_rtt(L):
    # tüm kareler %60 kayıpla gidiyor: yeniden gönderimler olur, ama yalnızca ilk gönderimde onaylananlar sayılır
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (300, 0)], 3, KEY, loss=0.6)
    sim.run(until=80)
    for k in range(30):
        mesh[1].send_data(bytes([1, 0, 0, 0, 0, 90, k]))
        sim.run(until=sim.now + 6)
    st = mesh[1].info()["stats"]
    assert st.retx > 0
    assert st.rtt_samples < st.acked  # onayların bir kısmı yeniden gönderimden geldi, örneklenmedi


def test_health_report_roundtrip_with_python_decoder(L):
    L.afet_node_health_pack.argtypes = [c_mesh.vp, c_mesh.u32, c_mesh.u32, c_mesh.u32, c_mesh.u8, c_mesh.u8, C.c_char_p]
    L.afet_node_health_pack.restype = C.c_size_t
    sim, mesh, _ = build_c_mesh(L, [(0, 0), (300, 0)], 1, KEY)
    sim.run(until=60)
    mesh[1].send_data(bytes([1, 0, 0, 0, 0, 90, 1]))
    sim.run(until=sim.now + 10)
    out = C.create_string_buffer(64)
    n = L.afet_node_health_pack(mesh[1].buf, 123456, 7, 9, 2, 5, out)
    assert n == 31
    from gateway.receiver.report import KIND_HEALTH
    r = decode_report(out.raw[:n])
    h = r["health"]
    assert r["kind"] == KIND_HEALTH and r["code"] == 5
    assert (h["uptime_s"], h["rx_crc"], h["rx_filtered"], h["faults"]) == (123456, 7, 9, 2)
    st = mesh[1].info()["stats"]
    assert (h["tx"], h["acked"], h["retx"], h["rtt_samples"], h["rtt_avg_ms"]) == (st.tx_frames, st.acked, st.retx,
                                                                                 st.rtt_samples, st.rtt_avg_ms)


def test_health_rejects_wrong_length():
    from gateway.receiver.report import encode_health_report
    raw = encode_health_report(1, rtt_avg_ms=300)
    assert decode_report(raw)["health"]["rtt_avg_ms"] == 300
    with pytest.raises(ValueError):
        decode_report(raw[:-1])
