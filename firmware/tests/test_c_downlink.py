"""Ekip yanıtı (aşağı yön) ve çağrı dinleme: Python gateway + C düğümleri, simüle radyo."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import c_api  # noqa: E402
import c_mesh  # noqa: E402
from c_mesh import CNode  # noqa: E402

from gateway.receiver.db import Database  # noqa: E402
from gateway.receiver.report import encode_help_report  # noqa: E402
from gateway.receiver.service import Gateway  # noqa: E402
from sim.engine import Simulator  # noqa: E402
from sim.mesh_sim import Node  # noqa: E402
from sim.radio import Radio  # noqa: E402
from sim.wire import decode, encode  # noqa: E402

KEY = bytes(range(16))  # yalnızca test anahtarı
CHAIN = [(0, 0), (900, 0), (1800, 0), (2700, 0)]  # gateway=1, düğümler 2, 3, 4; komşu arası 900 m


@pytest.fixture(scope="module")
def L(lib):
    c_api.setup(lib)
    return c_mesh.setup_node_api(lib)


class Adapter:
    """GatewayAdapter + gateway radyosunun her yarım saniyede yaptığı yanıt kuyruğu taraması."""

    def __init__(self, sim, radio, node, db):
        self.sim, self.radio, self.node, self.db = sim, radio, node, db
        self.gw = Gateway(db, KEY, clock=lambda: sim.now)
        radio.attach(node.node_id, self.on_air)
        sim.schedule(0.5, self.hello)
        sim.schedule(0.5, self.pump)

    def on_air(self, packet, rssi):
        for ack in self.gw.on_frame(encode(packet), rssi):
            self.radio.transmit(self.node, decode(ack))

    def hello(self):
        self.radio.transmit(self.node, decode(self.gw.hello_frame()))
        self.sim.schedule(5.0, self.hello)

    def pump(self):
        for f in self.gw.poll_replies() + self.gw.down_tick():
            self.radio.transmit(self.node, decode(f))
        self.sim.schedule(0.5, self.pump)


def build(L, seed=1):
    sim = Simulator()
    nodes = [Node(i + 1, x, y, is_gateway=(i == 0)) for i, (x, y) in enumerate(CHAIN)]
    radio = Radio(sim, nodes, seed=seed)
    db = Database()
    gw = Adapter(sim, radio, nodes[0], db)
    cnodes = [CNode(L, n, sim, radio, KEY, seed) for n in nodes[1:]]
    sim.run(until=40)
    return sim, db, gw, cnodes


def help_payload(code=2, people=1, text="", lat=39.9, lon=32.8):
    return encode_help_report(code, people, round(lat * 1e6), round(lon * 1e6), True, text)


def test_reply_reaches_far_node_through_relays_and_acks_stop_retries(L):
    sim, db, gw, (n2, n3, n4) = build(L)
    n4.send_data(help_payload(3, 2, "mavi bina"))
    sim.run(until=sim.now + 10)
    rid = db.add_reply(sim.now, 4, 2, eta_min=15)
    sim.run(until=sim.now + 15)
    assert n4.downlinks and n4.downlinks[0][0] == bytes([8, 2, 15, 0])
    assert n2.downlinks == [] and n3.downlinks == []           # röleler yanıtı kendi sanmaz
    row = next(r for r in db.replies() if r["id"] == rid)
    assert row["status"] == "sent"
    assert all(c.info()["stats"].drop_security == 0 for c in (n2, n3, n4))


def test_reply_to_unknown_node_fails_without_transmitting(L):
    sim, db, gw, cnodes = build(L)
    rid = db.add_reply(sim.now, 9, 2)
    sim.run(until=sim.now + 3)
    row = next(r for r in db.replies() if r["id"] == rid)
    assert row["status"] == "failed" and "yol" in row["detail"]
    assert all(c.downlinks == [] for c in cnodes)


def test_free_text_reply_and_replay_is_ignored(L):
    sim, db, gw, (n2, n3, n4) = build(L)
    n3.send_data(help_payload(2))
    sim.run(until=sim.now + 8)
    db.add_reply(sim.now, 3, 7, text="Çadır yakınında")
    sim.run(until=sim.now + 10)
    assert len(n3.downlinks) == 1
    assert n3.downlinks[0][0] == bytes([8, 7, 0, 0]) + "Çadır yakınında".encode()
    frame = next(iter(gw.gw.down_pending.values()), None)       # ACK gelince temizlenmiş olabilir
    assert frame is None
    # aynı kareyi yeniden oynat: sayaç eski, ikinci kez teslim edilmemeli
    sent = []
    orig = gw.radio.transmit
    gw.radio.transmit = lambda node, p: (sent.append(p), orig(node, p))
    db.add_reply(sim.now, 3, 1)
    sim.run(until=sim.now + 6)
    assert len(n3.downlinks) == 2
    first = [p for p in sent if p.src == 254][0]
    n3.inject(encode(first))
    assert len(n3.downlinks) == 2


def test_unacknowledged_reply_is_retried_then_fails(L):
    sim, db, gw, (n2, n3, n4) = build(L)
    n4.send_data(help_payload(2))
    sim.run(until=sim.now + 8)                  # gateway düğüm 4'e giden geri yolu (son sekme 2) öğrendi
    n2.kill()                                   # ilk sekme susar: ACK gelmez
    sent = []
    orig = gw.radio.transmit
    gw.radio.transmit = lambda node, p: (sent.append(p), orig(node, p))
    rid = db.add_reply(sim.now, 4, 2)
    sim.run(until=sim.now + 15)
    row = next(r for r in db.replies() if r["id"] == rid)
    assert row["status"] == "failed" and "ilk sekme" in row["detail"]
    assert len([p for p in sent if p.src == 254]) == 4        # ilk gönderim + 3 yeniden deneme
    assert n4.downlinks == []


def test_nodes_overhear_neighbours_help_calls_without_breaking_delivery(L):
    sim, db, gw, (n2, n3, n4) = build(L)
    n3.send_data(help_payload(4, 2, "enkaz"))
    sim.run(until=sim.now + 10)
    # düğüm 4, düğüm 3'ün düğüm 2'ye giden karesini yalnızca duyar (next_hop 2)
    heard = [(s, p) for s, p, c, t in n4.overheard if s == 3]
    assert heard and heard[0][1][:2] == bytes([7, 4])
    # düğüm 2 kare kendisine geldiği için aktarırken de çağrıyı görür
    assert any(s == 3 and p[:2] == bytes([7, 4]) for s, p, c, t in n2.overheard)
    # dinleme durumu bozmadı: gateway çağrıyı aldı, güvenlik düşüşü yok
    assert [m["text"] for m in db.messages(10) if m["kind"] == 7] == ["enkaz"]
    assert all(c.info()["stats"].drop_security == 0 for c in (n2, n3, n4))
