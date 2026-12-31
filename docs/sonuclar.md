# Ölçümler ve faz ayrıntıları

Projenin her fazında yapılan işler, çalıştırma komutları ve ölçülen sonuçlar. Kısa özet için [ana README](../README.md), adım listesi için [yol haritası](yol-haritasi.md).

## Faz ayrıntıları ve ölçümler

### Faz 0: Python simülasyonu (adım 00-10, tamam)
Protokol önce donanımsız, bilgisayarda tasarlanıp ölçülüyor. Simülasyon: düğümler 2D düzlemde, log-mesafe yol kaybı modeliyle RSSI, olay tabanlı zaman, gerçek LoRa airtime formülü ve %1 duty cycle sayacı.

| Adım | Modül | Ne yapar |
|---|---|---|
| 00 | repo, venv | Git/GitHub, Python ortamı, klasör iskeleti |
| 01 | `sim/mesh_sim.py` | Düğüm, RSSI, "kim kimi duyar" (menzil sınırı ≈ 1050 m) |
| 02 | `sim/engine.py`, `sim/lora.py` | Olay motoru, airtime hesabı, duty cycle sayacı |
| 03 | `sim/packet.py`, `neighbor.py`, `radio.py`, `node.py` | Paket formatı, radyo ortamı, HELLO ile komşu keşfi |
| 04 | `sim/routing.py` | Distance-vector (DSDV tabanlı) yönlendirme, RSSI'ya duyarlı maliyet |
| 05 | `sim/node.py` | DATA, TTL, çift paket bastırma, hop-hop ACK, sınırlı yeniden deneme |
| 06 | `sim/radio.py`, `node.py` | Çarpışma modeli, CSMA, üstel backoff |
| 07 | `sim/routing.py`, `node.py` | Yedek aday tablosu, histerezis, ACK hatası tespiti, RERR, iyileşme süresi |
| 08 | `sim/experiment.py` | Çok tekrarlı deneyler, CSV ve grafik üretimi |
| 09 | `sim/localization/` | GPS'siz konum: RSSI'dan mesafe, multilateration, IMU ölü hesap, Kalman filtresi |
| 10 | `sim/security.py` | AES-128-CCM (4 bayt etiket), sayaçtan nonce, replay reddi, klon/sayaç anomali alarmı |

Çalıştırma (proje kökünden, venv açıkken):
```
python -m sim.node          # yönlendirme, veri, ACK, CSMA ve self-healing deneyleri
python -m sim.experiment    # 10 tohumlu taramalar, docs/olcumler/ altına CSV (veri/) ve grafik (grafikler/)
python -m sim.localization.multilat   # RSSI ile konum (çapa sayısı ve gürültü taraması)
python -m sim.localization.fusion     # IMU + RSSI + Kalman, hata grafiği
python -m sim.security                # güvenlik senaryoları (sahtecilik, replay, klon)
python -m pytest sim/tests -q         # güvenlik birim testleri
```
Protokolün ayrıntısı: [docs/protokol.md](protokol.md). Ham ölçümler: [docs/olcumler/veri/](olcumler/veri/), grafikler: [docs/olcumler/grafikler/](olcumler/grafikler/).

**Ana sonuçlar**

| Konu | Sonuç |
|---|---|
| LoRa airtime (20 bayt) | SF7: 56,6 ms, SF12: 1,319 s (≈ 23 kat); SF12'de %1 sınırı saatte en fazla 27 paket |
| Yol seçimi | RSSI'lı maliyet, zayıf doğrudan bağlantı yerine iki sağlam hop'u seçer; 96 yolluk taramada döngü yok |
| Hop-hop ACK (3 hop, %20 kayıp) | PDR %43,0 → %94,0 (%40 kayıpta %12,5 → %72,0); bedeli yeniden gönderim ve çift paket |
| Çarpışma (8 düğüm, eşzamanlı) | Çarpışma modeliyle PDR %21,7'ye düşer; CSMA ile %92,7, CSMA + ACK ile %99,4 |
| Yol kararsızlığı | Aday tablosu ve histerezisle hop değişimi 23-31'den 1'e düştü |
| İyileşme süresi (yalnız HELLO zaman aşımı) | Zaman aşımına (3 x HELLO periyodu) eşit: periyot 5 sn → 14,5 sn, 60 sn → 169 sn |
| İyileşme süresi (+ ACK hatası tespiti) | Periyottan bağımsız yaklaşık 5 sn (trafik varken) |
| Yük (CSMA ile, 8 düğüm) | Düğüm başına 4 sn'de bir pakette %99,5 teslim; 2 sn'de doyar (%66,5) |
| Yalnız RSSI ile konum (900 x 900 m, 5 çapa) | Gölgeleme 2 / 4 / 6 / 8 dB iken ortalama hata 88 / 158 / 219 / 266 m |
| IMU + RSSI + Kalman (sigma 4 dB, 60 dk) | Kalman hatayı sınırda tutar (≈ 50-150 m); yalnız IMU sapmaya bağlı olarak 40-200 m'ye kayar |
| Güvenlik: sahtecilik | Yükte 1 bit, kaynak adresi veya etiket değişince ya da yanlış anahtarla kare reddedilir; 20000 rastgele etiketin 0'ı kabul edildi |
| Güvenlik: replay ve sayaç | Aynı kare `dup`, eski kare `replay`; 16 bit sıra numarası taşması (65535 → 0) doğru çözülür; ek bayt maliyeti yok (etiket mevcut 4 bayt) |
| Güvenlik: yeniden başlatma ve klon | Kalıcı sayaç olmadan yeniden başlayan meşru düğüm klon gibi görünür (alarm); flash'a 64 karede bir yazan kalıcı sayaçla sorunsuz devam eder; geriden başlayan veya çok ileriden (>1024) başlayan klon reddedilir ve alarm verir |

