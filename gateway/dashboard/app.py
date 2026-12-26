import json
import os
import re
import threading
import time

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from gateway.dashboard.auth import COOKIE, PanelAuth
from gateway.receiver.report import HELP_CODES, KIND_NAMES, MAX_TEXT, decode_report, encode_help_report

# Saha defteri olay türleri (sayfadaki düğmelerle aynı)
FIELD_KINDS = {"durak": "durak", "role_kesildi": "röle kesildi", "role_takildi": "röle geri takıldı",
               "dugum_acildi": "düğüm açıldı", "dugum_kapandi": "düğüm kapatıldı", "not": "not"}
FIELD_NOTE_MAX = 200

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
PMTILES_PATH = os.environ.get("AFET_HARITA") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "harita.pmtiles")
PMTILES_MAX_CHUNK = 8 * 1024 * 1024
# Afetzedenin gördüğü sayfa: düğümdeki ESP8266 ile aynı dosya (tek kaynak, iki yerde aynı görünüm)
PORTAL_PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "firmware", "esp8266", "portal", "portal_page.html")
ALIVE_S = 60.0
STALE_S = 150.0


def node_status(age):
    if age <= ALIVE_S:
        return "canli"
    if age <= STALE_S:
        return "gecikmis"
    return "kayip"


def build_health(db, now):
    nodes = db.nodes()
    counts = {"canli": 0, "gecikmis": 0, "kayip": 0}
    for n in nodes:
        counts[node_status(now - n["last_seen"])] += 1
    recent = [m for m in db.messages(500) if now - m["received_at"] <= 60.0]
    last = db.messages(1)
    return {"now": now, "nodes_total": len(nodes), **counts,
            "messages_total": db.message_count(), "messages_last_min": len(recent),
            "last_message_age": (now - last[0]["received_at"]) if last else None,
            "rx_stats": db.rx_stats(), "outbox_pending": db.pending_count(), "outbox_sent": db.sent_count(),
            "alarms_last_10min": len([a for a in db.alarms(200) if now - a["ts"] <= 600.0])}


def events_since(db, last_msg, last_alarm):
    """Yeni mesaj ve alarmları (eskiden yeniye) döndürür: (olaylar, yeni_son_mesaj_id, yeni_son_alarm_id)"""
    events = []
    for m in reversed(db.messages(100, after_id=last_msg)):
        last_msg = max(last_msg, m["id"])
        events.append({"type": "message", "data": {**m, "kind_name": KIND_NAMES.get(m["kind"], "?")}})
    for a in reversed(db.alarms(100, after_id=last_alarm)):
        last_alarm = max(last_alarm, a["id"])
        events.append({"type": "alarm", "data": a})
    return events, last_msg, last_alarm


PORTAL_MIN_GAP_S = 30.0  # aynı istemciden iki yardım mesajı arası (radyo duty cycle'ını korur)


class LoginIn(BaseModel):
    parola: str


class AuthMiddleware:
    """Saf ASGI ara katmanı (akışlı yanıtları, örn. SSE, bozmaz). Giriş yapılmamışsa API'ye 401, sayfaya /giris yönlendirmesi verir."""

    def __init__(self, app, auth, public):
        self.app, self.auth, self.public = app, auth, set(public)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in self.public:
            return await self.app(scope, receive, send)
        cookie = ""
        for k, v in scope["headers"]:
            if k == b"cookie":
                for part in v.decode("latin-1").split(";"):
                    name, _, val = part.strip().partition("=")
                    if name == COOKIE:
                        cookie = val
        if self.auth.valid_cookie(cookie):
            return await self.app(scope, receive, send)
        if scope["path"].startswith("/api/") or scope["method"] != "GET":
            resp = JSONResponse({"detail": "giriş gerekli"}, status_code=401)
        else:
            resp = RedirectResponse("/giris", status_code=303)
        await resp(scope, receive, send)


class FieldNoteIn(BaseModel):
    kind: str
    node: int | None = None
    dist_m: float | None = None
    lat: float | None = None
    lon: float | None = None
    note: str = ""


class HelpIn(BaseModel):
    code: int
    people: int = 1
    text: str = ""
    lat: float | None = None
    lon: float | None = None


