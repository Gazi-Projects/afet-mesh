"""ESP8266 portal sayfası: üretilen başlık dosyası kaynak HTML ile aynı olmalı (elle düzenlenmez)."""
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def test_baslik_guncel():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "esp_sayfa.py"), "--denetle"])
    assert r.returncode == 0, "portal_page.html değişti: python scripts/esp_sayfa.py çalıştırın"


def test_taslak_protokol_sabitleri():
    ino = open(os.path.join(ROOT, "firmware", "esp8266", "portal", "portal.ino"), encoding="utf-8").read()
    assert '"MSG,%u,%ld,%ld,%ld,%ld,%s"' in ino  # STM32 çözücüsünün beklediği alan sırası
    assert "TEXT_MAX = 24" in ino
    page = open(os.path.join(ROOT, "firmware", "esp8266", "portal", "portal_page.html"), encoding="utf-8").read()
    assert "MAX = 24" in page and "/gonder" in page and "/durum?seq=" in page and "/yol" in page
