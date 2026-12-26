"""Gateway'i gerçek radyoyla çalıştırır:  venv/bin/python -m gateway.radio.run

Anahtar MESH_AES_KEY ortam değişkeninden (32 onaltılık karakter) okunur; düğümlerle aynı olmalıdır.
"""
import argparse
import os
import time
from collections import deque

from gateway.radio.sx127x import ChipNotFound, Config, SX127x
from gateway.receiver.db import Database
from gateway.receiver.service import Gateway
from sim import duty_plan
from sim.lora import DutyCycle, airtime
from sim.security import load_key
from sim.wire import decode


def clock_warning(db, now):
    """Pi'nin saati (RTC yok) veritabanındaki son kayıttan geriyse uyarı metni, değilse None. Elektrik kesilince saat geri
    kalabilir; kayıtların zamanı ve saha analizinin saat aralığı bundan bozulur."""
    last = db.last_activity()
    if last is not None and now < last - 60:
        return ("UYARI: Pi saati veritabanındaki son kayıttan geride (RTC yok). Saati ayarlayın: "
                "sudo date -s \"YYYY-MM-DD HH:MM:SS\"")
    return None


class Link:
    """Radyo ile Gateway servisi arası: alınanı işler, ACK ve HELLO'ları %1 yayın süresi içinde gönderir."""

    def __init__(self, radio, gateway, hello_period=30.0, duty=None, hear=None):
        # hear: yalnızca bu düğümlerden (son sekme = last_hop) gelen kareler işlenir. Masa üstünde çok sekmeli
        # topolojiyi yazılımla zorlamak için; None = herkesi duy.
        self.hear = set(hear) if hear else None
        self.radio = radio
        self.gateway = gateway
        self.hello_period = hello_period
        self.duty = duty or DutyCycle()
        self.queue = deque(maxlen=16)
        self.next_hello = 0.0
        self.next_health = 1.0
        self.next_reply = 0.0
        self.radio_ok = True
        self.stats = {"rx": 0, "tx": 0, "crc_error": 0, "duty_wait": 0, "filtered": 0, "faults": 0}

    def _check_radio(self, now):
        """Saniyede bir modülü yoklar; yanıt vermiyorsa yeniden kurar."""
        if now < self.next_health:
            return
        self.next_health = now + 1.0
        if self.radio_ok:
            ok, version, op_mode = self.radio.health()
            if ok:
                return
            self.radio_ok = False
            self.stats["faults"] += 1
            print(f"{time.strftime('%H:%M:%S')} modül arızası: sürüm 0x{version:02X}, mod 0x{op_mode:02X}", flush=True)
        try:
            self.radio.begin()
        except ChipNotFound:
            return
        self.radio.start_rx()
        self.radio_ok = True
        print(f"{time.strftime('%H:%M:%S')} modül yeniden kuruldu", flush=True)

    def step(self, now):
        self._check_radio(now)
        event = self.radio.poll() if self.radio_ok else None
        if event and event[0] == "rx" and not self._heard(event[1]):
            self.stats["filtered"] += 1
            event = None
        if event and event[0] == "rx":
            self.stats["rx"] += 1
            self.queue.extend(self.gateway.on_frame(event[1], rssi=event[2], snr=event[3]))
        elif event and event[0] == "crc_error":
            self.stats["crc_error"] += 1
        if now >= self.next_hello:
            self.queue.append(self.gateway.hello_frame())
            self.next_hello = now + self.hello_period
        if now >= self.next_reply:  # panelden gelen ekip yanıtları ve onay bekleyen aşağı yön kareleri
            self.next_reply = now + 1.0
            self.queue.extend(self.gateway.poll_replies())
            self.queue.extend(self.gateway.down_tick())
        if self.radio_ok:
            self._send(now)
        return event

    def _heard(self, raw):
        if self.hear is None:
            return True
        try:
            return decode(raw).last_hop in self.hear
        except ValueError:
            return False

    def _send(self, now):
        if not self.queue or self.radio.tx_busy or self.radio.channel_busy():
            return
        cfg = self.radio.cfg
        duration = airtime(len(self.queue[0]), cfg.sf, cfg.bw_hz, cfg.cr - 4, cfg.preamble)
        if not self.duty.can_send(now, duration):
            self.stats["duty_wait"] += 1
            return
        if self.radio.send(self.queue.popleft()):
            self.duty.record(now, duration)
            self.stats["tx"] += 1