def create_app(db, clock=time.time, mock=None, portal=False, portal_node=2, saha=False, auth=None):
    """portal=True: telefondan yardım mesajı kabul eden prototip uç noktasını açar.
    Gerçek sistemde bu mesaj ESP8266 -> STM32 -> LoRa yolundan gelir (docs/mesaj-arayuzu.md);
    burada aynı biçim (tür 7) üretilip aynı çözücüden geçirilir."""
    app = FastAPI(title="Afet Mesh gateway paneli")
    last_post = {}

    if auth is not None:
        # Parola koruması: /giris ve giriş API'si açık; portal açıksa mağdurların yardım sayfası da açık kalır.
        public = ["/giris", "/api/giris"] + (["/yardim", "/api/yardim", "/gonder", "/durum", "/yol"] if portal else [])
        app.add_middleware(AuthMiddleware, auth=auth, public=public)

        @app.get("/giris")
        def login_page():
            return FileResponse(os.path.join(STATIC_DIR, "giris.html"))

        @app.post("/api/giris")
        def api_login(body: LoginIn, request: Request):
            who = request.client.host if request.client else "?"
            if auth.locked(who):
                raise HTTPException(429, "Çok fazla yanlış deneme; birkaç dakika bekleyin")
            if not auth.check_password(who, body.parola):
                raise HTTPException(429 if auth.locked(who) else 401, "Parola yanlış")
            resp = JSONResponse({"ok": True})
            resp.set_cookie(COOKIE, auth.make_cookie(), max_age=int(auth.ttl_s), httponly=True, samesite="strict")
            return resp

        @app.post("/api/cikis")
        def api_logout():
            resp = JSONResponse({"ok": True})
            resp.delete_cookie(COOKIE)
            return resp

    if saha:
        # Saha defteri: testi yürüten kişi olayları (durak, röle kesildi/takıldı ...) Pi'nin saatiyle kaydeder.
        # Panelde kimlik doğrulama yok; yalnızca 127.0.0.1'de (SSH tüneliyle) açın.
        @app.post("/api/saha")
        def api_saha_add(body: FieldNoteIn):
            if body.kind not in FIELD_KINDS:
                raise HTTPException(422, "bilinmeyen olay türü")
            if body.node is not None and not 1 <= body.node <= 31:
                raise HTTPException(422, "düğüm 1-31 olmalı")
            if body.dist_m is not None and not 0 <= body.dist_m <= 100_000:
                raise HTTPException(422, "mesafe 0-100000 m olmalı")
            if (body.lat is None) != (body.lon is None):
                raise HTTPException(422, "enlem ve boylam birlikte verilmeli")
            if body.lat is not None and not (-90 <= body.lat <= 90 and -180 <= body.lon <= 180):
                raise HTTPException(422, "konum aralık dışı")
            if len(body.note) > FIELD_NOTE_MAX:
                raise HTTPException(422, f"not en çok {FIELD_NOTE_MAX} karakter olabilir")
            if body.kind in ("role_kesildi", "role_takildi", "dugum_acildi", "dugum_kapandi") and body.node is None:
                raise HTTPException(422, "bu olay için düğüm numarası gerekli")
            now = clock()
            nid = db.add_field_note(now, body.kind, body.node, body.dist_m, body.lat, body.lon, body.note.strip())
            return {"ok": True, "id": nid, "ts": now}

        @app.get("/api/saha")
        def api_saha_list(limit: int = 50):
            return {"now": clock(), "kinds": FIELD_KINDS, "notes": db.field_notes(min(max(limit, 1), 500))}

        @app.get("/saha")
        def saha_page():
            return FileResponse(os.path.join(STATIC_DIR, "saha.html"))

    if portal or mock is not None:
        def accept_help(code, people, text, lat, lon, request):
            """Yardım mesajını doğrular, tür 7 olarak kodlayıp çözücüden geçirir ve veritabanına yazar."""
            now = clock()
            who = request.client.host if request.client else "?"
            if now - last_post.get(who, -1e9) < PORTAL_MIN_GAP_S:
                raise HTTPException(429, "Biraz bekleyin, yeni mesaj için süre dolmadı")
            if code not in HELP_CODES:
                raise HTTPException(422, "bilinmeyen durum kodu")
            if not 1 <= people <= 255:
                raise HTTPException(422, "kişi sayısı 1-255 olmalı")
            if len(text.encode("utf-8")) > MAX_TEXT:
                raise HTTPException(422, f"metin en çok {MAX_TEXT} bayt olabilir")
            pos = lat is not None and lon is not None
            raw = encode_help_report(code, people, round(lat * 1e6) if pos else None,
                                     round(lon * 1e6) if pos else None, False, text)
            try:
                report = decode_report(raw)
            except ValueError as e:
                raise HTTPException(422, str(e))
            report.update(x=None, y=None)
            last_post[who] = now
            uid = f"portal:{int(now * 1000)}"
            db.insert_message(uid, portal_node, 0, now, report)
            db.touch_node(portal_node, now, report=report)

        @app.post("/api/yardim")
        def api_yardim(body: HelpIn, request: Request):
            accept_help(body.code, body.people, body.text, body.lat, body.lon, request)
            return {"ok": True, "durum": "gateway'e iletildi (prototip)"}

        # Düğümdeki ESP8266 ile aynı uç noktalar: afetzede sayfası (portal_page.html) her iki yerde de aynen çalışır.
        sent_seq = [0]

        @app.post("/gonder")
        async def portal_send(request: Request):
            from urllib.parse import parse_qs
            form = parse_qs((await request.body()).decode("utf-8", "replace"))

            def arg(k):
                return (form.get(k) or [""])[0]
            try:
                code, people = int(arg("kod")), int(arg("kisi") or 1)
            except ValueError:
                return JSONResponse({"ok": False, "hata": "Durum seçilmedi"}, status_code=422)
            try:
                lat, lon = float(arg("lat")), float(arg("lon"))
            except ValueError:
                lat = lon = None
            try:
                accept_help(code, people, arg("not").strip(), lat, lon, request)
            except HTTPException as e:
                return JSONResponse({"ok": False, "hata": e.detail}, status_code=e.status_code)
            sent_seq[0] = (sent_seq[0] + 1) % 256
            return {"ok": True, "seq": sent_seq[0]}

        @app.get("/durum")
        def portal_status(seq: int = 0):
            return {"durum": 2}  # Pi'ye doğrudan yazıldı: "ekibe ulaştı"

        @app.get("/yol")
        def portal_route():
            return {"stm": 1, "yol": 1, "bekleyen": 0}

        @app.get("/yardim")
        def yardim_page():
            page = PORTAL_PAGE if os.path.isfile(PORTAL_PAGE) else os.path.join(STATIC_DIR, "yardim.html")
            return FileResponse(page, headers={"Cache-Control": "no-store"})

    @app.get("/api/nodes")
    def api_nodes():
        now = clock()
        out = []
        for n in db.nodes():
            age = now - n["last_seen"]
            out.append({**n, "age": age, "status": node_status(age), "kind_name": KIND_NAMES.get(n["last_kind"])})
        return out

    @app.get("/api/origin")
    def api_origin():
        """Gateway'in konumu (haritada merkez ve halkaların çizildiği nokta); bilinmiyorsa null."""
        lat, lon = db.kv_get("origin_lat"), db.kv_get("origin_lon")
        return {"lat": float(lat), "lon": float(lon)} if lat is not None and lon is not None else None

    @app.get("/api/links")
    def api_links():
        """Düğümler arası son RSSI/SNR ölçümleri (komşu raporlarından)."""
        return db.links_latest()

    @app.get("/api/node_health")
    def api_node_health():
        """Düğümlerin son sağlık raporu: sekme gecikmesi (RTT) ve kare sayaçları."""
        return db.health_latest()

    @app.get("/api/messages")
    def api_messages(limit: int = 50, after_id: int = 0, kinds: str = ""):
        # kinds: virgülle ayrılmış tür adları (ör. "yardım,SOS"); boşsa tüm mesajlar
        limit = max(1, min(limit, 500))
        wanted = None
        if kinds:
            by_name = {v: k for k, v in KIND_NAMES.items()}
            wanted = [by_name[n] for n in kinds.split(",") if n in by_name]
            if not wanted:
                return []
        return [{**m, "kind_name": KIND_NAMES.get(m["kind"], "?")} for m in db.messages(limit, after_id, wanted)]

    @app.get("/api/alarms")
    def api_alarms(limit: int = 30):
        return db.alarms(max(1, min(limit, 200)))

    @app.get("/api/health")
    def api_health():
        return {**build_health(db, clock()), "demo": mock is not None}

    @app.get("/api/stream")
    def api_stream():
        def gen():
            last_msg = last_alarm = 0
            first = db.messages(1)
            if first:
                last_msg = first[0]["id"]
            a = db.alarms(1)
            if a:
                last_alarm = a[0]["id"]
            while True:
                events, last_msg, last_alarm = events_since(db, last_msg, last_alarm)
                for e in events:
                    yield f"event: {e['type']}\ndata: {json.dumps(e['data'])}\n\n"
                yield f"event: health\ndata: {json.dumps({**build_health(db, clock()), 'demo': mock is not None})}\n\n"
                time.sleep(1.0)

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    if mock is not None:
        @app.post("/api/demo/kill/{node_id}")
        def demo_kill(node_id: int):
            if node_id < 2 or node_id > len(mock.mesh):
                raise HTTPException(404, "düğüm yok")
            mock.kill_node(node_id)
            return {"ok": True}

        @app.post("/api/demo/attack/{kind}")
        def demo_attack(kind: str):
            if kind == "replay":
                mock.inject_replay(3)
            elif kind == "forgery":
                mock.inject_forgery(4, 3)
            elif kind == "clone":
                mock.inject_clone(6, 4)
            else:
                raise HTTPException(404, "bilinmeyen saldırı")
            return {"ok": True}

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    # Çevrimdışı altlık harita: tek dosyalık vektör haritası (PMTiles, OpenStreetMap verisinden; scripts/harita_hazirla.py üretir).
    # Tarayıcı dosyanın yalnızca gereken parçalarını HTTP Range ile ister; bu yüzden Range'i kendimiz karşılıyoruz.
    @app.api_route("/harita.pmtiles", methods=["GET", "HEAD"])
    def basemap(request: Request):
        if not os.path.isfile(PMTILES_PATH):
            raise HTTPException(404, "harita dosyası yok")
        size = os.path.getsize(PMTILES_PATH)
        head = {"Accept-Ranges": "bytes", "Cache-Control": "no-cache"}
        rng = request.headers.get("range")
        if request.method == "HEAD" or not rng:
            if request.method == "HEAD":
                return Response(headers={**head, "Content-Length": str(size)}, media_type="application/octet-stream")
            return FileResponse(PMTILES_PATH, media_type="application/octet-stream", headers=head)
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
        if not m or (m.group(1) == "" and m.group(2) == ""):
            raise HTTPException(416, "geçersiz aralık", headers={"Content-Range": f"bytes */{size}"})
        if m.group(1) == "":  # son n bayt
            start, end = max(0, size - int(m.group(2))), size - 1
        else:
            start = int(m.group(1))
            end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        if start > end or start >= size:
            raise HTTPException(416, "aralık dosya dışında", headers={"Content-Range": f"bytes */{size}"})
        end = min(end, start + PMTILES_MAX_CHUNK - 1)
        with open(PMTILES_PATH, "rb") as f:
            f.seek(start)
            data = f.read(end - start + 1)
        return Response(data, status_code=206, media_type="application/octet-stream",
                        headers={**head, "Content-Range": f"bytes {start}-{end}/{size}", "Content-Length": str(len(data))})

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    return app


