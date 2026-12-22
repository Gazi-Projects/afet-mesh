"""Gateway: komşu raporu (tür 5) veritabanına bağlantı ölçümü olarak yazılır."""
from fastapi.testclient import TestClient

from gateway.dashboard.app import create_app
from gateway.receiver.db import Database
from gateway.receiver.report import encode_neigh_report
from gateway.receiver.service import Gateway
from sim.packet import PacketType
from sim.security import PersistentCounter, Sender
from sim.wire import encode

KEY = bytes(range(16))  # yalnızca test anahtarı


def test_links_stored_and_exposed():
    db = Database()
    gw = Gateway(db, KEY)
    node = Sender(3, KEY, PersistentCounter({}, block=64))
    for code, rssi in ((1, -90), (2, -92)):
        f = encode(node.seal(1, 1, PacketType.DATA, encode_neigh_report(code, [(2, rssi, 5.0, 10), (1, -70, None, 3)])))
        assert gw.on_frame(f, rssi=-71)  # ACK döner
    assert len(db.link_samples(src=3, nbr=2)) == 2
    latest = {(l["src"], l["nbr"]): l for l in db.links_latest()}
    assert latest[(3, 2)]["rssi"] == -92 and latest[(3, 2)]["snr"] == 5.0 and latest[(3, 1)]["snr"] is None
    client = TestClient(create_app(db))
    assert {(l["src"], l["nbr"]) for l in client.get("/api/links").json()} == {(3, 2), (3, 1)}


def test_neighbor_report_does_not_overwrite_last_kind():
    db = Database()
    gw = Gateway(db, KEY)
    node = Sender(3, KEY, PersistentCounter({}, block=64))
    from gateway.receiver.report import KIND_FIELD, encode_field_report
    gw.on_frame(encode(node.seal(1, 1, PacketType.DATA, encode_field_report(1, still_s=5))), rssi=-70)
    gw.on_frame(encode(node.seal(1, 1, PacketType.DATA, encode_neigh_report(2, [(1, -70, None, 3)]))), rssi=-70)
    assert db.nodes()[0]["last_kind"] == KIND_FIELD
