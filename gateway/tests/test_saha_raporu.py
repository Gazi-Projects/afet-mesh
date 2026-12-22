"""Saha raporu (tür 4): çözme, konum dönüşümü, hareketsizlik alarmı, eski veritabanı geçişi, uzak sunucu."""
import os
import sqlite3
import sys
import tempfile

import pytest

from gateway.receiver.db import Database
from gateway.receiver.report import decode_report, encode_field_report, encode_report, KIND_FIELD
from gateway.receiver.service import Gateway
from sim.packet import PacketType
from sim.security import PersistentCounter, Sender
from sim.wire import encode

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "remote-server"))
import server  # noqa: E402

KEY = bytes(range(16))  # yalnızca test anahtarı
LAT, LON = 40_000_000, 32_000_000  # 40.0, 32.0 derece (mikroderece)


def make():
    db = Database()
    return db, Gateway(db, KEY), Sender(5, KEY, PersistentCounter({}, block=64))


def frame(node, payload):
    return encode(node.seal(1, 1, PacketType.DATA, payload))


def test_decode_full_report():
    r = decode_report(encode_field_report(7, LAT, LON, 8, 12, 90, 5012, -45))
    assert r["kind"] == KIND_FIELD and r["battery"] is None and r["code"] == 7
    assert (r["lat"], r["lon"], r["sats"], r["hdop"]) == (40.0, 32.0, 8, 1.2)
    assert (r["still_s"], r["bus_mv"], r["cur_ma"]) == (90, 5012, -45)


def test_decode_without_sensors():
    r = decode_report(encode_field_report(1))
    assert r["lat"] is None and r["still_s"] is None and r["bus_mv"] is None and r["flags"] == 0


def test_decode_rejects_bad():
    good = encode_field_report(1, LAT, LON, 8, 12, 90, 5012, 10)
    with pytest.raises(ValueError):
        decode_report(good[:-1])
    with pytest.raises(ValueError):
        decode_report(good[:-1] + b"\x80")  # bilinmeyen bayrak
    bad_pos = encode_field_report(1, 95_000_000, LON)
    with pytest.raises(ValueError):
        decode_report(bad_pos)


def test_legacy_report_still_works():
    r = decode_report(encode_report(1, 10, -20, 77, 3, "x"))
    assert (r["x"], r["y"], r["battery"], r["lat"]) == (10, -20, 77, None)


def test_gateway_stores_position_and_converts_to_meters():
    db, gw, node = make()
    gw.set_origin(40.0, 32.0)
    # 0.001 derece kuzey ≈ 110.6 m, 0.001 derece doğu ≈ 85.3 m (enlem 40)
    gw.on_frame(frame(node, encode_field_report(1, LAT + 1000, LON + 1000, 7, 10, 20, 5000, 120)), rssi=-80)
    n = db.nodes()[0]
    assert (n["lat"], n["lon"], n["sats"]) == (40.001, 32.001, 7)
    assert (n["x"], n["y"]) == (85, 111)
    assert n["battery"] is None and n["bus_mv"] == 5000 and n["cur_ma"] == 120 and n["still_s"] == 20
    m = db.messages()[0]
    assert m["lat"] == 40.001 and m["kind"] == KIND_FIELD


def test_first_fix_becomes_origin_when_not_set():
    db, gw, node = make()
    gw.on_frame(frame(node, encode_field_report(1, LAT, LON, 6, 10)), rssi=-80)
    n = db.nodes()[0]
    assert (n["x"], n["y"]) == (0, 0)


def test_last_position_kept_when_fix_lost():
    db, gw, node = make()
    gw.set_origin(40.0, 32.0)
    gw.on_frame(frame(node, encode_field_report(1, LAT + 1000, LON, 7, 10, 5, 5000, 100)), rssi=-80)
    gw.on_frame(frame(node, encode_field_report(2, still_s=6, bus_mv=5000, cur_ma=100)), rssi=-80)
    n = db.nodes()[0]
    assert n["lat"] == 40.001 and n["y"] == 111 and n["still_s"] == 6


