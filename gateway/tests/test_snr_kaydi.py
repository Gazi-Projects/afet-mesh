"""Gateway doğrudan aldığı karelerin SNR'ını kaydeder."""
import os
import sqlite3
import tempfile
from dataclasses import replace

from gateway.receiver.db import Database
from gateway.receiver.report import encode_field_report
from gateway.receiver.service import Gateway
from sim.packet import PacketType
from sim.security import PersistentCounter, Sender
from sim.wire import encode

KEY = bytes(range(16))  # yalnızca test anahtarı


def test_snr_saved_for_hello_and_data():
    db = Database()
    gw = Gateway(db, KEY)
    node = Sender(4, KEY, PersistentCounter({}, block=64))
    gw.on_frame(encode(node.seal(1, 1, PacketType.HELLO, b"", ttl=1)), rssi=-80, snr=7.5)
    assert db.nodes()[0]["last_snr"] == 7.5
    gw.on_frame(encode(node.seal(1, 1, PacketType.DATA, encode_field_report(1, still_s=3))), rssi=-82, snr=6.25)
    assert db.nodes()[0]["last_snr"] == 6.25
    m = db.messages()[0]
    assert m["rssi"] == -82 and m["snr"] == 6.25


def test_snr_optional_and_not_overwritten_by_none():
    db = Database()
    gw = Gateway(db, KEY)
    node = Sender(4, KEY, PersistentCounter({}, block=64))
    gw.on_frame(encode(node.seal(1, 1, PacketType.HELLO, b"", ttl=1)), rssi=-80, snr=5.0)
    gw.on_frame(encode(node.seal(1, 1, PacketType.HELLO, b"", ttl=1)), rssi=-81)  # sahte radyo: SNR yok
    assert db.nodes()[0]["last_snr"] == 5.0


def test_old_database_gets_snr_columns():
    path = os.path.join(tempfile.mkdtemp(), "eski.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE nodes (node_id INTEGER PRIMARY KEY, first_seen REAL NOT NULL, last_seen REAL NOT NULL, "
              "last_rssi REAL, x INTEGER, y INTEGER, battery INTEGER, last_kind INTEGER, "
              "msg_count INTEGER NOT NULL DEFAULT 0, hello_count INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT NOT NULL UNIQUE, src INTEGER NOT NULL, "
              "counter INTEGER NOT NULL, received_at REAL NOT NULL, kind INTEGER NOT NULL, x INTEGER, y INTEGER, "
              "battery INTEGER, code INTEGER, text TEXT, rssi REAL)")
    c.commit()
    c.close()
    db = Database(path)
    gw = Gateway(db, KEY)
    node = Sender(2, KEY, PersistentCounter({}, block=64))
    gw.on_frame(encode(node.seal(1, 1, PacketType.DATA, encode_field_report(1, still_s=3))), rssi=-70, snr=9.0)
    assert db.messages()[0]["snr"] == 9.0
    db.conn.close()


def test_last_hop_saved_for_direct_and_relayed():
    db = Database()
    gw = Gateway(db, KEY)
    n2 = Sender(2, KEY, PersistentCounter({}, block=64))
    n3 = Sender(3, KEY, PersistentCounter({}, block=64))
    rep = encode_field_report(1, still_s=3)
    gw.on_frame(encode(n2.seal(1, 1, PacketType.DATA, rep)), rssi=-60)  # doğrudan: son sekme kaynakla aynı
    gw.on_frame(encode(replace(n3.seal(1, 1, PacketType.DATA, rep), last_hop=4)), rssi=-70)  # düğüm 4 iletti
    hops = {m["src"]: m["last_hop"] for m in db.messages()}
    assert hops == {2: 2, 3: 4}
