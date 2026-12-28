# Afet Mesh Ağı

LoRa tabanlı, kendini onaran afet iletişim ağı. Bilgisayar Mühendisliği bitirme projesi.

Baz istasyonu ve elektrik altyapısı çöktüğünde STM32 saha/röle düğümleri çok hoplu bir mesh kurar. Raspberry Pi gateway verileri toplar, yerel panelde gösterir; internet bulunduğunda veriler uzak sunucuya kayıpsız aktarılır.

## Afetzede uygulaması (Android)
[![Google Play'den indirin](https://img.shields.io/badge/Google%20Play-Afet%20Mesh-34A853?logo=googleplay&logoColor=white)](https://play.google.com/store/apps/details?id=org.afetmesh.app)

**[Afet Mesh: İnternetsiz Yardım](https://play.google.com/store/apps/details?id=org.afetmesh.app)** uygulaması afetten önce telefona kurulur. Telefon "Afet-Mesh" Wi-Fi ağını (düğümdeki ESP8266) görünce yardım çağrısını, kişi sayısını, kısa notu ve GPS konumunu düğüme iletir. Yakında düğüm yoksa mesaj telefonda bekler, ağ görününce kendiliğinden gider. İnternetsiz afet rehberi de içerir. Kaynak kodu: [android/](android/), gizlilik politikası: [gizlilik-politikasi.html](https://gazi-projects.github.io/afet-mesh/android/play/gizlilik-politikasi.html).

<p align="center">
  <img src="docs/img/android/yardim.png" width="220" alt="Durum bildirme ekranı">
  <img src="docs/img/android/mesajlarim.png" width="220" alt="Ağ bekleyen mesaj">
  <img src="docs/img/android/rehber.png" width="220" alt="İnternetsiz afet rehberi">
</p>

## Özellikler
- Çok hoplu, self-healing yönlendirme (HELLO, hop-hop ACK, yedek yol)
- AES-128-CCM ile şifreleme ve doğrulama, tekrar oynatma ve klon tespiti
- Saha raporu: GPS konumu, hareketsizlik süresi (IMU), güç ölçümü (INA219)
- Komşu raporu: her düğüm duyduğu komşuların RSSI/SNR ortalamasını yollar (GPS'siz konum için girdi)
- GPS'siz konum tahmini: RSSI + IMU + Kalman (simülasyonda doğrulandı, sahada ölçülecek)
- Raspberry Pi gateway, SQLite, çevrimdışı çalışan panel
- Fırsatçı internet köprüsü: kalıcı kuyruk, çift kayıt önleme

## Mimari
```
 STM32 düğümleri  --LoRa 433 MHz-->  (röle düğümleri)  --LoRa-->  Raspberry Pi gateway  --internet varsa-->  uzak sunucu
 Ra-02, GPS, IMU, INA219                                           alıcı, SQLite, panel, köprü
```
Radyo: Ra-02 (SX1278), 433,175 MHz, SF7, 10 dBm (BTK Tablo-1 15a sınırları içinde). Protokol ayrıntısı: [docs/protokol.md](docs/protokol.md), güvenlik: [docs/guvenlik.md](docs/guvenlik.md).

## Durum
Adım listesi: [docs/yol-haritasi.md](docs/yol-haritasi.md). Ölçümler ve faz ayrıntıları: [docs/sonuclar.md](docs/sonuclar.md).

| Faz | İçerik | Durum |
|---|---|---|
| 0 | Python simülasyonu | tamam |
| 1 | Pi gateway, panel, internet köprüsü | tamam, Raspberry Pi 4 üzerinde çalışıyor |
| 2 | STM32 protokol çekirdeği (C), AES-CCM | tamam, kartta doğrulandı |
| 3 | Gerçek LoRa | büyük ölçüde tamam: gateway ile 2 düğüm, 2 sekmeli iletim, röle iyileşmesi ölçüldü; 3 sekme için üçüncü düğüm bekliyor |
| 4 | GPS, IMU, INA219, TFT, ESP8266 | sürücüler, saha ve komşu raporu, gateway tarafı yazıldı, testten geçti; modül lehimi ve kartta deneme bekliyor. TFT, tuş takımı, ESP8266, PIN yapılmadı |
| 5 | Ölçüm, saha testi, rapor | saha test araçları hazır; açık alan testi lehim sonrası |

## Öne çıkan sonuçlar
| Konu | Sonuç |
|---|---|
| Hop-hop ACK (3 hop, %20 kayıp) | PDR %43 → %94 |
| Çarpışma (8 düğüm) | PDR %21,7 → %99,4 (CSMA + ACK) |
| Self-healing, simülasyon | ~5 sn (ACK hatası tespitiyle, HELLO periyodundan bağımsız) |
| Gerçek donanım, röle gücü kesilince | veri Pi'ye 32 sn ve 38 sn sonra yeniden ulaştı |
| Gerçek donanım, 3,5 m | PDR 1,00, RSSI -51 dBm, SNR 9,8 dB |
| Güvenlik | sahte, tekrar oynatılan ve klon kareler reddedildi; AES-CCM 288 µs (STM32, 168 MHz) |
| Konum, yalnız RSSI (simülasyon) | hata 88-266 m; IMU + Kalman ile 50-150 m |
| Bellek (STM32) | 19,4 KB RAM, ~6 KB flash (protokol çekirdeği) |

## Hızlı başlangıç
Simülasyon ve testler (proje kökünden):
```
python -m venv venv
# Windows: venv\Scripts\activate    Linux: source venv/bin/activate
pip install -r requirements.txt
python -m pytest sim/tests gateway/tests firmware/tests -q    # tüm testler
python -m sim.node                                            # simülasyon deneyleri
python -m gateway.dashboard.app --demo                        # panel demosu: http://127.0.0.1:8000
```
Donanım (Windows, STM32CubeIDE kurulu; Pi kurulumu: [docs/kurulum/pi-kurulum.md](docs/kurulum/pi-kurulum.md)):
```
python scripts/dugum.py kartlar                                  # bağlı kartların seri numaraları
python scripts/dugum.py yukle 2 --sn <SN> --sensor               # düğüm 2'yi derle ve yükle (anten takılı olmalı)
python -u -m gateway.radio.run --origin <enlem>,<boylam> --kayit saha.csv    # Pi'de gateway
python scripts/saha_analiz.py gateway.db --kaydet saha           # menzil, RSSI, teslim oranı analizi
```
Anahtar repoya girmez: düğümler ve gateway ortak anahtarı `MESH_AES_KEY` ortam değişkeninden alır.

## Klasörler
| Klasör | İçerik |
|---|---|
| `sim/` | Python simülasyonu, konum prototipi, güvenlik |
| `firmware/` | STM32: `core/` (donanımdan bağımsız C), `drivers/`, `apps/`, `tests/` |
| `gateway/` | Raspberry Pi: alıcı, panel, köprü, radyo |
| `remote-server/` | Uzak sunucu demosu |
| `android/` | Afetzede Android uygulaması (Kotlin, Jetpack Compose), Play Store dosyaları |
| `hardware/` | Malzeme listesi, şemalar |
| `docs/` | Protokol, güvenlik, yol haritası, kurulum, ölçümler, rapor |
| `scripts/` | Derleme, yükleme, düğüm ve saha analizi betikleri |

## Yazarlar
Ayşe Akdoğan, Melih Ali Çağman — Danışman: Prof. Fecir Duran
