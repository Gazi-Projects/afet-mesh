import math
import time
from dataclasses import replace

from gateway.receiver.db import Database
from gateway.receiver.report import KIND_NAMES, decode_report
from sim.packet import BROADCAST, Packet, PacketType
from sim.routing import encode_hello
from sim.security import PersistentCounter, Receiver, Sender
from sim.wire import decode, encode

GATEWAY_ID = 1
DOWNLINK_ID = 254          # aşağı yön (ekip yanıtı) kareleri bu kaynak kimliği ve ayrı sayaçla gider (firmware/core/afet_config.h)
DOWN_ACK_TIMEOUT_S = 1.5   # ilk sekmeden ACK beklenir; gelmezse yeniden gönderilir
DOWN_MAX_TRIES = 4
REV_EXPIRE_S = 1800.0      # bu süredir verisi gelmeyen düğüme geri yol kullanılmaz (firmware AFET_REV_EXPIRE_MS ile aynı)
FLUSH_SECONDS = 5.0
STILL_ALARM_S = 300  # bu kadar saniye hareketsiz kalan düğüm için alarm (enkaz altında kalmış olabilir)


class DbDict:
    """PersistentCounter'ın beklediği sözlük arayüzü; değerleri veritabanındaki kv tablosunda saklar."""

    def __init__(self, db, prefix):
        self.db = db
        self.prefix = prefix

    def get(self, key, default=0):
        v = self.db.kv_get(f"{self.prefix}:{key}")
        return int(v) if v is not None else default

    def __setitem__(self, key, value):
        self.db.kv_set(f"{self.prefix}:{key}", value)


