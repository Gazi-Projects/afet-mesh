"""Raspberry Pi bağlantısı: SPI0 CE0 ve RESET = GPIO25 (docs/kurulum/ra02-baglanti.md)."""
import shutil
import subprocess
import time

RESET_GPIO = 25


def open_spi(bus=0, device=0, speed_hz=1_000_000):
    import spidev  # yalnızca Pi'de kurulu: gateway/radio/requirements-pi.txt

    spi = spidev.SpiDev()
    spi.open(bus, device)
    spi.max_speed_hz = speed_hz
    spi.mode = 0
    return spi


def spi_xfer(spi):
    return lambda data: bytes(spi.xfer2(list(data)))


def pi_reset():
    """RESET'i Pi'nin pinctrl aracıyla düşürüp bırakır (ek Python paketi gerekmez)."""
    tool = shutil.which("pinctrl")
    if tool:
        subprocess.run([tool, "set", str(RESET_GPIO), "op", "dl"], check=True)
        time.sleep(0.01)
        subprocess.run([tool, "set", str(RESET_GPIO), "ip", "pn"], check=True)  # bırak: modül kendi çeker
    time.sleep(0.01)
