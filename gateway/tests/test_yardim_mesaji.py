from fastapi.testclient import TestClient

from gateway.dashboard.app import create_app
from gateway.receiver.db import Database
from gateway.receiver.report import HELP_CODES, decode_report, encode_help_report
import pytest


def test_yardim_kodlama_cozme():
    raw = encode_help_report(4, 3, 39_925_000, 32_850_000, True, "2. kat")
    r = decode_report(raw)
    assert r["kind"] == 7 and r["code"] == 4 and r["people"] == 3
    assert r["text"] == "2. kat" and r["node_pos"] is True
    assert abs(r["lat"] - 39.925) < 1e-6 and abs(r["lon"] - 32.85) < 1e-6


def test_yardim_konumsuz():
    r = decode_report(encode_help_report(1, 1))
    assert r["lat"] is None and r["lon"] is None and r["node_pos"] is False


def test_yardim_metin_24_bayta_kesilir():
    r = decode_report(encode_help_report(2, 1, text="a" * 40))
    assert len(r["text"].encode()) == 24


def test_yardim_gecersiz_kod_ve_konum():
    with pytest.raises(ValueError):
        decode_report(encode_help_report(99, 1))
    with pytest.raises(ValueError):
        decode_report(encode_help_report(2, 1, 95_000_000, 0))
    with pytest.raises(ValueError):
        decode_report(bytes([7, 1]))


def _client():
    t = [1000.0]
    db = Database(":memory:")
    app = create_app(db, clock=lambda: t[0], portal=True)
    return TestClient(app), db, t


def test_portal_mesaji_veritabanina_yazilir():
    c, db, _ = _client()
    r = c.post("/api/yardim", json={"code": 3, "people": 2, "text": "mavi bina", "lat": 39.9, "lon": 32.8})
    assert r.status_code == 200
    m = db.messages(1)[0]
    assert m["kind"] == 7 and m["code"] == 3 and m["people"] == 2 and m["text"] == "mavi bina"
    assert abs(m["lat"] - 39.9) < 1e-6
    assert c.get("/yardim").status_code == 200


def test_portal_dogrulama_ve_sinir():
    c, db, t = _client()
    assert c.post("/api/yardim", json={"code": 99}).status_code == 422
    assert c.post("/api/yardim", json={"code": 2, "people": 0}).status_code == 422
    assert c.post("/api/yardim", json={"code": 2, "text": "ğ" * 20}).status_code == 422  # 40 bayt
    assert c.post("/api/yardim", json={"code": 2}).status_code == 200
    assert c.post("/api/yardim", json={"code": 2}).status_code == 429  # 30 sn dolmadı
    t[0] += 31
    assert c.post("/api/yardim", json={"code": 2}).status_code == 200
    assert db.message_count() == 2


def test_portal_kapaliyken_uc_nokta_yok():
    app = create_app(Database(":memory:"))
    assert TestClient(app).post("/api/yardim", json={"code": 2}).status_code in (404, 405)
