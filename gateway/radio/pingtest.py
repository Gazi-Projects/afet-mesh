"""İlk LoRa denemesi: STM32'nin ping'lerini yazdırır ve "pong" ile cevaplar.

  venv/bin/python -m gateway.radio.pingtest        (YAYIN YAPAR: anten takılı olmalı)
"""
import time

from gateway.radio.sx127x import SX127x

PREFIX = b"AFET ping "


def handle(radio):
    """Bir olayı işler; ping geldiyse cevaplar ve (metin, rssi, snr) döner."""
    event = radio.poll()
    if not event or event[0] != "rx":
        return None
    _, data, rssi, snr = event
    if data.startswith(PREFIX):
        radio.send(b"pong " + data[len(PREFIX):])
    return data.decode("ascii", errors="replace"), rssi, snr


def main():
    from gateway.radio.hw import open_spi, pi_reset, spi_xfer

    spi = open_spi()
    radio = SX127x(spi_xfer(spi), pi_reset)
    radio.begin()
    radio.start_rx()
    print("Dinliyorum (Ctrl+C ile çıkış)")
    count = 0
    try:
        while True:
            got = handle(radio)
            if got:
                count += 1
                print(f"{count}: {got[0]!r}  RSSI {got[1]:.0f} dBm  SNR {got[2]:.1f} dB")
            time.sleep(0.005)
    except KeyboardInterrupt:
        print(f"toplam {count} paket")
    finally:
        spi.close()


if __name__ == "__main__":
    main()
