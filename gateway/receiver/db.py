import json
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    node_id INTEGER PRIMARY KEY,
    first_seen REAL NOT NULL,
    last_seen REAL NOT NULL,
    last_rssi REAL, last_snr REAL,
    x INTEGER, y INTEGER, battery INTEGER, last_kind INTEGER,
    lat REAL, lon REAL, sats INTEGER, still_s INTEGER, bus_mv INTEGER, cur_ma INTEGER, fix_at REAL,
    msg_count INTEGER NOT NULL DEFAULT 0,
    hello_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL UNIQUE,
    src INTEGER NOT NULL,
    counter INTEGER NOT NULL,
    received_at REAL NOT NULL,
    kind INTEGER NOT NULL,
    x INTEGER, y INTEGER, battery INTEGER, code INTEGER, text TEXT,
    rssi REAL, snr REAL, delayed INTEGER, people INTEGER, node_pos INTEGER, lat REAL, lon REAL, sats INTEGER, still_s INTEGER, bus_mv INTEGER, cur_ma INTEGER,
    last_hop INTEGER
);
CREATE INDEX IF NOT EXISTS idx_messages_src ON messages(src);
CREATE TABLE IF NOT EXISTS alarms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    src INTEGER,
    kind TEXT NOT NULL,
    detail TEXT
);
CREATE TABLE IF NOT EXISTS rx_stats (
    status TEXT PRIMARY KEY,
    count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS security_state (
    src INTEGER PRIMARY KEY,
    last INTEGER NOT NULL,
    hist TEXT NOT NULL,
    updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS link_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    src INTEGER NOT NULL,
    nbr INTEGER NOT NULL,
    rssi REAL NOT NULL,
    snr REAL,
    age_s INTEGER
);
CREATE INDEX IF NOT EXISTS idx_link_pair ON link_samples(src, nbr);
CREATE TABLE IF NOT EXISTS health_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    src INTEGER NOT NULL,
    uptime_s INTEGER, rtt_last_ms INTEGER, rtt_avg_ms INTEGER, rtt_max_ms INTEGER, rtt_samples INTEGER,
    tx INTEGER, acked INTEGER, retx INTEGER, drop_retry INTEGER, drop_no_route INTEGER, drop_security INTEGER,
    rx_crc INTEGER, rx_filtered INTEGER, faults INTEGER, wdt_reset INTEGER
);
CREATE INDEX IF NOT EXISTS idx_health_src ON health_samples(src);
CREATE TABLE IF NOT EXISTS field_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    kind TEXT NOT NULL,
    node INTEGER,
    dist_m REAL,
    lat REAL, lon REAL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at REAL NOT NULL,
    node INTEGER NOT NULL,
    code INTEGER NOT NULL,
    eta_min INTEGER NOT NULL DEFAULT 0,
    text TEXT NOT NULL DEFAULT '',
    ref_uid TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    detail TEXT,
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL UNIQUE,
    body TEXT NOT NULL,
    created_at REAL NOT NULL,
    sent_at REAL,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT
);
"""


class Database:
    def __init__(self, path=":memory:"):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        with self.lock:
            if path != ":memory:":
                self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.executescript(SCHEMA)
            self._migrate()
            self.conn.commit()

    # Eski veritabanlarına (Pi'deki gateway.db) yeni sütunları ekler. Veritabanı silinmez: güvenlik sayaçları orada.
    NEW_COLUMNS = {
        "nodes": [("last_snr", "REAL"), ("lat", "REAL"), ("lon", "REAL"), ("sats", "INTEGER"), ("still_s", "INTEGER"),
                  ("bus_mv", "INTEGER"), ("cur_ma", "INTEGER"), ("fix_at", "REAL")],
        "health_samples": [("wdt_reset", "INTEGER")],
        "messages": [("delayed", "INTEGER"), ("people", "INTEGER"), ("node_pos", "INTEGER"), ("snr", "REAL"), ("lat", "REAL"), ("lon", "REAL"), ("sats", "INTEGER"), ("still_s", "INTEGER"),
                     ("bus_mv", "INTEGER"), ("cur_ma", "INTEGER"), ("last_hop", "INTEGER")],
    }

    def _migrate(self):
        for table, cols in self.NEW_COLUMNS.items():
            have = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()}
            for name, typ in cols:
                if name not in have:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")

    def _all(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def _one(self, sql, args=()):
        with self.lock:
            r = self.conn.execute(sql, args).fetchone()
            return dict(r) if r else None

    # ---- düğümler ----
    def touch_node(self, node_id, now, rssi=None, hello=False, report=None, snr=None):
        with self.lock:
            row = self.conn.execute("SELECT node_id FROM nodes WHERE node_id=?", (node_id,)).fetchone()
            if row is None:
                self.conn.execute("INSERT INTO nodes(node_id, first_seen, last_seen) VALUES (?,?,?)",
                                  (node_id, now, now))
            self.conn.execute("UPDATE nodes SET last_seen=?, last_rssi=COALESCE(?, last_rssi), last_snr=COALESCE(?, last_snr), "
                              "hello_count=hello_count+? WHERE node_id=?",
                              (now, rssi, snr, 1 if hello else 0, node_id))
            if report:
                # Konum ve ölçümler yeni raporda yoksa (fix yok, sensör yok) son bilinen değer korunur.
                has_fix = report.get("lat") is not None
                self.conn.execute(
                    "UPDATE nodes SET x=COALESCE(?, x), y=COALESCE(?, y), battery=COALESCE(?, battery), "
                    "last_kind=CASE WHEN ?=5 THEN last_kind ELSE ? END, "
                    "lat=COALESCE(?, lat), lon=COALESCE(?, lon), sats=COALESCE(?, sats), "
                    "fix_at=CASE WHEN ? THEN ? ELSE fix_at END, "
                    "still_s=COALESCE(?, still_s), bus_mv=COALESCE(?, bus_mv), cur_ma=COALESCE(?, cur_ma), "
                    "msg_count=msg_count+1 WHERE node_id=?",
                    (report["x"], report["y"], report["battery"], report["kind"], report["kind"],
                     report.get("lat"), report.get("lon"), report.get("sats"), 1 if has_fix else 0, now,
                     report.get("still_s"), report.get("bus_mv"), report.get("cur_ma"), node_id))
            self.conn.commit()

    def last_activity(self):
        """Veritabanındaki en son kayıt zamanı (saat sapmasını yakalamak için); hiç kayıt yoksa None."""
        r = self._one("SELECT MAX(t) AS t FROM (SELECT MAX(received_at) AS t FROM messages UNION ALL "
                      "SELECT MAX(last_seen) FROM nodes)")
        return r["t"] if r else None

    def nodes(self):
        return self._all("SELECT * FROM nodes ORDER BY node_id")

    # ---- mesajlar ----
    def insert_message(self, uid, src, counter, now, report, rssi=None, snr=None, last_hop=None):
        # Aynı uid ikinci kez gelirse eklenmez (çift kayıt önleme). Dönüş: yeni satır id'si veya None
        # last_hop: kareyi gateway'e son ileten düğüm (kaynakla aynıysa doğrudan, değilse röle)
        with self.lock:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO messages(uid, src, counter, received_at, kind, x, y, battery, code, text, rssi, snr, "
                "lat, lon, sats, still_s, bus_mv, cur_ma, delayed, people, node_pos, last_hop) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (uid, src, counter, now, report["kind"], report["x"], report["y"], report["battery"],
                 report["code"], report["text"], rssi, snr, report.get("lat"), report.get("lon"), report.get("sats"),
                 report.get("still_s"), report.get("bus_mv"), report.get("cur_ma"), report.get("delayed"), report.get("people"),
                 None if report.get("node_pos") is None else int(report["node_pos"]), last_hop))
            self.conn.commit()
            return cur.lastrowid if cur.rowcount else None

    def messages(self, limit=50, after_id=0, kinds=None):
        """En yeni mesajlar; kinds verilirse yalnızca o türler (ör. yardım ve SOS, rutin raporlar arasında kaybolmasın diye)."""
        if kinds:
            kinds = [int(k) for k in kinds]
            marks = ",".join("?" * len(kinds))
            return self._all(f"SELECT * FROM messages WHERE id>? AND kind IN ({marks}) ORDER BY id DESC LIMIT ?",
                             (after_id, *kinds, limit))
        return self._all("SELECT * FROM messages WHERE id>? ORDER BY id DESC LIMIT ?", (after_id, limit))

    def message_count(self):
        return self._one("SELECT COUNT(*) AS n FROM messages")["n"]

    # ---- düğümler arası bağlantı ölçümleri (komşu raporu) ----
    def add_links(self, ts, src, links):
        with self.lock:
            self.conn.executemany(
                "INSERT INTO link_samples(ts, src, nbr, rssi, snr, age_s) VALUES (?,?,?,?,?,?)",
                [(ts, src, l["id"], l["rssi"], l["snr"], l["age_s"]) for l in links])
            self.conn.commit()

    def links_latest(self):
        """Her (kaynak, komşu) çifti için en son ölçüm."""
        return self._all("SELECT l.* FROM link_samples l JOIN (SELECT src, nbr, MAX(id) AS m FROM link_samples "
                         "GROUP BY src, nbr) g ON l.id = g.m ORDER BY l.src, l.nbr")

    def link_samples(self, src=None, nbr=None):
        sql, args = "SELECT * FROM link_samples", []
        conds = [(c, v) for c, v in (("src=?", src), ("nbr=?", nbr)) if v is not None]
        if conds:
            sql += " WHERE " + " AND ".join(c for c, _ in conds)
            args = [v for _, v in conds]
        return self._all(sql + " ORDER BY id", args)

    # ---- düğüm sağlık raporları (RTT ve sayaçlar) ----
    HEALTH_COLS = ("uptime_s", "rtt_last_ms", "rtt_avg_ms", "rtt_max_ms", "rtt_samples", "tx", "acked", "retx",
                   "drop_retry", "drop_no_route", "drop_security", "rx_crc", "rx_filtered", "faults", "wdt_reset")

    def add_health(self, ts, src, h):
        with self.lock:
            self.conn.execute(
                "INSERT INTO health_samples(ts, src, " + ", ".join(self.HEALTH_COLS) + ") VALUES (?,?," +
                ",".join("?" * len(self.HEALTH_COLS)) + ")", (ts, src, *(h[c] for c in self.HEALTH_COLS)))
            self.conn.commit()

    def health_samples(self, src=None):
        if src is None:
            return self._all("SELECT * FROM health_samples ORDER BY id")
        return self._all("SELECT * FROM health_samples WHERE src=? ORDER BY id", (src,))

    def health_latest(self):
        return self._all("SELECT h.* FROM health_samples h JOIN (SELECT src, MAX(id) AS m FROM health_samples "
                         "GROUP BY src) g ON h.id = g.m ORDER BY h.src")

    # ---- alarmlar ve istatistik ----
    # ---- saha defteri (saha testinde elle girilen olaylar; /saha sayfası) ----
    def add_field_note(self, ts, kind, node=None, dist_m=None, lat=None, lon=None, note=""):
        with self.lock:
            cur = self.conn.execute("INSERT INTO field_notes(ts, kind, node, dist_m, lat, lon, note) VALUES (?,?,?,?,?,?,?)",
                                    (ts, kind, node, dist_m, lat, lon, note))
            self.conn.commit()
            return cur.lastrowid

    def field_notes(self, limit=50):
        return self._all("SELECT * FROM field_notes ORDER BY id DESC LIMIT ?", (limit,))

    def add_alarm(self, ts, src, kind, detail=""):
        with self.lock:
            self.conn.execute("INSERT INTO alarms(ts, src, kind, detail) VALUES (?,?,?,?)", (ts, src, kind, detail))
            self.conn.commit()

    def alarms(self, limit=30, after_id=0):
        return self._all("SELECT * FROM alarms WHERE id>? ORDER BY id DESC LIMIT ?", (after_id, limit))

    def count_status(self, status):
        with self.lock:
            self.conn.execute("INSERT INTO rx_stats(status, count) VALUES (?,1) "
                              "ON CONFLICT(status) DO UPDATE SET count=count+1", (status,))
            self.conn.commit()

    def rx_stats(self):
        return {r["status"]: r["count"] for r in self._all("SELECT * FROM rx_stats")}

    # ---- güvenlik durumu (yeniden başlatmada sayaçlar korunur) ----
    def save_peer_states(self, rows, now):
        """rows: [(src, last, hist_listesi)] tek işlemde yazılır (SD kart aşınmasını azaltmak için toplu)."""
        with self.lock:
            self.conn.executemany(
                "INSERT INTO security_state(src, last, hist, updated) VALUES (?,?,?,?) "
                "ON CONFLICT(src) DO UPDATE SET last=excluded.last, hist=excluded.hist, updated=excluded.updated",
                [(src, last, json.dumps([[c, tag.hex(), t] for c, tag, t in hist]), now) for src, last, hist in rows])
            self.conn.commit()

    def load_peer_states(self):
        out = []
        for r in self._all("SELECT src, last, hist FROM security_state"):
            out.append((r["src"], r["last"], [(c, bytes.fromhex(tag), t) for c, tag, t in json.loads(r["hist"])]))
        return out

    # ---- ekip yanıtları (aşağı yön): panel kuyruğa yazar, gateway radyosu yollar ----
    def add_reply(self, now, node, code, eta_min=0, text="", ref_uid=None):
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO replies(created_at, node, code, eta_min, text, ref_uid, updated_at) VALUES (?,?,?,?,?,?,?)",
                (now, node, code, eta_min, text, ref_uid, now))
            self.conn.commit()
            return cur.lastrowid

    def queued_replies(self):
        return self._all("SELECT * FROM replies WHERE status = 'queued' ORDER BY id")

    def set_reply_status(self, reply_id, status, now, detail=None):
        with self.lock:
            self.conn.execute("UPDATE replies SET status = ?, detail = ?, updated_at = ? WHERE id = ?",
                              (status, detail, now, reply_id))
            self.conn.commit()

    def replies(self, limit=50):
        return self._all("SELECT * FROM replies ORDER BY id DESC LIMIT ?", (limit,))

    def kv_get(self, key, default=None):
        r = self._one("SELECT value FROM kv WHERE key=?", (key,))
        return r["value"] if r else default

    def kv_set(self, key, value):
        with self.lock:
            self.conn.execute("INSERT INTO kv(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                              (key, str(value)))
            self.conn.commit()

    # ---- giden kutusu (köprü kuyruğu) ----
    def enqueue(self, uid, body, now):
        with self.lock:
            cur = self.conn.execute("INSERT OR IGNORE INTO outbox(uid, body, created_at) VALUES (?,?,?)",
                                    (uid, json.dumps(body), now))
            self.conn.commit()
            return bool(cur.rowcount)

    def pending(self, limit=50):
        rows = self._all("SELECT * FROM outbox WHERE sent_at IS NULL ORDER BY id LIMIT ?", (limit,))
        for r in rows:
            r["body"] = json.loads(r["body"])
        return rows

    def pending_count(self):
        return self._one("SELECT COUNT(*) AS n FROM outbox WHERE sent_at IS NULL")["n"]

    def sent_count(self):
        return self._one("SELECT COUNT(*) AS n FROM outbox WHERE sent_at IS NOT NULL")["n"]

    def mark_sent(self, uids, now):
        with self.lock:
            self.conn.executemany("UPDATE outbox SET sent_at=?, attempts=attempts+1 WHERE uid=?",
                                  [(now, u) for u in uids])
            self.conn.commit()

    def mark_failed(self, uids, error):
        with self.lock:
            self.conn.executemany("UPDATE outbox SET attempts=attempts+1, last_error=? WHERE uid=?",
                                  [(error, u) for u in uids])
            self.conn.commit()

    def close(self):
        with self.lock:
            self.conn.close()
