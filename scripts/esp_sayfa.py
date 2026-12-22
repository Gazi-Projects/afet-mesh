"""ESP8266 portal sayfasını (portal_page.html) Arduino taslağının derleyeceği başlık dosyasına çevirir.

Kullanım (proje kökünden):  python scripts/esp_sayfa.py          # portal_page.h dosyasını yeniden üretir
                            python scripts/esp_sayfa.py --denetle  # başlık güncel mi? (testler kullanır)
Sayfayı değiştirirseniz bu betiği çalıştırın; portal_page.h elle düzenlenmez."""
import os
import sys

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware", "esp8266", "portal")
SRC = os.path.join(DIR, "portal_page.html")
OUT = os.path.join(DIR, "portal_page.h")


def render():
    with open(SRC, encoding="utf-8", newline="") as f:
        html = f.read().replace("\r\n", "\n")
    if ')rawliteral"' in html:
        raise SystemExit("sayfada )rawliteral\" dizisi olamaz")
    return ("// portal_page.html dosyasından scripts/esp_sayfa.py ile üretilir; elle düzenlemeyin.\n"
            "#pragma once\n#include <pgmspace.h>\n\n"
            'static const char PORTAL_PAGE[] PROGMEM = R"rawliteral(' + html + ')rawliteral";\n')


def main():
    text = render()
    if "--denetle" in sys.argv:
        cur = open(OUT, encoding="utf-8", newline="").read().replace("\r\n", "\n") if os.path.exists(OUT) else ""
        sys.exit(0 if cur == text else 1)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("yazıldı:", os.path.normpath(OUT), len(text), "bayt")


if __name__ == "__main__":
    main()
