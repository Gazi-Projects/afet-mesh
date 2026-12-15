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
    """RESET'e düşük darbe verip yüksekte bırakır (pinctrl ya da raspi-gpio, ek paket gerekmez).

    Pi, GPIO25'te varsayılan olarak pull-down uygular. Pini yalnızca bırakırsak
    çip resette kalır; bu yüzden darbeden sonra pini yüksek sürüyoruz.
    """
    tool = shutil.which("pinctrl") or shutil.which("raspi-gpio")
    if not tool:
        raise RuntimeError("pinctrl ya da raspi-gpio bulunamadı: RESET hattı sürülemiyor")
    pin = str(RESET_GPIO)
    subprocess.run([tool, "set", pin, "op", "dl"], check=True)
    time.sleep(0.01)
    subprocess.run([tool, "set", pin, "op", "dh"], check=True)
    time.sleep(0.02)  # çıkışta en az 5 ms beklenir