class Gateway:
    """Havadan gelen ham baytı doğrular, çözer, veritabanına yazar ve gerekirse ACK üretir."""

    def __init__(self, db, key, gw_id=GATEWAY_ID, clock=time.time, persist=True, flush_s=FLUSH_SECONDS):
        self.db = db
        self.gw_id = gw_id
        self.clock = clock
        self.persist = persist
        self.flush_s = flush_s
        self._last_flush = clock()
        self.rx = Receiver(key, clock=clock, resync=True)
        if persist:
            # Yeniden başlatmada her düğümün son sayacı ve son kareleri yüklenir: tekrar oynatma penceresi açılmaz.
            for src, last, hist in db.load_peer_states():
                self.rx.import_peer(src, last, hist)
            # Gateway'in kendi (ACK) sayacı da geri dönmemeli; yoksa düğümler ACK'leri "eski" sayıp reddeder.
            self.tx = Sender(gw_id, key, PersistentCounter(DbDict(db, "gw_counter"), block=64))
        else:
            self.tx = Sender(gw_id, key)
        # Aşağı yön: kendi sayacı olan ayrı gönderici, geri yol tablosu (düğüm -> son sekme) ve onay bekleyen kareler
        self.dtx = Sender(DOWNLINK_ID, key, PersistentCounter(DbDict(db, "gw_dl_counter"), block=64) if persist else None)
        self.rev = {}
        self.down_pending = {}  # seq -> {"reply": id, "frame": bytes, "tries": n, "deadline": t}
        self._alarm_seen = 0
        self._resync_seen = 0
        self._still_alarmed = set()

    def set_origin(self, lat, lon):
        """Panel koordinat düzleminin (0, 0) noktası: gateway'in bulunduğu yer (derece). Veritabanında saklanır."""
        self.db.kv_set("origin_lat", repr(float(lat)))
        self.db.kv_set("origin_lon", repr(float(lon)))

    def _origin(self, lat, lon):
        olat, olon = self.db.kv_get("origin_lat"), self.db.kv_get("origin_lon")
        if olat is None or olon is None:
            # Gateway konumu verilmediyse ilk alınan konum başlangıç sayılır (panel yine göreli çalışır)
            self.set_origin(lat, lon)
            return lat, lon
        return float(olat), float(olon)

    def _to_xy(self, lat, lon):
        """Enlem/boylam -> gateway'e göre metre (x doğu, y kuzey). Birkaç km için düz yaklaşım yeterli."""
        olat, olon = self._origin(lat, lon)
        x = (lon - olon) * 111_320.0 * math.cos(math.radians(olat))
        y = (lat - olat) * 110_574.0
        return round(x), round(y)

    def _still_check(self, src, report, now):
        still = report.get("still_s")
        if still is None:
            return
        if still >= STILL_ALARM_S:
            if src not in self._still_alarmed:
                self._still_alarmed.add(src)
                self.db.add_alarm(now, src, "hareketsiz", f"{still} sn boyunca hareket yok")
        else:
            self._still_alarmed.discard(src)

    def flush(self):
        """Değişen güvenlik durumlarını tek işlemde yazar."""
        if not self.persist or not self.rx.dirty:
            return
        rows = []
        for src in sorted(self.rx.dirty):
            last, hist = self.rx.export_peer(src)
            rows.append((src, last, hist))
        self.rx.dirty.clear()
        self.db.save_peer_states(rows, self.clock())
        self._last_flush = self.clock()

    def close(self):
        self.flush()

    def _ack(self, pkt):
        # Güvenli protokolde ACK yükü 3 bayt: onaylanan paketin kaynağı ve sıra numarası (docs/protokol.md)
        payload = bytes([pkt.src, (pkt.seq >> 8) & 0xFF, pkt.seq & 0xFF])
        ack = self.tx.seal(pkt.last_hop, pkt.last_hop, PacketType.ACK, payload, ttl=1)
        return encode(ack)

    def hello_frame(self):
        """Gateway'in periyodik HELLO'su: düğümler bundan gateway'e giden yolu öğrenir. Sıra numarası kalıcıdır
        (yeniden başlatmada geri dönerse düğümler yeni ilanları 'eski' sayıp yok sayar)."""
        seq = (int(self.db.kv_get("gw_seq", 0)) + 1) % 65536
        self.db.kv_set("gw_seq", seq)
        hello = self.tx.seal(BROADCAST, BROADCAST, PacketType.HELLO, encode_hello(seq, 0, 0), ttl=1)
        return encode(hello)

    def on_frame(self, raw, rssi=None, snr=None):
        """Bir kare işler. Dönüş: gönderilmesi gereken kareler (ACK) listesi."""
        now = self.clock()
        if self.persist and now - self._last_flush >= self.flush_s:
            self.flush()
        try:
            pkt = decode(raw)
        except ValueError:
            self.db.count_status("malformed")
            return []
        if pkt.ptype == PacketType.HELLO:
            status, _ = self.rx.open(pkt)
            self.db.count_status("hello_" + status)
            if status == "ok":
                self.db.touch_node(pkt.src, now, rssi, hello=True, snr=snr)
            self._security_log(pkt, status, now)
            return []
        if pkt.ptype == PacketType.ACK and pkt.next_hop == self.gw_id:
            self._on_down_ack(pkt, now)
            return []
        if pkt.ptype != PacketType.DATA or pkt.next_hop != self.gw_id:
            return []
        status, data = self.rx.open(pkt)
        self.db.count_status(status)
        if status in ("ok", "dup"):
            self._learn_rev(pkt.src, pkt.last_hop, now)
        out = []
        if status == "ok":
            counter = self.rx.accepted  # kabul edilen paketin kendi sayacı (geç gelende last değil)
            try:
                report = decode_report(data)
            except ValueError as e:
                self.db.add_alarm(now, pkt.src, "rapor_hatasi", str(e))
                return [self._ack(pkt)]
            if report.get("lat") is not None:
                report["x"], report["y"] = self._to_xy(report["lat"], report["lon"])
            uid = f"{pkt.src}:{counter}"
            if self.db.insert_message(uid, pkt.src, counter, now, report, rssi, snr, pkt.last_hop):
                self.db.touch_node(pkt.src, now, rssi, report=report, snr=snr)
                if report.get("links"):
                    self.db.add_links(now, pkt.src, report["links"])
                if report.get("health"):
                    self.db.add_health(now, pkt.src, report["health"])
                self._still_check(pkt.src, report, now)
                self.db.enqueue(uid, {"uid": uid, "src": pkt.src, "counter": counter, "kind": KIND_NAMES[report["kind"]],
                                      "x": report["x"], "y": report["y"], "battery": report["battery"],
                                      "code": report["code"], "text": report["text"], "received_at": now,
                                      **{k: report.get(k) for k in ("lat", "lon", "sats", "still_s", "bus_mv", "cur_ma", "links", "people", "node_pos")}}, now)
            out.append(self._ack(pkt))
        elif status == "dup":
            out.append(self._ack(pkt))
        self._security_log(pkt, status, now)
        return out

    # ---- aşağı yön: ekip yanıtı ----
    def _learn_rev(self, src, via, now):
        """Düğümün karesini bize hangi komşu ilettiyse yanıt o yoldan gider (röleler de aynısını yapar)."""
        self.rev[src] = (via, now)
        self.db.kv_set(f"rev:{src}", f"{via},{now}")

    def _rev_route(self, node, now):
        entry = self.rev.get(node)
        if entry is None:
            raw = self.db.kv_get(f"rev:{node}")  # yeniden başlatmadan sonra
            if raw:
                via, ts = raw.split(",")
                entry = self.rev[node] = (int(via), float(ts))
        if entry is None or now - entry[1] >= REV_EXPIRE_S:
            return None
        return entry[0]

    def _on_down_ack(self, pkt, now):
        status, data = self.rx.open(pkt)
        self.db.count_status("ack_" + status)
        if status != "ok" or len(data) != 3 or data[0] != DOWNLINK_ID:
            return
        seq = (data[1] << 8) | data[2]
        entry = self.down_pending.pop(seq, None)
        if entry is not None:
            self.db.set_reply_status(entry["reply"], "sent", now, "ilk sekme onayladi")

    def poll_replies(self, now=None):
        """Panelden kuyruğa alınan yanıtları aşağı yön karesine çevirir. Dönüş: yayınlanacak kareler."""
        now = self.clock() if now is None else now
        out = []
        for r in self.db.queued_replies():
            via = self._rev_route(r["node"], now)
            if via is None:
                self.db.set_reply_status(r["id"], "failed", now, "dugumden yakin zamanda veri gelmedi, yol bilinmiyor")
                continue
            payload = bytes([8, r["code"], r["eta_min"] & 0xFF, 0]) + (r["text"].encode("utf-8")[:24] if r["code"] == 7 else b"")
            pkt = self.dtx.seal(r["node"], via, PacketType.DATA, payload)
            pkt = replace(pkt, last_hop=self.gw_id)  # sekme alanı mühürlü değil; ilk sekmenin ACK'i gateway'e dönsün
            frame = encode(pkt)
            self.down_pending[pkt.seq] = {"reply": r["id"], "frame": frame, "tries": 1, "deadline": now + DOWN_ACK_TIMEOUT_S, "via": via}
            self.db.set_reply_status(r["id"], "sending", now, f"sekme {via}")
            out.append(frame)
        return out

    def down_tick(self, now=None):
        """ACK gelmeyen aşağı yön karelerini yeniden yollar; deneme biterse yanıtı 'failed' yapar."""
        now = self.clock() if now is None else now
        out = []
        for seq, e in list(self.down_pending.items()):
            if now < e["deadline"]:
                continue
            if e["tries"] >= DOWN_MAX_TRIES:
                del self.down_pending[seq]
                self.db.set_reply_status(e["reply"], "failed", now, "ilk sekme yanit vermedi")
                continue
            e["tries"] += 1
            e["deadline"] = now + DOWN_ACK_TIMEOUT_S
            out.append(e["frame"])
        return out

    def _security_log(self, pkt, status, now):
        if status not in ("ok", "dup"):
            self.db.add_alarm(now, pkt.src, status, f"tür={pkt.ptype.name} seq={pkt.seq}")
        while self._resync_seen < len(self.rx.resyncs):
            src, old, new = self.rx.resyncs[self._resync_seen]
            self.db.add_alarm(now, src, "sayac_esitlendi",
                              f"sayaç {old} -> {new}: düğüm uzun süre sessiz kaldı, sayacı kendiliğinden yeniden eşitlendi")
            self._resync_seen += 1
        while self._alarm_seen < len(self.rx.alarms):
            src, _ = self.rx.alarms[self._alarm_seen]
            self.db.add_alarm(now, src, "klon_alarmi", "kısa sürede çok sayıda sayaç anomalisi")
            self._alarm_seen += 1


