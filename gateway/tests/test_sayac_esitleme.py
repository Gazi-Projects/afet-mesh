"""Gateway uzun süre kapalı kalınca düğüm sayacının çok ilerlemesi: kendiliğinden yeniden eşitleme."""
from gateway.receiver.db import Database
from gateway.receiver.report import encode_report
from gateway.receiver.service import Gateway
from sim.packet import PacketType
from sim.security import PersistentCounter, Sender
from sim.wire import encode

KEY = bytes(range(16))  # yalnızca test anahtarı


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make():
    clock = Clock()
    db = Database()
    return clock, db, Gateway(db, KEY, clock=clock), Sender(2, KEY, PersistentCounter({}, block=64))


def send(gw, node, clock, dt=30.0):
    clock.t += dt
    f = encode(node.seal(1, 1, PacketType.DATA, encode_report(1, 0, 0, 90, 0, "")))
    return gw.on_frame(f, rssi=-70)


def kinds(db):
    return [a["kind"] for a in db.alarms(100)]


def skip(node, n):
    """Gateway kapalıyken düğümün n kare yollaması (kimse almıyor)."""
    for _ in range(n):
        node.seal(1, 1, PacketType.DATA, b"x" * 7)


def test_long_outage_recovers_without_manual_reset():
    clock, db, gw, node = make()
    assert send(gw, node, clock)  # normal kabul + ACK
    skip(node, 3000)              # ~12 saat: sayaç 1024'ü çok aştı
    clock.t += 12 * 3600
    assert send(gw, node, clock) == []   # 1. kare: eşitleme sürüyor, ACK yok
    assert send(gw, node, clock) == []   # 2. kare
    assert send(gw, node, clock) != []   # 3. kare: kabul + ACK
    assert send(gw, node, clock) != []   # sonrası normal
    k = kinds(db)
    assert "sayac_esitlendi" in k and "klon_alarmi" not in k
    assert db.message_count() == 3  # ilk + 2 sonraki (eşitleme anındaki ve sonrası)


def test_counter_beyond_one_wrap_still_resyncs():
    clock, db, gw, node = make()
    send(gw, node, clock)
    skip(node, 200_000)  # 16 bit sıra numarası üç kez döner
    clock.t += 3600
    for _ in range(2):
        assert send(gw, node, clock) == []
    assert send(gw, node, clock) != []
    assert "sayac_esitlendi" in kinds(db)


def test_active_node_jump_is_not_resynced():
    # Düğüm az önce meşru kare yolladıysa (sessiz değil), büyük sıçrama hâlâ saldırı sayılır
    clock, db, gw, node = make()
    send(gw, node, clock)
    skip(node, 3000)
    for _ in range(10):
        assert send(gw, node, clock, dt=1.0) == []
    assert "sayac_esitlendi" not in kinds(db)
    assert "klon_alarmi" in kinds(db)


def test_retransmission_does_not_count_as_progress():
    clock, db, gw, node = make()
    send(gw, node, clock)
    skip(node, 3000)
    clock.t += 3600
    clock.t += 30
    f = encode(node.seal(1, 1, PacketType.DATA, encode_report(1, 0, 0, 90, 0, "")))
    for _ in range(5):  # aynı kare 5 kez (yeniden gönderim)
        assert gw.on_frame(f, rssi=-70) == []
    assert "sayac_esitlendi" not in kinds(db)


def test_state_survives_gateway_restart():
    # Gateway yeniden başladığında kalıcı durum yüklenir; kapalı kalma + sıçrama yine toparlanır
    import os
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "g.db")
    clock = Clock()
    db = Database(path)
    gw = Gateway(db, KEY, clock=clock)
    node = Sender(2, KEY, PersistentCounter({}, block=64))
    send(gw, node, clock)
    gw.close()
    db.conn.close()
    skip(node, 3000)
    clock.t += 6 * 3600
    db = Database(path)
    gw = Gateway(db, KEY, clock=clock)
    assert send(gw, node, clock) == []
    assert send(gw, node, clock) == []
    assert send(gw, node, clock) != []
    db.conn.close()
