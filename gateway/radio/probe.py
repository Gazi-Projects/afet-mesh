"""Modül bağlantı testi (yayın yapmaz):  venv/bin/python -m gateway.radio.probe"""
from gateway.radio.hw import open_spi, pi_reset, spi_xfer
from gateway.radio.sx127x import CHIP_VERSION, REG_VERSION, SX127x


def main():
    spi = open_spi()
    try:
        radio = SX127x(spi_xfer(spi), pi_reset)
        pi_reset()
        version = radio.read(REG_VERSION)
        if version == CHIP_VERSION:
            print("Sürüm 0x12: SX1278 cevap veriyor, kablolama tamam.")
        else:
            print(f"Sürüm 0x{version:02X}: cevap yok. 0x00/0xFF ise MISO, NSS, SCK veya besleme bağlantısına bakın.")
    finally:
        spi.close()


if __name__ == "__main__":
    main()