def main():
    from gateway.radio.hw import open_spi, pi_reset, spi_xfer

    parser = argparse.ArgumentParser(description="Afet mesh gateway (LoRa)")
    parser.add_argument("--db", default="gateway.db")
    parser.add_argument("--hear", help="yalnızca bu düğüm numaralarını duy (virgülle, örn. 3); çok sekmeli deney için")
    parser.add_argument("--sf", type=int, default=7, help="yayılma faktörü 7-12; ağdaki bütün düğümlerle aynı olmalı (varsayılan 7)")
    parser.add_argument("--kayit", help="alınan her kareyi CSV'ye yaz (saat, kaynak, tür, sıra, son sekme, RSSI, SNR, bayt); saha testi için")
    parser.add_argument("--origin", help="gateway'in konumu: enlem,boylam (derece); panelde (0,0) noktası olur. Verilmezse ilk alınan GPS konumu")
    args = parser.parse_args()
    if not os.environ.get("MESH_AES_KEY"):
        raise SystemExit("MESH_AES_KEY tanımlı değil: düğümlerle ortak anahtar gerekir (.env)")

    spi = open_spi()
    if not 7 <= args.sf <= 12:
        raise SystemExit("--sf 7 ile 12 arasında olmalı")
    radio = SX127x(spi_xfer(spi), pi_reset, Config(sf=args.sf))
    radio.begin()
    radio.start_rx()
    db = Database(args.db)
    warn = clock_warning(db, time.time())
    if warn:
        print(warn, flush=True)
    gateway = Gateway(db, load_key())
    if args.origin:
        lat, lon = (float(v) for v in args.origin.split(","))
        gateway.set_origin(lat, lon)
    link = Link(radio, gateway, hello_period=float(duty_plan.default_hello_period_s(args.sf)), hear=[int(x) for x in args.hear.split(",")] if args.hear else None)
    kayit = None
    if args.kayit:
        yeni = not os.path.exists(args.kayit) or os.path.getsize(args.kayit) == 0
        kayit = open(args.kayit, "a", encoding="utf-8", buffering=1)
        if yeni:
            kayit.write("saat,kaynak,tur,sira,son_sekme,rssi_dbm,snr_db,bayt\n")
    print(f"Gateway dinliyor, SF{args.sf}, HELLO {link.hello_period:.0f} sn (Ctrl+C ile çıkış)")
    last_rx = time.monotonic()
    try:
        while True:
            event = link.step(time.monotonic())
            if event and event[0] == "rx":
                last_rx = time.monotonic()
            elif time.monotonic() - last_rx > 120:
                last_rx = time.monotonic()
                print(f"{time.strftime('%H:%M:%S')} UYARI: 2 dakikadır kare alınmadı. Düğümler açık mı, anten takılı mı, "
                      f"düğümlerin SF'i {args.sf} ile aynı mı?", flush=True)
            if event and event[0] == "rx":
                try:
                    pkt = decode(event[1])
                    what = f"{pkt.ptype.name} kaynak {pkt.src} sıra {pkt.seq} son sekme {pkt.last_hop}"
                    row = f"{pkt.src},{pkt.ptype.name},{pkt.seq},{pkt.last_hop}"
                except ValueError:
                    what = "çözülemedi"
                    row = ",,,"
                if kayit:
                    kayit.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')},{row},{event[2]:.0f},{event[3]:.1f},{len(event[1])}\n")
                print(f"{time.strftime('%H:%M:%S')} alındı: {len(event[1])} bayt ({what}), RSSI {event[2]:.0f} dBm, SNR {event[3]:.1f} dB")
            time.sleep(0.005)
    except KeyboardInterrupt:
        print(link.stats)
    finally:
        gateway.close()
        if kayit:
            kayit.close()
        spi.close()


if __name__ == "__main__":
    main()