if __name__ == "__main__":
    import os

    from gateway.receiver.report import KIND_SOS, KIND_STATUS, encode_report

    key = os.urandom(16)
    db = Database()
    gw = Gateway(db, key)
    node = Sender(5, key)
    other = Sender(7, key)
    frames = [
        encode(node.seal(1, 1, PacketType.HELLO, b"", ttl=1)),
        encode(node.seal(1, 1, PacketType.DATA, encode_report(KIND_STATUS, 120, 80, 88, 0, "devriye"))),
        encode(other.seal(1, 1, PacketType.DATA, encode_report(KIND_SOS, -300, 410, 41, 7, "yaralı var"))),
    ]
    for f in frames:
        acks = gw.on_frame(f, rssi=-97.0)
        print("kare", len(f), "bayt -> ACK sayısı", len(acks))
    gw.on_frame(frames[1], rssi=-97.0)
    gw.on_frame(b"\x01\x02", rssi=-97.0)
    print("düğümler :", [(n["node_id"], n["msg_count"], n["battery"]) for n in db.nodes()])
    print("mesajlar :", [(m["uid"], m["kind"], m["text"]) for m in db.messages()])
    print("istatistik:", db.rx_stats())
    print("alarmlar :", [(a["src"], a["kind"]) for a in db.alarms()])
    print("kuyruk   :", db.pending_count())
