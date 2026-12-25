import pytest
from fastapi.testclient import TestClient

from gateway.dashboard.app import create_app
from gateway.dashboard.auth import COOKIE, PanelAuth
from gateway.receiver.db import Database

PW = "dogru-parola-123"


def _client(portal=False, saha=False):
    t = [1000.0]
    auth = PanelAuth(PW, clock=lambda: t[0])
    app = create_app(Database(":memory:"), clock=lambda: t[0], portal=portal, saha=saha, auth=auth)
    return TestClient(app, follow_redirects=False), auth, t


def test_kisa_parola_reddedilir():
    with pytest.raises(ValueError):
        PanelAuth("kisa")


def test_girissiz_erisim_kapali():
    c, _, _ = _client(saha=True)
    r = c.get("/")
    assert r.status_code == 303 and r.headers["location"] == "/giris"
    assert c.get("/api/nodes").status_code == 401
    assert c.get("/api/messages").status_code == 401
    assert c.get("/static/app.js").status_code == 303
    assert c.post("/api/saha", json={"kind": "not", "note": "x"}).status_code == 401
    assert c.get("/giris").status_code == 200  # giriş sayfası açık


def test_giris_ve_cikis():
    c, _, _ = _client()
    assert c.post("/api/giris", json={"parola": "yanlis"}).status_code == 401
    r = c.post("/api/giris", json={"parola": PW})
    assert r.status_code == 200 and COOKIE in r.headers["set-cookie"] and "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()
    assert c.get("/api/nodes").status_code == 200
    assert c.get("/").status_code == 200
    c.post("/api/cikis")
    assert c.get("/api/nodes").status_code == 401


def test_cerez_taklidi_ve_sure_dolumu():
    c, auth, t = _client()
    c.cookies.set(COOKIE, "9999999999.abcdef")
    assert c.get("/api/nodes").status_code == 401
    c.cookies.clear()
    c.post("/api/giris", json={"parola": PW})
    assert c.get("/api/nodes").status_code == 200
    t[0] += auth.ttl_s + 1
    assert c.get("/api/nodes").status_code == 401  # 12 saat sonra oturum biter


def test_yanlis_deneme_kilidi():
    c, auth, t = _client()
    for _ in range(auth.max_fail - 1):
        assert c.post("/api/giris", json={"parola": "x" * 9}).status_code == 401
    assert c.post("/api/giris", json={"parola": "x" * 9}).status_code == 429
    assert c.post("/api/giris", json={"parola": PW}).status_code == 429  # kilitliyken doğrusu da kabul edilmez
    t[0] += auth.lock_s + 1
    assert c.post("/api/giris", json={"parola": PW}).status_code == 200


def test_portal_sayfasi_acik_kalir_panel_kapali():
    c, _, _ = _client(portal=True)
    assert c.get("/yardim").status_code == 200
    r = c.post("/api/yardim", json={"code": 2, "people": 1, "text": ""})
    assert r.status_code == 200  # mağdur portal üzerinden yardım isteyebilir
    assert c.get("/api/messages").status_code == 401  # ama panel verisini okuyamaz


def test_parolasiz_calisma_degismedi():
    t = [1000.0]
    c = TestClient(create_app(Database(":memory:"), clock=lambda: t[0]))
    assert c.get("/api/nodes").status_code == 200
