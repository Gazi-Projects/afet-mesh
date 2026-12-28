"""scripts/saha_analiz.py: mesafe, kayıp ve yol kaybı uydurması."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "gateway", "tests"))
import saha_analiz as sa  # noqa: E402

from gateway.receiver.db import Database  # noqa: E402

LAT0, LON0 = 40.0, 32.0


def north_lat(m):
    return LAT0 + m / 110_574.0


def make_db(tmp_path, rows):
    """rows: (düğüm, kod, mesafe_m, rssi)"""
    path = str(tmp_path / "t.db")
    db = Database(path)
    db.kv_set("origin_lat", repr(LAT0))
    db.kv_set("origin_lon", repr(LON0))
    for i, (src, code, dist, rssi) in enumerate(rows):
        db.insert_message(f"{src}:{i}", src, i, 1000.0 + i, {"kind": 4, "x": None, "y": None, "battery": None, "code": code,
                          "text": "", "lat": north_lat(dist), "lon": LON0, "sats": 7, "still_s": 0, "bus_mv": 5000, "cur_ma": 0},
                          rssi)
    db.conn.close()
    return path


def test_haversine():
    assert sa.haversine_m(40.0, 32.0, 40.0 + 1 / 110_574.0 * 500, 32.0) == pytest.approx(500, rel=0.01)


def test_loss_from_code_gaps_and_wraparound(tmp_path):
    rows = [(2, 254, 50, -60), (2, 255, 60, -61), (2, 2, 150, -80), (2, 3, 160, -81)]  # 0 ve 1 kayıp (sarma)
    samples, _ = sa.load_samples(make_db(tmp_path, rows))
    assert [s["lost"] for s in samples] == [0, 0, 2, 0]
    b = {r["alt_m"]: r for r in sa.buckets(samples, 100)}
    assert (b[0]["alinan"], b[0]["kayip"]) == (2, 0) and b[0]["pdr"] == 1.0
    assert (b[100]["alinan"], b[100]["kayip"]) == (2, 2) and b[100]["pdr"] == 0.5


def test_restart_not_counted_as_loss(tmp_path):
    rows = [(2, 200, 50, -60), (2, 3, 60, -61)]  # fark 59 > 40: yeniden başlama
    samples, _ = sa.load_samples(make_db(tmp_path, rows))
    assert [s["lost"] for s in samples] == [0, 0]


def test_fit_recovers_exponent(tmp_path):
    rows = []
    for i, d in enumerate([20, 40, 80, 160, 320, 640, 40, 160]):
        rssi = 10 - 30.0 - 10 * 3.0 * math.log10(d)  # n = 3, 1 m kaybı 30 dB
        rows.append((2, i, d, round(rssi, 1)))
    samples, _ = sa.load_samples(make_db(tmp_path, rows))
    n, pl0 = sa.fit_path_loss(samples)
    assert n == pytest.approx(3.0, abs=0.05) and pl0 == pytest.approx(30.0, abs=1.0)


def test_fit_needs_distance_spread(tmp_path):
    rows = [(2, i, 100, -70) for i in range(8)]
    samples, _ = sa.load_samples(make_db(tmp_path, rows))
    assert sa.fit_path_loss(samples) is None


def test_save_writes_files(tmp_path, monkeypatch):
    monkeypatch.setattr(sa, "ROOT", str(tmp_path))
    os.makedirs(tmp_path / "docs" / "olcumler" / "veri")
    os.makedirs(tmp_path / "docs" / "olcumler" / "grafikler")
    rows = [(2, i, d, -50 - i * 3) for i, d in enumerate([20, 80, 150, 300, 500, 700])]
    samples, origin = sa.load_samples(make_db(tmp_path, rows))
    veri, grafik = sa.save("deneme", samples, 100)
    assert os.path.getsize(veri) > 0 and os.path.getsize(grafik) > 0
    assert "en uzak" in sa.summary(samples, origin, 100)


def test_health_summary(tmp_path):
    from gateway.receiver.report import encode_health_report, decode_report
    db_path = make_db(tmp_path, [(2, 1, 50, -60)])
    db = Database(db_path)
    h = decode_report(encode_health_report(1, uptime_s=500, rtt_avg_ms=900, rtt_max_ms=2100, rtt_samples=8, tx=50,
                                           acked=40, retx=10, drop_retry=2))["health"]
    db.add_health(1000.0, 2, h)
    db.conn.close()
    text = sa.health_summary(db_path)
    assert "düğüm 2" in text and "0.95" in text and "0.20" in text and "RTT ort 900 ms" in text


def test_snr_in_buckets(tmp_path):
    path = make_db(tmp_path, [(2, 1, 50, -60), (2, 2, 60, -62), (2, 3, 250, -90)])
    import sqlite3
    c = sqlite3.connect(path)
    c.executemany("UPDATE messages SET snr=? WHERE uid=?", [(9.0, "2:0"), (7.0, "2:1"), (-4.0, "2:2")])
    c.commit()
    c.close()
    samples, _ = sa.load_samples(path)
    b = {r["alt_m"]: r for r in sa.buckets(samples, 100)}
    assert b[0]["snr_ort"] == 8.0 and b[200]["snr_ort"] == -4.0


def test_delayed_reports_excluded(tmp_path):
    path = make_db(tmp_path, [(2, 1, 50, -60), (2, 2, 60, -61), (2, 3, 70, -62)])
    import sqlite3
    c = sqlite3.connect(path)
    c.execute("UPDATE messages SET delayed=1 WHERE uid='2:1'")
    c.commit()
    c.close()
    samples, _ = sa.load_samples(path)
    assert len(samples) == 2


def test_route_summary_shows_hop_change(tmp_path):
    path = str(tmp_path / "r.db")
    db = Database(path)
    rep = {"kind": 1, "x": None, "y": None, "battery": None, "code": 0, "text": ""}
    # düğüm 3 önce düğüm 4 üzerinden, sonra düğüm 2 üzerinden gelir; düğüm 2 doğrudan
    for i, (src, hop) in enumerate([(3, 4), (3, 4), (2, 2), (3, 2), (3, 2)]):
        db.insert_message(f"{src}:{i}", src, i, 1000.0 + i, rep, -70, 8.0, hop)
    db.conn.close()
    out = sa.route_summary(path)
    assert "düğüm 3: düğüm 2 üzerinden: 2, düğüm 4 üzerinden: 2" in out
    assert "düğüm 2: doğrudan: 1" in out
    assert "yol değişti: düğüm 4 -> düğüm 2" in out


def test_route_summary_old_db_without_column(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, src INTEGER, received_at REAL)")
    c.commit()
    c.close()
    assert sa.route_summary(path) == ""
