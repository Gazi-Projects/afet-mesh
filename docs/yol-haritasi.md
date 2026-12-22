# Afet Mesh Ağı — Yol Haritası

Projeyi baştan sona **numaralı adımlara** böler. Her adım küçüktür: bir kavram + birkaç kod bloğu + çalıştırıp doğrulama. Bir adım bitince kutusu işaretlenir (`[x]`).
Konum: `docs/yol-haritasi.md`. Takvim 13 hafta içindir; donanım gecikirse Faz 0–2 radyosuz ilerler.

**İşaretler:** `[x]` tamam, `[~]` kod hazır ve bilgisayarda doğrulandı, kartta doğrulama bekliyor, `[ ]` başlanmadı.

**Donanım sütunu:** ✅ şu an elimizde var · 🛒 sipariş gerekir

---

## Faz 0 — Hazırlık ve Python simülasyonu (Hafta 1–3)
Amaç: protokolü donanımsız tasarlayıp doğrulamak, ilk grafikleri üretmek.

| # | Adım | Ne yapılır / çıktı | Donanım |
|---|------|--------------------|---------|
| 00 | [x] Ortam kurulumu | Repo klonu, Python venv, VS Code, git kimliği, `.gitignore` kontrolü, README, ilk commit | ✅ |
| 01 | [x] Düğümler ve radyo menzili | `Node` sınıfı, 2D yerleşim, log-mesafe kayıp modeli ile RSSI, "kim kimi duyar" komşuluk | ✅ |
| 02 | [x] Olay tabanlı simülasyon motoru | Zaman, olay kuyruğu, LoRa airtime formülü (SF, BW, CR, payload), duty cycle sayacı | ✅ |
| 03 | [x] Paket yapısı, HELLO, komşu tablosu | Paket alanları, periyodik HELLO, komşu tablosu (ID, RSSI, son görülme) | ✅ |
| 04 | [x] Distance-vector yönlendirme | Gateway'e mesafe, sıra numarası, en iyi komşu seçimi, döngü önleme | ✅ |
| 05 | [x] Veri iletimi | DATA paketi, TTL, çift paket bastırma, hop-hop ACK, sınırlı yeniden deneme | ✅ |
| 06 | [x] Kanal erişimi | Çarpışma modeli, dinle-sonra-konuş, rastgele backoff | ✅ |
| 07 | [x] Self-healing | Düğüm arızası, HELLO zaman aşımı, RERR, alternatif rota, **iyileşme süresi** ölçümü | ✅ |
| 08 | [x] Deney altyapısı | PDR, gecikme, iyileşme süresi; çoklu tekrar, CSV çıktı, Matplotlib grafikleri | ✅ |
| 09 | [x] GPS'siz konum prototipi | RSSI→mesafe, multilateration, IMU ölü hesap, Kalman filtresi, hata (m) analizi | ✅ |
| 10 | [x] Güvenlik prototipi | AES-CCM (Python), nonce/sayaç, replay reddi, klon/sayaç anomali tespiti | ✅ |

**Faz 0 çıktısı:** çalışan simülasyon + iyileşme süresi ve PDR grafikleri (README için).

---

## Faz 1 — Raspberry Pi gateway, sahte radyo ile (Hafta 4–5)
Amaç: gerçek radyo olmadan gateway yazılımını tamamlamak.

