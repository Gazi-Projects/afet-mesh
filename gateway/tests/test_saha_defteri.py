import os
import sys

from fastapi.testclient import TestClient

from gateway.dashboard.app import create_app
from gateway.receiver.db import Database

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
import saha_analiz  # noqa: E402


def _client(saha=True):
    t = [5000.0]
    db = Database(":memory:")
    return TestClient(create_app(db, clock=lambda: t[0], saha=saha)), db, t


def test_kapaliyken_uc_noktalar_yok():
    c, _, _ = _client(saha=False)
    assert c.get("/saha").status_code == 404
    assert c.post("/api/saha", json={"kind": "not", "note": "x"}).status_code in (404, 405)


def test_kayit_ve_liste():
    c, db, t = _client()
    r = c.post("/api/saha", json={"kind": "durak", "node": 2, "dist_m": 250, "lat": 39.9, "lon": 32.8, "note": "açık alan"})
    assert r.status_code == 200 and r.json()["ts"] == 5000.0
    t[0] += 10
    c.post("/api/saha", json={"kind": "role_kesildi", "node": 3})
    j = c.get("/api/saha").json()
    assert [n["kind"] for n in j["notes"]] == ["role_kesildi", "durak"]  # en yeni başta
    assert j["notes"][1]["dist_m"] == 250 and j["now"] == 5010.0
    assert "role_kesildi" in j["kinds"]
    assert c.get("/saha").status_code == 200


def test_gecersiz_girdiler_reddedilir():
    c, _, _ = _client()
    bad = [{"kind": "bilinmeyen"}, {"kind": "role_kesildi"}, {"kind": "durak", "node": 99, "dist_m": 1},
           {"kind": "durak", "node": 2, "dist_m": -5}, {"kind": "not", "lat": 39.9},
           {"kind": "not", "lat": 95.0, "lon": 0.0}, {"kind": "not", "note": "x" * 201}]
    for b in bad:
        assert c.post("/api/saha", json=b).status_code == 422, b
    assert c.get("/api/saha").json()["notes"] == []


def _msg(db, uid, src, ts, rssi, delayed=0):
    db.conn.execute("INSERT INTO messages(uid, src, counter, received_at, kind, rssi, delayed) VALUES (?,?,?,?,4,?,?)",
                    (uid, src, 0, ts, rssi, delayed))
    db.conn.commit()


def test_analiz_durak_ve_iyilesme(tmp_path):
    path = str(tmp_path / "saha.db")
    db = Database(path)
    # uzak düğüm 3 her 15 sn rapor yolluyor; röle 2 t=1000'de kesilir, 1060'ta geri takılır
    for i, ts in enumerate([940, 955, 970, 985, 1000]):
        _msg(db, f"a{i}", 3, ts, -90)
    for i, ts in enumerate([1072, 1073, 1090]):  # kesinti boyunca rapor yok; yol 1072'de döndü (1072 kuyruktan geç gelen)
        _msg(db, f"b{i}", 3, ts, -92, delayed=1 if ts == 1072 else 0)
    db.add_field_note(900, "durak", 3, 250, None, None, "açık")
    db.add_field_note(1000, "role_kesildi", 2)
    db.add_field_note(1060, "role_takildi", 2)
    out = saha_analiz.field_summary(path)
    assert "düğüm 3, 250 m" in out and "RSSI ort" in out
    assert "kesmeden sonra ilk rapor 72 sn sonra" in out
    assert "iyileşme süresi" in out and "12 sn sonra" in out


def test_analiz_defter_yoksa_bos(tmp_path):
    path = str(tmp_path / "bos.db")
    conn = __import__("sqlite3").connect(path)
    conn.execute("CREATE TABLE x(a)")
    conn.commit()
    conn.close()
    assert saha_analiz.field_summary(path) == ""


def test_harita_uc_noktalari():
    c, db, _ = _client(saha=False)
    assert c.get("/api/origin").json() is None
    db.kv_set("origin_lat", "39.925")
    db.kv_set("origin_lon", "32.85")
    assert c.get("/api/origin").json() == {"lat": 39.925, "lon": 32.85}
    html = c.get("/").text
    assert 'id="geomap"' in html and "Gerçek harita" in html and "protomaps-leaflet.js" in html


def test_pmtiles_range(tmp_path, monkeypatch):
    import gateway.dashboard.app as dash
    f = tmp_path / "harita.pmtiles"
    f.write_bytes(bytes(range(256)) * 4)  # 1024 bayt
    c, _, _ = _client(saha=False)
    monkeypatch.setattr(dash, "PMTILES_PATH", str(tmp_path / "yok.pmtiles"))
    assert c.head("/harita.pmtiles").status_code == 404  # dosya yok
    monkeypatch.setattr(dash, "PMTILES_PATH", str(f))
    h = c.head("/harita.pmtiles")
    assert h.status_code == 200 and h.headers["content-length"] == "1024" and h.headers["accept-ranges"] == "bytes"
    r = c.get("/harita.pmtiles", headers={"Range": "bytes=10-19"})
    assert r.status_code == 206 and r.content == bytes(range(10, 20)) and r.headers["content-range"] == "bytes 10-19/1024"
    r = c.get("/harita.pmtiles", headers={"Range": "bytes=1000-"})
    assert r.status_code == 206 and len(r.content) == 24
    r = c.get("/harita.pmtiles", headers={"Range": "bytes=-16"})
    assert r.status_code == 206 and r.content == (bytes(range(256)) * 4)[-16:]
    assert c.get("/harita.pmtiles", headers={"Range": "bytes=2000-3000"}).status_code == 416
    assert c.get("/harita.pmtiles", headers={"Range": "kotu"}).status_code == 416
    assert len(c.get("/harita.pmtiles").content) == 1024