def test_still_alarm_once_until_movement():
    db, gw, node = make()
    for i, still in enumerate([100, 300, 400, 500]):
        gw.on_frame(frame(node, encode_field_report(i, still_s=still)), rssi=-80)
    assert [a["kind"] for a in db.alarms()] == ["hareketsiz"]
    gw.on_frame(frame(node, encode_field_report(10, still_s=2)), rssi=-80)
    gw.on_frame(frame(node, encode_field_report(11, still_s=310)), rssi=-80)
    assert [a["kind"] for a in db.alarms()].count("hareketsiz") == 2


def test_old_database_is_migrated():
    path = os.path.join(tempfile.mkdtemp(), "eski.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE nodes (node_id INTEGER PRIMARY KEY, first_seen REAL NOT NULL, last_seen REAL NOT NULL, "
              "last_rssi REAL, x INTEGER, y INTEGER, battery INTEGER, last_kind INTEGER, "
              "msg_count INTEGER NOT NULL DEFAULT 0, hello_count INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT NOT NULL UNIQUE, src INTEGER NOT NULL, "
              "counter INTEGER NOT NULL, received_at REAL NOT NULL, kind INTEGER NOT NULL, x INTEGER, y INTEGER, "
              "battery INTEGER, code INTEGER, text TEXT, rssi REAL)")
    c.execute("INSERT INTO nodes(node_id, first_seen, last_seen, battery) VALUES (2, 1, 2, 90)")
    c.commit()
    c.close()
    db = Database(path)
    assert db.nodes()[0]["battery"] == 90 and db.nodes()[0]["lat"] is None
    gw = Gateway(db, KEY)
    node = Sender(2, KEY, PersistentCounter({}, block=64))
    gw.on_frame(frame(node, encode_field_report(1, LAT, LON, 5, 10)), rssi=-80)
    assert db.nodes()[0]["lat"] == 40.0
    db.conn.close()


def test_bridge_queue_and_remote_server_accept_field_report():
    from fastapi.testclient import TestClient
    db, gw, node = make()
    gw.on_frame(frame(node, encode_field_report(1, LAT, LON, 5, 10, 30, 5000, 100)), rssi=-80)
    row = db.pending(10)[0]
    body = row["body"]
    assert body["lat"] == 40.0 and body["battery"] is None
    app = server.create_app(api_key="k")
    r = TestClient(app).post("/ingest", json={"gateway": "gw-1", "messages": [body]}, headers={"x-api-key": "k"})
    assert r.status_code == 200


def test_calibration_flag_accepted():
    import struct
    from gateway.receiver.report import FIELD_FORMAT, KIND_FIELD, FLAG_CAL, FLAG_IMU
    raw = struct.pack(FIELD_FORMAT, KIND_FIELD, 0, 0, 255, 1, 0, 0, 0, 0, 12, 0, 0, FLAG_IMU | FLAG_CAL)
    assert decode_report(raw)["flags"] == FLAG_IMU | FLAG_CAL


def test_queued_flag_marks_report_delayed_and_health_wdt_bit():
    import struct
    from gateway.receiver.report import FIELD_FORMAT, KIND_FIELD, FLAG_IMU, FLAG_QUEUED, encode_health_report
    raw = struct.pack(FIELD_FORMAT, KIND_FIELD, 0, 0, 255, 1, 0, 0, 0, 0, 12, 0, 0, FLAG_IMU | FLAG_QUEUED)
    assert decode_report(raw)["delayed"] == 1
    assert decode_report(encode_field_report(1, still_s=4))["delayed"] == 0
    h = decode_report(encode_health_report(1, faults=0x80 | 3))["health"]
    assert (h["faults"], h["wdt_reset"]) == (3, 1)


def test_clock_warning_when_pi_clock_behind():
    from gateway.radio.run import clock_warning
    db = Database()
    assert clock_warning(db, 1000.0) is None  # kayıt yok
    gw = Gateway(db, KEY, clock=lambda: 5000.0)
    node = Sender(2, KEY, PersistentCounter({}, block=64))
    gw.on_frame(encode(node.seal(1, 1, PacketType.DATA, encode_field_report(1, still_s=2))), rssi=-70)
    assert clock_warning(db, 5030.0) is None   # saat ileride veya yakın
    assert "geride" in clock_warning(db, 1000.0)  # saat 4000 sn geride