| # | Adım | Ne yapılır / çıktı | Donanım |
|---|------|--------------------|---------|
| 11 | [x] Pi hazırlığı | İşletim sistemi, SSH, Python ortamı, repo klonu (Pi 4'e kuruldu: docs/kurulum/pi-kurulum.md) | ✅ (microSD, 5 V/3 A güç doğrulanacak) |
| 12 | [x] Paket çözücü ve SQLite | Paket doğrulama/çözme, veritabanı şeması, kayıt | ✅ |
| 13 | [x] Sahte radyo ile besleme | Simülasyon çıktısını alıcı servise akıtan mock radyo | ✅ |
| 14 | [x] Dashboard sunucusu | FastAPI uç noktaları, canlı veri (WebSocket/SSE) | ✅ |
| 15 | [x] Dashboard arayüzü | Harita (Leaflet, çevrimdışı altlık), düğüm listesi, ağ sağlığı, mesajlar | ✅ |
| 16 | [x] Fırsatçı köprü | Kalıcı kuyruk, bağlantı izleyici, uzak sunucu (FastAPI), benzersiz ID ile çift kayıt önleme, kes/aç demosu | ✅ |

**Faz 1 çıktısı:** dashboard + köprü demosu (internet kapat/aç).

---

## Faz 2 — STM32 protokol çekirdeği (Hafta 5–7)
Amaç: protokolü C'ye taşıyıp STM32'de radyosuz (UART ile) çalıştırmak.

| # | Adım | Ne yapılır / çıktı | Donanım |
|---|------|--------------------|---------|
| 17 | [~] CubeIDE/CubeMX projesi | HAL projesi, SWV `printf`, iki kart arası UART kablolaması (TX↔RX çapraz, ortak GND, 3.3 V) | ✅ + 🛒 USB-TTL (3.3 V) önerilir |
| 18 | [~] Radyo soyutlaması | `radio_if.h` arayüzü + UART sahte radyo sürücüsü | ✅ |
| 19 | [x] Paket serileştirme | Pakete çevirme/ayrıştırma, CRC; bilgisayarda birim test | ✅ |
| 20 | [x] HELLO ve komşu tablosu (C) | Simülasyondaki mantığın C karşılığı | ✅ |
| 21 | [x] Yönlendirme, iletme, ACK (C) | Distance-vector, çift paket bastırma, ACK | ✅ |
| 22 | [~] Self-healing (C) | Zaman aşımı, RERR, alternatif rota; 3–4 kartta zincir ve arıza testi | ✅ |
| 23 | [~] Güvenlik (C) | AES-128 CCM (tiny-AES-c/mbedTLS), donanım RNG, replay koruması | ✅ |
| 24 | [~] Zamanlayıcılar ve duty cycle | Airtime sayacı, periyodik görevler, düşük güç hazırlığı | ✅ |

**Faz 2 çıktısı:** birden çok STM32 kartında çalışan self-healing protokol (radyosuz).

---

## Faz 3 — Gerçek LoRa (Hafta 7–8)
Amaç: sahte radyoyu gerçek radyoyla değiştirmek, ölçüm yapmak.

| # | Adım | Ne yapılır / çıktı | Donanım |
|---|------|--------------------|---------|
| 25 | [x] SX127x (Ra-02, 433 MHz) sürücüsü | Sürücü ve güç/bant sınırı yazıldı, sahte çipte test edildi; iki STM32 arasında gerçek LoRa ping'i alındı (RSSI -42...-49 dBm, 1-2 m) | ✅ 2 Ra-02 |
| 26 | [ ] Radyo ölçümü ve kalibrasyon | Gerçek RSSI/SNR/airtime; simülasyon parametrelerini gerçekle eşleştirme | 🛒 |
| 27 | [~] 3-hop zincir | 2 sekmeli iletim gerçek donanımda doğrulandı (düğüm 2 → düğüm 3 → Pi, yazılım süzgeci ile; yol maliyeti 2, 14 + 30 mesaj, alarm yok); radyo sağlık kontrolü eklendi, gateway modülünün kendiliğinden sıfırlanması yaklaşık 1 sn içinde veri kaybı olmadan onarılıyor; röle gücü kesilip geri takılınca düğüm 2'nin verisi 32 sn ve 38 sn'de (iki ölçüm) yeniden Pi'ye ulaştı; 3 sekme ve gerçek self-healing için en az 2 düğüm daha ve alternatif yol gerek | 🛒 Ra-02 |
| 28 | [x] Gateway'e gerçek radyo | Pi gateway (run.py) gerçek Ra-02 ile çalışıyor: iki STM32 düğümü (2 ve 3) şifreli rapor yolluyor, Pi doğrulayıp SQLite'a yazıyor ve ACK dönüyor (düğüm başına 9/9 mesaj, alarm yok); güvenlik sayacı flash'ta, reset'ten sonra replay alarmı yok | ✅ Ra-02 |

---

## Faz 4 — Saha düğümü özellikleri (Hafta 9–11)

| # | Adım | Ne yapılır / çıktı | Donanım |
|---|------|--------------------|---------|
| 29 | [~] GPS ve beacon | NMEA ayrıştırıcı ve `gpstest` yazıldı, bilgisayarda test edildi; kartta ve beacon bekliyor | ✅ GPS (lehim bekliyor) |
| 30 | [~] TFT radar ve tuş takımı | Göreli konum ekranı, menü, SOS türleri; ILI9341 ve 4x4 tuş sürücüleri, arayüz (`firmware/core/ui.c`), radar hesabı yazıldı ve bilgisayarda test edildi; kartta deneme bekliyor (`docs/kurulum/tft-tus-kurulum.md`) | TFT ILI9341, 4x4 tuş (elde) |
| 31 | [~] PIN, duress PIN, check-in | Tuzlu hash, kalıcı deneme sınırı, zorlama PIN'i ile sessiz alarm, check-in ve kaçırılan check-in (`firmware/core/pin.c`); ağ üzerinden challenge-response bilerek yapılmadı (gerekçe `docs/guvenlik.md`); kartta deneme bekliyor | tuş takımı (elde) |
| 32 | [~] ESP8266 captive portal | Wi-Fi AP, hazır durum düğmeleri, UART ile STM32'ye iletim; STM32 tarafı (`firmware/core/help_msg.c`, USART3 PD8/PD9, `--esp`) ve ESP8266 taslağı yazıldı, protokol bilgisayarda test edildi; ESP8266 derleme ve kartta uçtan uca deneme bekliyor (`docs/kurulum/esp8266-kurulum.md`) | 🛒 ESP8266 (elde) |
| 51 | [~] Yardım mesajı arayüzü | Tür 7 yardım mesajı (durum, kişi sayısı, konum, 24 B not), gateway çözücü ve veritabanı, panel akışı, `/yardim` portal prototipi, PWA kararı; tasarım `docs/mesaj-arayuzu.md`. ESP8266/STM32 tarafı adım 32 | ✅ |
| 33 | [~] GPS'siz konum (donanım) | MPU-6050 sürücüsü ve I2C yazıldı, test edildi; kartta ve Kalman bağlama bekliyor | ✅ IMU (lehim bekliyor) |
| 34 | [~] Enerji yönetimi | INA219 sürücüsü yazıldı, test edildi; kartta, uyku modları ve enerji modeli bekliyor | ✅ INA219 (lehim bekliyor) |
| 33b | [ ] GPS'siz konum doğrulaması | Sahada GPS'li düğümlerle gerçek konum (ground truth) alınır; aynı turda RSSI ve IMU kaydedilir; GPS'siz tahmin (RSSI + IMU + Kalman) çevrimdışı çalıştırılıp GPS'e karşı hata (m) ölçülür. Rapora IMU ham özeti (ivme/yön) eklenir. İyileştirme notları aşağıda | ✅ GPS, IMU |
| 35 | [ ] Opsiyoneller | Tamper anahtarı, 3D baskı kasa, Android uygulaması (zaman kalırsa) | 🛒 |

---

## Faz 4b — Doğruluk ve sağlamlık (testlerde yüksek doğruluk için)
Amaç: ölçümleri güvenilir yapmak ve ağı sahada daha dayanıklı kılmak. Proje amacı değişmez; bunlar ölçüm kalitesi ve dayanıklılık iyileştirmeleridir. Her madde ölçümle doğrulanır, doğrulanmadan başarı iddia edilmez.

| # | Adım | Ne yapılır / çıktı | Durum |
|---|------|--------------------|-------|
| 39 | [~] Komşu RSSI/SNR raporu | Düğüm her komşu için RSSI/SNR üstel ortalaması tutar, her 4. raporda en güçlü 4 komşuyu rapor türü 5 ile yollar; gateway `link_samples` tablosuna yazar (`/api/links`). Bilgisayarda test edildi, kartta bekliyor | ✅ |
| 40 | [~] Gecikme (RTT) ölçümü | Düğüm kendi DATA'sının ilk gönderiminden sekme ACK'ine geçen süreyi ölçer (CSMA ve görev çevrimi beklemesi dahil, yeniden gönderilenler sayılmaz); son/ortalama/en büyük RTT sağlık raporunda (tür 6). Bilgisayarda test edildi, kartta bekliyor. Not: bu sekme gecikmesidir; çok sekmeli uçtan uca gecikme için saat eşitlemesi gerekir | ✅ |
| 41 | [~] Düğüm sağlık sayaçları | Gönderilen, onaylanan, yeniden gönderilen, vazgeçilen, yol yok, güvenlik düşen, CRC hatalı, süzülen, modül arızası ve açılış süresi sağlık raporunda (her 8. raporda bir); gateway `health_samples` tablosuna yazar (`/api/node_health`), `saha_analiz.py` sekme teslim oranı ve yeniden gönderim oranını çıkarır. Kartta bekliyor | ✅ |
| 42 | [~] GPS süzme | `firmware/drivers/gps/gps_filter.c`: HDOP > 2,5 veya uydu < 5 ise fix reddedilir; son konumdan, süreye göre erişilemeyecek (en çok 10 m/sn + 15 m pay) fix reddedilir, 5 ret sonrası yeniden kilitlenir; hareketsizken (IMU 10 sn) son 16 konumun kayan ortalaması alınır; son iyi konum 2 dk tutulur. Simüle 5 m gürültüde ortalama hatayı yarıdan fazla düşürdü (bilgisayar testi); gerçek GPS ile kartta bekliyor | ✅ |
| 43 | [~] Gateway'de SNR kaydı | Gateway doğrudan aldığı her karenin SNR'ını `messages.snr` ve `nodes.last_snr` alanlarına yazar; `saha_analiz.py` mesafe kovalarında SNR ortalamasını da verir. Bilgisayarda test edildi, gerçek radyoyla sahada doğrulanacak | ✅ |
| 44 | [~] SF seçeneği | Düğümde `-DLORA_SF` (`dugum.py --sf 9`), gateway'de `--sf`; yayın süresi katlandığı için rapor ve HELLO periyodu SF'ye göre otomatik uzar (`sim/duty_plan.py`: SF7 15 sn, SF9 49 sn, SF10 91 sn rapor periyodu); SF uyumsuzluğunda gateway 2 dk kare alamazsa uyarı verir. Menzil–gecikme–duty cycle karşılaştırması sahada yapılacak | ✅ |
| 45 | [~] IMU kalibrasyonu | `firmware/drivers/mpu6050/imu_calib.c`: kart 3 sn hareketsizken jiroskop ofseti (kayan ortalama, dönen kart örnekleri atılır) ve ivme ölçeği (|a| = 1 g) kendiliğinden öğrenilir; hareket izleyici kalibre değerleri kullanır; rapor bayrağı `kalibre` ofset oturunca açılır. Simüle ofsette (4,2 / -7,8 / 1,5 derece/sn) ofset kalıntısı < 0,3 derece/sn (bilgisayar testi). `sensortest` 20 sn hareketsiz tutulunca öğrenilen ofseti yazar. Kartta bekliyor. Eksen başına ivme ofseti (6 konumlu kalibrasyon) yapılmadı | ✅ |
| 46 | [~] Simülasyon kalibrasyonu | `scripts/sim_kalibre.py`: sahada uydurulan yol kaybı üssü, 1 m kaybı ve hassasiyetle menzil tahminini simülasyon varsayılanıyla karşılaştırır, ölçülen menzile göre hata yüzdesi ve `sim/mesh_sim.py` için sabit önerisi verir. Araç hazır, saha verisi bekliyor | sahadan sonra |
| 47 | [~] Tekrarlı ölçüm protokolü | `scripts/tekrar_ozet.py`: ortalama, standart sapma, aralık ve t dağılımıyla %95 güven aralığı (grup sütununa göre); 3'ten az tekrarda uyarır. Saha kılavuzunda her deney en az 3 tekrar. Araç hazır, ölçüm bekliyor | sahada |
| 48 | [~] Store-and-forward | `firmware/core/report_queue.c`: yol yokken saha raporları 8'lik FIFO kuyruğa alınır (doluysa en eski atılır), yol gelince 2 sn aralıkla sırayla yollanır. Geç gelen rapor "gecikmeli" bayrağı taşır; `saha_analiz.py` bunları RSSI-mesafe analizine katmaz (konum ile alınış anı farklı). Kuyruk RAM'de, yeniden başlatmada kaybolur. Bilgisayarda test edildi, kartta bekliyor | ✅ |
| 49 | [~] Bağımsız watchdog (IWDG) | `firmware/drivers/f407disc/wdt.c`: 10 sn nominal (RC saat yüzünden gerçek 6-16 sn), ana döngüde besleme; takılırsa kart kendini sıfırlar. Açılışta sıfırlama nedeni okunur, watchdog sıfırlaması sağlık raporunda ve panel/analizde görünür. Hata ayıklayıcı durdurunca watchdog durur. Kartta bekliyor | ✅ |
| 50 | [x] Pi servisi | `gateway/deploy/afet-gateway.service`: LoRa alıcı açılışta kendiliğinden başlar, çökerse yeniden başlar (`.env` içindeki `GATEWAY_ARGS` ile seçenekler). Gateway saat gerideyse uyarır (RTC yok); RTC kurulumu belgelendi (modül yok, isteğe bağlı). Pi'de `systemctl enable` yapılacak | ✅ |

**Karar:** manyetometre (pusula) alınmayacak; GPS'siz konumda yön için yalnızca jiroskop kullanılır ve sınır olarak raporlanır (RSSI ile Kalman bunu bastırır).

---

## Faz 5 — Final (Hafta 12–13)

| # | Adım | Ne yapılır / çıktı |
|---|------|--------------------|
| 36 | [ ] Ölçüm kampanyası | PDR, gecikme, iyileşme süresi, duty cycle, enerji, konum hatası; tekrarlı deneyler ve grafikler |
| 37 | [ ] Saha testi | Açık alanda uçtan uca demo, menzil, GPS doğruluğu |
| 38 | [ ] Rapor, sunum, demo | Rapor son hali, README'nin tamamlanması, demo videosu/GIF |

---

## Her adımın akışı
1. Kavram ve amaç anlatılır (neden bu adım?).
2. Kod küçük bloklar halinde yazılır; her blok açıklanır.
3. Çalıştırılıp beklenen çıktı doğrulanır.
4. Adım PDF'i hazırlanır (`docs/adimlar/`, yerelde kalır).
5. Küçük, anlamlı bir commit atılır (`feature/...` dalı, mesajı biz yazarız).

## Öncelik ve kesinti kuralı
Çekirdek: Faz 0 + Faz 2 + Faz 3 (mesh ve self-healing). Zaman daralırsa ilk çıkarılacaklar: adım 35 (Android, güneş paneli, kasa), sonra 34 ve 32.

## GPS'siz konum için iyileştirme notları (savunmaya hazırlık)
Simülasyonda yalnız RSSI ile hata 88-266 m, Kalman ile 50-150 m çıktı. Gerçek ölçümde hatayı düşürmek için denenecekler (her biri ölçümle doğrulanacak, doğrulanmadan başarı iddia edilmeyecek):
1. **Gerçek ortama kalibrasyon:** yol kaybı üssü n ve 1 m kaybı sahada uydurulur (`scripts/saha_analiz.py`); simülasyondaki n = 3,5 yerine ölçülen değer kullanılır. Gölgeleme hatasının büyük kısmı yanlış model parametresinden gelir.
2. **RSSI süzme:** her bağlantı için birden çok rapor üzerinde ortalama/medyan (kısa kayan pencere); tek örnekteki 6-8 dB sapmayı bastırır.
3. **SNR ve RSSI birlikte:** gürültü tabanına yakın zayıf bağlantılarda RSSI yanıltıcıdır; SNR düşükse ağırlık azaltılır.
4. **Ağırlıklı en küçük kareler:** yakın çapa daha güvenilir (log-mesafe hatası mesafeyle büyür); ağırlık 1/mesafe² gibi seçilir.
5. **Çapa sayısı ve dağılımı:** gateway + 2 GPS'li düğüm = 3 çapa; çapalar tek doğru üzerinde değil üçgen oluşturmalı (geometrik hassasiyet, GDOP).
6. **IMU ile Kalman düzeltmesi:** yürüyüş adımı sayımı ve yön ile ölü hesap; Kalman'da süreç gürültüsü q ölçülen IMU gürültüsüne göre ayarlanır; hareketsizken (hareketsizlik bilgisi zaten raporda) konum donurulur, RSSI gürültüsü biriktirilmez.
7. **Hareket kısıtı:** aşırı hızlı sıçrayan tahminler (insan hızı sınırı) elenir.
8. **Çok sekmeli bağlantılar:** yalnız gateway'e doğrudan RSSI'ı olan düğümler konumlanır; çok sekmelide sekme sayısı kaba mesafe sınırı olarak kullanılır.
9. **Raporlama:** tek nokta yerine belirsizlik yarıçapı (örn. %68 hata dairesi) gösterilir; savunmada "kaba bölge" iddiası bununla ölçülür.
Savunmada gösterilecek: GPS'e karşı hata dağılımı (medyan, %90), iyileştirme adımlarının tek tek etkisi (kalibrasyon yok/var, süzme yok/var, Kalman yok/var).