![İyileşme süresi ve HELLO bedeli](olcumler/grafikler/sekil-iyilesme-suresi.png)

![Yük, PDR ve gecikme](olcumler/grafikler/sekil-yuk-pdr.png)

![Konum hatası: IMU, RSSI ve Kalman](olcumler/grafikler/sekil-konum-hatasi.png)

**Bulgular**
- İyileşme süresi, arızanın nasıl fark edildiğine bağlıdır. Yalnız HELLO zaman aşımına güvenen ağda HELLO periyodu iyileşmeyi doğrudan belirler; ACK hatası tespiti bunu yaklaşık 5 sn'de tutar ve HELLO periyodunun uzatılmasına izin verir (60 sn'de HELLO'nun yayın payı %0,09).
- 5 sn'lik HELLO periyodu SF7'de yasal %1 yayın sınırını aşar (%1,03); periyot en az 10 sn seçilmeli.
- Yeniden deneme, kanal erişimi (CSMA) olmadan neredeyse fayda sağlamaz ve çarpışmaları 3 katına çıkarır; güvenilirlik ve kanal erişimi birlikte tasarlanmalı.
- RERR bu topolojilerde ölçülebilir ek kazanç sağlamadı (ACK hatası tespiti ve yedek adaylar yetiyor).
- Sayaç tabanlı güvenlikte kritik nokta yeniden başlatmadır: sayaç kalıcı olmazsa meşru düğüm klon gibi görünür. Kalıcı sayaç (flash'a seyrek rezerv yazımı) hem bunu hem flash aşınmasını çözer. Tam çözülmeyen sınır: anahtarı çalan bir saldırgan sayacı biraz ileri başlatarak meşru düğümü susturabilir.
- RSSI tek başına konum için yetersiz: gölgeleme gürültüsü mesafe tahminini çarpan olarak bozar (6 dB'de x1,48) ve hata yüzlerce metreyi bulur.
- Kalman filtresi, kaynaklardan birinden değil, ikisinin birleşiminden fayda sağlar: kısa sürede ve iyi bir IMU ile yalnız IMU daha iyidir; uzun sürede IMU sapar, RSSI sapmaz ama gürültülüdür, Kalman hatayı sınırda tutar. Filtre ayarı (q) IMU kalitesine uymalıdır.

**Bilinen sınırlar:** tek ortak ağ anahtarı, hop alanları (ttl, next_hop) doğrulanmaz ([docs/guvenlik.md](guvenlik.md)); bağlantılar simetrik; hassasiyet eşiği SF'den bağımsız; saklı terminal çarpışmaları çözülmedi; sinyal modeli parametreleri varsayım, gerçek donanımda henüz doğrulanmadı; konum deneyinde IMU gürültüsü ve gölgeleme (zamanla ilişkili) modellenmiş değerlerdir, başlangıç noktası biliniyor kabul edilir.

**Faz 0 tamam.**

### Faz 1: Gateway yazılımı, sahte radyo ile (adım 11-16 tamam)
Gateway'in yazılımı gerçek radyo olmadan, bilgisayarda geliştirildi ve sonra Raspberry Pi 4'e kuruldu. Simülasyondaki ağ, "sahte radyo" ile gateway'e gerçek bir LoRa radyosu gibi bağlanıyor: havadan gelen her paket güvenli bayt dizisine çevrilip alıcı servise veriliyor. Aynı kod Pi'de değişiklik olmadan çalıştı ([docs/kurulum/pi-kurulum.md](kurulum/pi-kurulum.md)).

| Adım | Modül | Ne yapar |
|---|---|---|
| 11 | `docs/kurulum/pi-kurulum.md`, `gateway/deploy/` | Pi 4 kurulumu ve systemd hizmet dosyaları (uygulandı: testler geçti, panel hizmeti çalışıyor) |
| 12 | `gateway/receiver/`, `sim/wire.py` | Paket çözücü, doğrulama (AES-CCM), uygulama yükü, SQLite şeması, ACK üretimi |
| 13 | `gateway/mockradio.py` | Sahte radyo: simülasyonu gateway'e besler, saldırı ve arıza enjekte eder |
| 14 | `gateway/dashboard/app.py` | FastAPI sunucusu: düğüm, mesaj, alarm, sağlık özeti, canlı akış (SSE) |
| 15 | `gateway/dashboard/static/` | Tarayıcı paneli: çevrimdışı harita, düğüm listesi, canlı mesaj ve güvenlik akışı |
| 16 | `gateway/bridge/`, `remote-server/` | Fırsatçı internet köprüsü: kalıcı kuyruk, bağlantı izleyici, uzak sunucu, çift kayıt önleme |

Çalıştırma (proje kökünden, venv açıkken):
```
python -m gateway.mockradio                       # sahte radyo ile veri akışı ve saldırı denemeleri
python -m gateway.dashboard.app --demo            # paneli aç: http://127.0.0.1:8000 (canlı demo)
python -m gateway.bridge.demo                     # internet kes/aç ve köprü çökmesi demosu
python -m pytest gateway/tests sim/tests -q       # 38 birim test
```

![Gateway paneli](olcumler/grafikler/panel-ekran.png)

**Ana sonuçlar**

| Konu | Sonuç |
|---|---|
| Sahte radyo, 3x3 ızgara, 300 sn | 115 rapor gönderildi, 112'si gateway'e ulaştı; veritabanındaki mesaj sayısı simülasyondaki gateway ile birebir aynı (112) |
| Yeniden gönderimler | 16 özdeş kare `dup` olarak ayrıldı, çift kayıt yok, yanlış alarm yok (297 HELLO, 112 DATA geçerli) |
| Saldırı enjeksiyonu (tekrar oynatma, sahte etiket, klon) | 0 mesaj eklendi; `replay`, `bad_tag`, `regression` ve `klon_alarmi` olayları kaydedildi |
| Düğüm arızası (düğüm 5 kapatıldı) | Panelde durum "canlı" → "gecikmiş" → "kayıp"; kalan 7 düğüm raporlamaya devam etti |
| Köprü: internet 120-300 sn arası kesik | Kuyruk 0 → 148 mesaja çıktı, bağlantı gelince boşaldı |
| Köprü: yükleme sırasında çökme (t = 330 sn) | Sunucu 7 mesajı almıştı ama işaretlenmemişti; yeniden başlayan köprü tekrar yolladı, sunucu 7 çiftin hepsini reddetti |
| Köprü uçtan uca (480 sn) | Gateway'de 375, uzak sunucuda 375 mesaj, kuyrukta 0: kayıp yok, çift yok |
| Köprü geri çekilme (sunucu 500 döndürürse) | Bekleme 2, 4, 8, 16 sn (üstel), bağlantı gelince sıfırlanır |
| Raspberry Pi 4 (4 GB, 64 bit) üzerinde | 40 birim test geçti; panel SSH tüneliyle tarayıcıdan açıldı; panel hizmeti (systemd) açılışta kendiliğinden başlıyor; güç kontrolü temiz (`get_throttled=0x0`) |

**Bulgular**
- Radyo seviyesinde aynı paketin birden çok kopyası normaldir (yeniden gönderim). Kopya ile tekrar oynatma saldırısını ayırt etmek için zaman penceresi kullanıldı: 30 sn içinde gelen özdeş kare `dup`, daha sonrası `replay`. Pencere olmadan normal çalışmada yanlış alarm veriyordu.
- Veritabanı kayıt kimliği `kaynak:sayaç` olduğundan aynı mesaj ikinci kez eklenemez; köprü kuyruğu ve uzak sunucu da aynı kimlikle çift kaydı önler. Güvenilirlik "en az bir kez gönderim + tekil kayıt" ile sağlanır.
- Köprü, sunucu "aldım" demeden kaydı işaretlemez; çökme olursa en kötü ihtimalle tekrar yollanır, kaybolmaz.
- Gateway yeniden başlarsa sayaçlar korunmazsa iki sorun çıkar: tekrar oynatma penceresi yeniden açılır ve gateway'in ACK/HELLO sayaçları geri dönüp düğümler tarafından reddedilir (firmware testlerinde ölçüldü: kalıcı olmadan düğümler boşuna yeniden dener, kalıcıyla yeniden gönderim 0).
- Panel tarayıcıdan yalnızca yerel dosyalarla çalışır (harita altlığı internetten gelmez), yani afet anında internet olmadan açılır.

**Sınırlar:** gerçek LoRa radyosu henüz yok (sahte radyo simülasyon çıktısıdır); gateway güvenlik sayaçları ve ACK/HELLO sayaçları SQLite'ta kalıcıdır (yeniden başlatmada korunur, SD kart aşınmasını azaltmak için en çok 5 sn'de bir toplu yazılır); konumlar GPS değil, düğümlerin bildirdiği koordinatlardır; uzak sunucu tek kullanıcı API anahtarıyla korunur ve TLS yoktur (demo).

**Sıradaki:** Faz 2, STM32 protokol çekirdeği: önce bilgisayarda derlenen donanımdan bağımsız C kodu (paket serileştirme, HELLO, yönlendirme) ve Python ile uyum testleri, ardından kartlarda UART üzerinden sahte radyo.

### Faz 2: STM32 protokol çekirdeği, bilgisayarda doğrulanan kısım (adım 18-24'ün donanımsız bölümü)
Protokol, STM32'ye taşınacak donanımdan bağımsız C koduna (`firmware/core/`) çevrildi. Kod hiçbir kart özelliğine dokunmaz; radyo, zaman ve rastgelelik küçük bir arayüzle (`afet_radio_if_t`) dışarıdan verilir. Bu yüzden aynı kod bilgisayarda Python simülasyonunun içinde, sonra kartlarda çalışır. Kartlara yazma, UART sahte radyo, flash'ta kalıcı sayaç ve donanım zamanlayıcısı kartlar elimize geçince yapılacak.

| Adım | Dosya | Durum |
|---|---|---|
| 17 | `firmware/drivers/f407disc/`, `firmware/apps/`, `scripts/` | Kart desteği (başlangıç kodu, bağlayıcı betiği, 168 MHz saat, LED, düğme, SysTick, çevrim sayacı), derleme ve yükleme betikleri, RAM tamponundan log okuma; kartta LED denemesi ve öz-sınama çalışıyor (SWV ve iki kart arası UART bekliyor) |
| 18 | `node.h` (`afet_radio_if_t`), `framing.c`, `drivers/f407disc/uart.c`, `apps/uartnode` | Radyo arayüzü, SLIP çerçeveleme, USART2 sürücüsü ve UART sahte radyo hazır; tek kartta iç döngü kartta doğrulandı, iki kart arası kablolu deneme bekliyor ([docs/kurulum/stm32-kart.md](kurulum/stm32-kart.md)) |
| 19 | `wire.c` | Tamam: Python ile bayt bayt aynı |
| 20-21 | `routing.c`, `node.c` | Tamam: HELLO, yönlendirme tablosu, iletme, ACK, yeniden deneme, çift paket bastırma |
| 22 | `node.c` | Arıza tespiti (ACK hatası, HELLO zaman aşımı, RERR) simülasyonda doğrulandı; 3-4 kartta zincir testi kartlarla |
| 23 | `aes128.c`, `ccm.c`, `security.c` | AES-128-CCM, sayaç, replay ve klon tespiti tamam; donanım RNG ve flash'ta kalıcı sayaç kartta |
| 24 | `lora_time.c` | Airtime ve duty cycle sayacı tamam; donanım zamanlayıcısına bağlama kartta |

Çalıştırma (proje kökünden, venv açıkken; derleme için `gcc` aranır, yoksa testler atlanır):
```
python -m pytest firmware/tests -q          # C kodunu derler ve Python ile karşılaştırır (19 test)
python -m pytest sim/tests gateway/tests firmware/tests -q   # tüm testler (150)
```

**Ana sonuçlar**

| Konu | Sonuç |
|---|---|
| Paket biçimi (C ve Python) | 300 rastgele paket bayt bayt aynı; hatalı paketler aynı şekilde reddedilir |
| AES-128-CCM | 400 rastgele (anahtar, nonce, başlık, yük) için `cryptography` kütüphanesiyle aynı şifreli metin ve etiket; bozuk etiket reddedilir |
| Güvenlik alıcısı | 15 tohum x 500 rastgele olay (kopya, geç gelen, sahte, klon, sayaç atlaması): C ve Python her adımda aynı kararı verir |
| Yönlendirme tablosu | 30 tohum x 300 işlem: aynı yol, maliyet, sıra numarası ve değişim sayısı |
| Airtime ve duty cycle | 288 ayar kombinasyonunda formül farkı < 1e-12; 4000 işlemde duty cycle kararları aynı |
| Testlerin gücü | C koduna bilerek hata eklenince (geç pencere 32 → 16, bağlantı maliyeti eşiği) testler başarısız oldu |
| Bellek | Düğüm durumu 19,4 KB RAM, kod yaklaşık 5,6 KB flash (-Os); STM32F407'de 192 KB RAM / 1 MB flash var |
| Cortex-M4 derlemesi | STM32CubeIDE araç zinciriyle `-Wall -Wextra -Werror` uyarısız derleniyor |
| C düğümleri simülasyonda, 400 m zincir, %20 kayıp | PDR: yeniden denemesiz %44,0 (Python %43,0), 3 denemeyle %98,5 (Python %94,0) |
| C düğümleri, yönlendirme | Zincir ve 3x3 ızgarada Python düğümleriyle aynı yol uzunluğu ve maliyet |
| C düğümleri, self-healing (3x3 ızgara) | Yalnız HELLO: 13-14 sn (Python 14,5); ACK hatası tespitiyle 3,4-4,5 sn (Python 4,2) |
| Uçtan uca güvenlik (C) | 4 düğümlü zincirde 10/10 şifreli paket gateway'e ulaştı; tekrar oynatma, sahte etiket ve değiştirilmiş yük reddedildi |
| **STM32F407 kartında öz-sınama** | C çekirdeği kartta Python vektörleriyle karşılaştırıldı: paket biçimi, AES-CCM (altı vektör), yönlendirme (80 işlem), güvenlik alıcısı (15 olay, klon alarmı) **hepsi geçti** |
| AES-CCM süresi (168 MHz) | 20 baytlık kareyi mühürlemek 287 us, doğrulayıp çözmek 288 us (AES blok 39 us); röle için tam doğrulama 305 us. SF7'de aynı karenin havada kalma süresi 71,9 ms: şifreleme maliyeti havadaki sürenin %0,4'ü |
| Yönlendirme güncellemesi (kartta) | HELLO ilanı başına 2 us |
| **6 düğümlü ağ tek kartta** (yazılım radyosu, elmas topoloji, 200 sn sanal zaman) | Yol 11 sn'de öğrenildi; arızadan önce 25/25, düğüm 3 (yoldaki düğüm) kapatılınca iyileşme **4,1 sn**, arızadan sonra 14/15 teslim; son yol 6 > 2 > 1. Python'daki C düğümleriyle (3,4-4,5 sn) uyumlu. Tüm ağı 200 sn'lik sanal sürede koşmak işlemcide 337 ms sürdü (gerçek zamandan 590 kat hızlı) |
| UART sahte radyo (tek kartta iç döngü) | USART2 115200 bayt/sn, SLIP çerçeveleme: 43 kareden 42'si alındı (sonuncusu yoldaydı), bozuk çerçeve 0, taşma 0; düğüm 2 yolu `1 maliyet 1` öğrendi, 9 raporun 9'u gateway'e teslim, 9 ACK, yeniden gönderim 0 |
| Gerçek zamanlı kart demosu | Kartta 6 düğümlü ağ gerçek zamanda çalışır: yeşil LED her gateway teslimatında, turuncu yeniden gönderimde, mavi yol değişince yanar; USER düğmesi yoldaki düğümü kapatır/açar (kırmızı LED), sayaçlar korunarak |

**Bulgular**
- Güvenli protokolde sıra numarası, çerçeve sayacının alt 16 bitidir; bu yüzden ACK'in hangi paketi onayladığı başlıkta değil yükte taşınır (3 bayt). ACK 13 değil 15 bayt olur, HELLO 16 bayttır.
- Çok sekmeli ağda paketler sıra dışı gelebilir; geri kalan 32 sayaçlık "geç kabul" penceresi olmadan meşru paketler klon sanılırdı (Python tarafı da buna göre düzeltildi).
- Python simülasyonu ile C kodunun aynı testten geçmesi, STM32'ye geçişte davranışın bozulmayacağına dair güçlü bir kanıttır; kartlarda yalnızca donanıma özgü kısımlar (zamanlayıcı, UART, flash, RNG) doğrulanacak.

**Sınırlar:** bu bölüm yalnızca bilgisayarda doğrulandı; AES-CCM'in STM32'deki süresi, kesme/zamanlayıcı bağlantısı ve flash yazımı ölçülmedi; zaman sayacı 32 bit milisaniyedir (49 gün sonra taşar, uzun süreli çalışma için düzeltilecek); yönlendirme tablosu 8 aday, güvenlik tablosu 16 kaynak ile sınırlı.

**Radyo kararı (Faz 3):** lehim gerektirmeyen Ra-02 (SX1278, 433 MHz) seçildi. Yasal çerçeve BTK Tablo-1 madde 15a: 433,05-434,79 MHz, 10 mW e.r.p., %10 görev çevrimi; sürücü gücü 10 dBm'e ve taşıyıcıyı bu banda kısıtlar. Simülasyon parametreleri 433 MHz'e göre güncellendi (TX 10 dBm, 1 m yol kaybı 25,2 dB, duyarlılık -125 dBm; menzil yaklaşık 1,3 km). SX127x sürücüsü (`firmware/drivers/sx127x/`) yazmaç düzeyinde sahte çipte test edildi (18 test); bağlantı planı [docs/kurulum/ra02-baglanti.md](kurulum/ra02-baglanti.md).

**Gerçek modülle ilk sonuçlar:** STM32 üzerinde Ra-02 sürüm yazmacı okundu (0x12, SPI2 sürücüsü `firmware/drivers/f407disc/spi.c`); `apps/loraping` ile 433,175 MHz, SF7, 10 dBm'de 4 yayının 4'ü çipte tamamlandı. İki STM32 arasında havadan alım doğrulandı: 4 yayının 3'ü yakalandı (biri alıcı yüklenirken kaçtı), RSSI -42...-49 dBm (1-2 m arayla). Raspberry Pi gateway tarafında da Ra-02 çalıştı: STM32 `loraping` yayınlarını Pi aldı (RSSI -30...-46 dBm, SNR ~10 dB), Pi'nin `pong` cevapları STM32'ye 4/4 ulaştı. Pi'de RESET hattı (GPIO25) pull-down nedeniyle çipi resette tutuyordu; `hw.pi_reset()` darbe sonrası pini yüksekte bırakacak şekilde düzeltildi. Protokol düğümü (`apps/loranode`) gerçek LoRa üzerinde Pi gateway ile konuşuyor: iki STM32 düğümü şifreli durum raporu yolluyor, gateway doğrulayıp veritabanına yazıyor ve ACK dönüyor (düğüm başına 9/9 rapor, güvenlik alarmı yok). Güvenlik sayacı flash'ın son sektöründe tutuluyor; kart reset olunca sayaç geri dönmüyor.

### Faz 3: Gerçek LoRa ölçümleri (adım 25-28)
Radyo: Ra-02 (SX1278), 433,175 MHz, SF7, BW 125 kHz, CR 4/5, 10 dBm. Düğümler: Pi gateway (kimlik 1), STM32 düğümleri 2, 3 (4. kart hazır). Ham ölçümler: [docs/olcumler/veri/](olcumler/veri/).

| Konu | Sonuç |
|---|---|
| Airtime (8-64 bayt yük) | Ölçülen süre formülle uyumlu: 8 bayt 36 ms, 19 bayt 51 ms (formül 51,4), 32 bayt 72 ms (71,9), 64 bayt 118 ms (118,0) |
| RSSI ve SNR (3,48 m, 9 paket) | 9/9 alındı (PDR 1,00), RSSI ortalama -51 dBm (-52...-50), SNR ortalama 9,8 dB |
| Pi gateway, doğrudan bağlantı | Düğüm 2 ve 3 şifreli rapor yolluyor, Pi doğrulayıp kaydediyor, ACK dönüyor; alarm yok |
| 2 sekmeli iletim | Düğüm 2 → düğüm 3 → Pi doğrulandı (yazılım komşu süzgeci `HEAR_MASK` ile, yol maliyeti 2); gateway kaydında kaynak 2, son sekme 3 |
| Röle iyileşmesi (röle gücü kesilip geri takıldı) | Düğüm 2'nin verisi Pi'ye **32 sn** (1. ölçüm) ve **38 sn** (2. ölçüm) sonra yeniden ulaştı; sayaç rezervi sayesinde röle yeniden başlayınca güvenlik alarmı çıkmadı |
| Gateway radyo arızası | Radyo sağlık kontrolü modül kopunca algılayıp yeniden kuruyor: kondansatörsüz 14,2 dk'da 5 arıza, kondansatörlü 13,0 dk'da 2 arıza; ikisinde de veri kaybı yok, yaklaşık 1 sn'de onarım |
| Güvenlik sayacı | Flash'ta saklanıyor (son sektör); reset sonrası replay alarmı yok |

**Bulgular**
- Ölçülen airtime Semtech formülüyle birkaç ms içinde örtüşüyor; simülasyondaki duty cycle hesabı donanımla tutarlı.
- Röle iyileşmesi simülasyon beklentisinden (yaklaşık 4-5 sn, trafik varken) çok uzun: gerçek ağda düğüm 30 sn'lik periyotla yolluyor ve kesilen röle önce yeniden başlayıp HELLO ile yolu yeniden öğretmek zorunda. Ölçülen süre, röle açılış süresi ve HELLO/DATA periyoduyla belirleniyor.
- Gateway modülünün ara sıra sıfırlanması (güç dalgalanması) yazılımla onarılabiliyor; kondansatör arıza sayısını düşürdü ama örnek az, kesin sonuç değil.
- Havadaki yabancı 433 MHz trafiği (çözülemeyen kareler) gateway tarafından reddediliyor, kayıt bozulmuyor.

**Sınırlar:** 3 sekme ve gerçek alternatif yollu self-healing henüz denenmedi (3. düğüm gerekiyor; iki kartın Ra-02 bağlantısı sorunlu, inceleniyor); mesafe bazlı menzil testi açık alanda yapılacak ve ölçülmedi; RSSI ölçümleri 3,5 m civarı, simülasyon yol kaybı modeli sahada kalibre edilmedi; ölçümler masa başında, kısa süreli.

### Faz 4: Saha düğümü özellikleri, başlangıç (adım 29, 33, 34)
Sürücüler donanımdan bağımsız C olarak yazıldı ve bilgisayarda test edildi; kart tarafı için I2C1 (PB6 SCL, PB9 SDA, 100 kHz) ve deneme uygulamaları eklendi. Modüller lehimlenince kartta denenecek.

| Parça | Dosya | Durum |
|---|---|---|
| GPS NMEA ayrıştırıcı | `firmware/drivers/gps/` | GGA cümlesi, sağlama toplamı, tamsayı mikroderece; testten geçti |
| MPU-6050 (IMU) | `firmware/drivers/mpu6050/` | ivme mg, dönüş hızı mdps, sıcaklık; sahte I2C ile test edildi |
| INA219 (akım/güç) | `firmware/drivers/ina219/` | mV, µA, µW; sahte I2C ile test edildi |
| I2C1 sürücüsü | `firmware/drivers/f407disc/i2c.c` | yazmaç düzeyinde, hat kurtarma, adres tarama; kartta denenmedi |
| Deneme uygulamaları | `firmware/apps/gpstest/`, `firmware/apps/sensortest/` | `python scripts/build_firmware.py gpstest --gps` ve `sensortest --mpu --ina`; çıktı `scripts/flash.py ... --log` ile okunur |
| Saha raporu (tür 4) | `firmware/core/field_report.c`, `firmware/apps/loranode/` | 24 bayt: GPS konumu, uydu, hareketsiz süre (IMU), güç (INA219), sensör bayrakları; sensör yoksa düğüm çalışmaya devam eder |
| Gateway tarafı | `gateway/receiver/` | Tür 4'ü çözer; enlem/boylamı panel düzlemine (metre) çevirir; 300 sn hareketsiz düğüm için alarm; eski `gateway.db` yeni sütunlarla otomatik güncellenir |
| Düğüm derleme/yükleme | `scripts/dugum.py` | Her kart için doğru kimlik, komşu süzgeci ve sensör seçeneğiyle derler/yükler; hangi karta ne yüklendi kaydedilir |
| Sayaç eşitleme | `sim/security.py`, `gateway/receiver/service.py` | Gateway saatlerce kapalı kalınca düğüm sayacı 1024'ü aşıp reddedilirdi; artık sessiz düğümün art arda 3 geçerli karesinden sonra sayaç kendiliğinden eşitlenir (`sayac_esitlendi` olayı), elle veritabanı müdahalesi gerekmez ([docs/guvenlik.md](guvenlik.md)) |
| Saha test araçları | `gateway/radio/run.py --kayit`, `scripts/saha_analiz.py` | Gateway her kareyi (RSSI, SNR) CSV'ye yazar; analiz betiği mesafe kovalarına göre RSSI, teslim oranı ve yol kaybı üssünü çıkarır, grafik üretir |

Donanım uyarısı: tüm modüller 3,3 V mantıkla bağlanır (5 V verilmez), GND ortak olmalı; STM32 kartlarına lehim yapılmaz, yalnızca modül başlıkları lehimlenir.

Kullanım örnekleri (proje kökünden):
```
python scripts/dugum.py kartlar                                   # bağlı kartların ST-LINK seri numaraları
python scripts/dugum.py yukle 2 --sn <SN> --sensor --periyot 15   # düğüm 2: sensörlü, rapor 15 sn'de bir
python -u -m gateway.radio.run --origin <enlem>,<boylam> --kayit saha1.csv   # Pi'de gateway
python scripts/saha_analiz.py gateway.db --kaydet saha1           # menzil, RSSI ve teslim oranı analizi
```
Saha testinde düğümler 24 baytlık raporu GPS konumuyla yollar; analiz betiği her raporun konumundan gateway'e uzaklığı hesaplar, düğümün rapor sayacındaki atlamalardan teslim oranını çıkarır ve RSSI-mesafe noktalarına log-mesafe modelini uydurur (simülasyondaki n = 3,5 ile karşılaştırılır). Böylece menzil ve model kalibrasyonu (adım 26) tek komutla çıkar.

**Sıradaki:** modülleri lehimleyip `gpstest` ve `sensortest` ile doğrulamak, sensörlü `loranode` ile saha testi, ESP8266 (NodeMCU) ile mağdur mesaj arayüzü, TFT ve tuş takımı, üçüncü düğümle 3 sekmeli ve alternatif yollu self-healing testi.

### Faz 5: Saha testi 1 (29 ve 31 Aralık 2026)
Gazi Üniversitesi kampüsünde, Pi gateway sabit bir noktada; düğümler Taşkent binası, Elektrik binası, ana kampüs (Coffee Lab çevresi) ve aradaki bir noktaya dağıtıldı. Hangi düğümün hangi noktada olduğu kayda geçmedi; saha defterine (`/saha`) kayıt girilmedi. Saatler Pi saatiyle: Pi internetsiz çalıştığı için gerçek saatten kayık olabilir, kendi içinde tutarlıdır. Kaynak: Pi'deki `gateway.db` (çalışırken alınan kopya) ve `saha.csv`. Ham özetler: [saha1_dugumler.csv](olcumler/veri/saha1_dugumler.csv), [saha1_rele.csv](olcumler/veri/saha1_rele.csv).

| Konu | Sonuç |
|---|---|
| Kampüs ölçeğinde doğrudan erişim (29.12, 15:30-16:10, 4 düğüm dağıtılmışken) | Dört düğüm de Pi'ye **doğrudan** ulaştı: RSSI ortalaması −67 ile −74 dBm, en zayıf −100 dBm, SNR ≈ 9-10 dB. 391 raporun 376'sı doğrudan, 15'i bir röle üzerinden geldi; 3 denemede onay alınamayan sekme 7 |
| Uzun süreli çalışma (29.12, 13:36-19:21) | 4 düğüm toplam 1411 rapor; watchdog sıfırlaması yok; sekme teslim oranı %91-100 |
| Yardım mesajı uçtan uca (telefon → ESP8266 portalı → düğüm 2 → LoRa → Pi) | 29.12'de 14, 31.12'de 10 mesaj; gönderilenlerin hepsi Pi'de kayıtlı (durum, kişi sayısı, metin). Telefon tarafında kaç mesaj gönderildiği ayrıca sayılmadı |
| Röle geri açılınca ağa dönüş (düğüm 3, 1 tekrar) | Açılıştan **32 sn** sonra ilk veri raporu Pi'ye ulaştı (ilk paket 30 sn); ilk rapor düğüm 2 üzerinden, 13 sn sonra doğrudan yola geçti. Masa ölçümüyle (32 ve 38 sn) uyumlu |
| Röle kapalıyken diğer düğümler | Düğüm 3 yaklaşık 7 dk kapalıyken düğüm 2, 4 ve 5 doğrudan göndermeyi sürdürdü; onlara bağımlı yol olmadığı için yedek yola geçiş gerekmedi |

**Bulgular**
- 433 MHz, 10 dBm, SF7 ile kampüs içindeki binalar arası mesafede düğümler gateway'i doğrudan duydu; bu yerleşimde çok sekme çoğunlukla gerekmedi (raporların %97'si doğrudan).
- Röle kapatma deneyi bu yüzden "kendini onarma"yı değil, rölenin ağa geri dönüş süresini ölçtü. Dönüş süresi açılış, HELLO ile komşu keşfi ve yol kurulmasıyla belirleniyor (yaklaşık 30 sn).
- Yeniden açılan düğüm önce ilk duyduğu komşuyu (düğüm 2) kullanıp gateway'in HELLO'sunu duyunca doğrudan yola geçti: maliyet tabanlı yol seçimi sahada beklendiği gibi çalıştı.

**Sınırlar:** düğüm-konum eşleşmesi ve mesafeler kayıtlı değil; GPS'li raporların neredeyse hepsi tek noktadan (gateway'e 174-191 m), bu yüzden mesafeye göre RSSI eğrisi ve yol kaybı üssü çıkarılamadı; röle deneyi tek tekrar (n = 1); yedek yola geçiş (asıl self-healing) ölçülmedi.

**Sıradaki saha testi için:** her durak ve röle kesme/takma anı `/saha` sayfasına girilmeli; uzak düğüm gateway'i doğrudan duyamayacağı bir yere (bina arkası, bodrum) konmalı ki röle kesilince yedek yol zorunlu olsun; düğüm başına konum (telefon haritasından) not edilmeli; ölçüm en az 3 kez tekrarlanmalı.
