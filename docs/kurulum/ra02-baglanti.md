# Ra-02 (SX1278, 433 MHz) bağlantı planı

**Uyarılar (önce okuyun)**
- Modül **3,3 V** ile çalışır (veri sayfası 2,5-3,7 V). **5 V'a asla bağlamayın.** Satıcı sayfası "3V-5V" yazsa bile.
- Kartları ve modülü **kapalı** bağlayın; 3V3 ve GND'yi en son takın.
- **Anten takılı değilken yayın yapmayın.** Yazılım gücü zaten 10 dBm'e (BTK 10 mW e.r.p.) sınırlar.
- 3V3 ile GND arasına modüle yakın 100 µF ve 100 nF kondansatör takın (elektrolitikte uzun uç +).
- Pin aralığı 2,54 mm olmalı; çıplak Ra-02 2 mm'dir ve dupont takılmaz.

## Pin planı (STM32F407G-DISC1, SPI2; kartta doğrulanacak)
| Ra-02 pini | STM32 pini | Görev |
|---|---|---|
| 3.3V | 3V | Besleme |
| GND | GND | Ortak toprak |
| NSS | PB12 | SPI çip seçimi |
| SCK | PB13 | SPI saat |
| MISO | PB14 | SPI veri (çipten karta) |
| MOSI | PB15 | SPI veri (karttan çipe) |
| RESET | PE7 | Çip sıfırlama |
| DIO0 | PE8 | Yayın/alım bitti kesmesi (yazmaç yoklamasıyla da çalışır, zorunlu değil) |

SPI1 (PA5-PA7) kartın ivmeölçeriyle paylaşıldığı için kullanılmadı.

## Yazılım
Sürücü: `firmware/drivers/sx127x/sx127x.[ch]` (SPI ve RESET `sx127x_hal_t` ile verilir, test: `pytest firmware/tests/test_sx127x.py`).
Varsayılan ayar: 433,175 MHz, SF7, 125 kHz, CR 4/5, 10 dBm, eşzamanlama sözcüğü 0x12.

## Yasal çerçeve (BTK Tablo-1, madde 15a)
433,05-434,79 MHz, 10 mW e.r.p., görev çevrimi en fazla %10. Sürücü bandın dışına çıkan frekansı ve 10 dBm üstü gücü kabul etmez; protokol %1 görev çevrimi uygular.

## Raspberry Pi 4 bağlantısı (gateway)
Pi **kapalıyken** bağlayın (`sudo shutdown -h now`, fişi çekin). Pin numarası, 40'lı başlıktaki fiziksel sıradır (1 numara microSD tarafındaki iç köşe).

| Ra-02 pini | Pi fiziksel pin | Pi adı |
|---|---|---|
| 3.3V | 1 | 3V3 (**2 ve 4 numaralı pinler 5 V'tur, kullanmayın**) |
| GND | 6 | GND |
| MOSI | 19 | GPIO10 |
| MISO | 21 | GPIO9 |
| SCK | 23 | GPIO11 |
| NSS | 24 | GPIO8 (CE0) |
| RESET | 22 | GPIO25 |
| DIO0 | bağlanmaz | sürücü yazmaç yoklaması yapar |

Yazılım hazırlığı (bir kez):
```
sudo raspi-config nonint do_spi 0                     # SPI'yi aç (kapatmak için: do_spi 1)
venv/bin/pip install -r gateway/radio/requirements-pi.txt
venv/bin/python -m gateway.radio.probe                # bağlantı testi, yayın yapmaz
venv/bin/python -m gateway.radio.run                  # gateway (MESH_AES_KEY gerekir, anten takılı olmalı)
```