def main():
    import argparse

    import uvicorn

    from gateway.mockradio import MockRadio
    from gateway.receiver.db import Database

    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="sahte radyo ile canlı demo")
    ap.add_argument("--db", default=":memory:")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--portal", action="store_true", help="telefondan yardım mesajı kabul eden prototip sayfayı aç (/yardim)")
    ap.add_argument("--saha", action="store_true", help="saha defteri sayfasını aç (/saha); saha testinde olay kaydı için")
    ap.add_argument("--host", default="127.0.0.1", help="telefondan denemek için 0.0.0.0")
    ap.add_argument("--speed", type=float, default=5.0, help="demo: simülasyon hızı (gerçek zamanın kaç katı)")
    args = ap.parse_args()

    # Parola .env içindeki AFET_PANEL_PAROLA'dır. Ağa açık (127.0.0.1 dışı) çalışırken parola ZORUNLUDUR.
    password = os.environ.get("AFET_PANEL_PAROLA", "")
    auth = None
    if password:
        try:
            auth = PanelAuth(password)
        except ValueError as e:
            raise SystemExit("HATA: " + str(e))
    elif args.host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("HATA: panel ağa açılırken AFET_PANEL_PAROLA (.env) tanımlı olmalı; parolasız panel yalnızca 127.0.0.1'de çalışır.")

    db = Database(args.db)
    mock = None
    clock = time.time
    if args.demo:
        mock = MockRadio(db, seed=3)
        clock = mock.clock
        threading.Thread(target=lambda: mock.run(10 ** 9, realtime=True, speed=args.speed), daemon=True).start()
    uvicorn.run(create_app(db, clock, mock, portal=args.portal, saha=args.saha, auth=auth), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
