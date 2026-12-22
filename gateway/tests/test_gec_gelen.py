"""Sıra dışı gelen (geç kabul penceresinden giren) mesaj kaydedilmeli; uid paketin kendi sayacından üretilir."""
from gateway.receiver.db import Database
from gateway.receiver.report import encode_report
from gateway.receiver.service import Gateway
from sim.packet import PacketType
from sim.security import PersistentCounter, Sender
from sim.wire import encode

KEY = bytes(range(16))  # yalnızca test anahtarı


def test_sirasi_degisen_sos_kaybolmaz():
    t = [1000.0]
    db = Database()
    gw = Gateway(db, KEY, clock=lambda: t[0])
    node = Sender(5, KEY, PersistentCounter({}, block=64))
    sos = encode(node.seal(1, 1, PacketType.DATA, encode_report(2, 3, 4, 80, 1, "SOS")))
    durum = encode(node.seal(1, 1, PacketType.DATA, encode_report(1, 3, 4, 80, 0, "")))
    acks_durum = gw.on_frame(durum, rssi=-70)  # önce sonraki sayaçlı paket
    t[0] += 2
    acks_sos = gw.on_frame(sos, rssi=-70)  # sonra ilk üretilen
    assert acks_durum and acks_sos
    kinds = sorted(m["kind"] for m in db.messages(10))
    assert kinds == [1, 2]
    uids = {m["uid"] for m in db.messages(10)}
    assert len(uids) == 2
