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


def test_gateway_ag_uzerinden_gelen_yardim_mesaji():
    """Düğümden gelen şifreli tür 7 karesi: çözülür, kaydedilir, köprü kuyruğuna girer."""
    from gateway.receiver.report import encode_help_report
    from gateway.receiver.service import Gateway
    from sim.packet import PacketType
    from sim.security import PersistentCounter, Sender
    from sim.wire import encode

    key = bytes(range(16))  # yalnızca test anahtarı
    t = [1000.0]
    db = Database()
    gw = Gateway(db, key, clock=lambda: t[0])
    node = Sender(3, key, PersistentCounter({}, block=64))
    gw.set_origin(39.9, 32.8)
    raw = encode(node.seal(1, 1, PacketType.DATA, encode_help_report(4, 2, 39_900_500, 32_800_500, True, "enkaz")))
    assert gw.on_frame(raw, rssi=-80)  # ACK gider
    m = db.messages(1)[0]
    assert (m["kind"], m["code"], m["people"], m["node_pos"], m["text"]) == (7, 4, 2, 1, "enkaz")
    assert m["x"] is not None and m["y"] is not None  # konum panel düzlemine çevrildi
    assert db.pending_count() == 1  # uzak sunucuya iletilmek üzere kuyrukta


def test_cihaz_kodlari_cozulur_ama_portal_kabul_etmez():
    from gateway.dashboard.app import HELP_CODES as portal_codes
    from gateway.receiver.report import DEVICE_HELP_CODES, decode_report, encode_help_report

    for code in DEVICE_HELP_CODES:
        r = decode_report(encode_help_report(code, 1, 39_900_000, 32_800_000, node_pos=True))
        assert r["code"] == code and r["node_pos"]
        assert code not in portal_codes  # web/portal üzerinden sessiz alarm veya check-in uydurulamaz
    import pytest
    with pytest.raises(ValueError):
        decode_report(encode_help_report(10))


def test_esp_uyumlu_uc_noktalar():
    """Afetzede sayfası düğümdeki ESP8266 ile aynı /gonder, /durum, /yol uç noktalarını kullanır."""
    c, db, t = _client()
    assert c.get("/yol").json() == {"stm": 1, "yol": 1, "bekleyen": 0}
    assert "Gönder" in c.get("/yardim").text
    r = c.post("/gonder", content="kod=3&kisi=2&not=mavi+bina&lat=39.9&lon=32.8",
               headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert c.get("/durum", params={"seq": r.json()["seq"]}).json() == {"durum": 2}
    m = db.messages(1)[0]
    assert m["code"] == 3 and m["people"] == 2 and m["text"] == "mavi bina"
    # 30 sn dolmadan ikinci mesaj: sayfanın okuduğu "hata" alanı gelir
    r2 = c.post("/gonder", content="kod=2&kisi=1", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r2.status_code == 429 and r2.json()["ok"] is False and "hata" in r2.json()
    t[0] += 31
    assert c.post("/gonder", content="kod=9&kisi=1",
                  headers={"Content-Type": "application/x-www-form-urlencoded"}).status_code == 422
    assert c.post("/gonder", content="kisi=1", headers={"Content-Type": "application/x-www-form-urlencoded"}).status_code == 422
