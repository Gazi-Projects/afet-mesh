# Donanım bağlantıları (hızlı başvuru)

Sahada bir şey çalışmazsa ilk bakılacak sayfa. Ayrıntılar: [ra02-baglanti.md](ra02-baglanti.md), [stm32-kart.md](stm32-kart.md), [esp8266-kurulum.md](esp8266-kurulum.md), [pi-kurulum.md](pi-kurulum.md).

## Altın kurallar
- **Her modül 3,3 V ile beslenir.** STM32'nin `3V` pini (ölçünce 2,9-3,0 V çıkar, normaldir). **Hiçbir modüle 5 V vermeyin.**
- **GND ortak:** her modülün GND'si STM32'nin GND'sine bağlı olmalı.
- **Anten takılmadan Ra-02'li kartı açmayın.**
- Kabloları kart **kapalıyken** (USB çıkarılmışken) takın ve çıkarın.
- **STM32'nin `NRST` pinine hiçbir şey bağlanmaz.** Bağlanırsa kart sürekli resette kalır ve programlanamaz.
- Büyük breadboard'larda **+ ve − hatları ortadan ikiye bölünmüş** olabilir (hattın üstündeki kırmızı/mavi çizgide boşluk). İki yarıyı kısa bir kabloyla birleştirin.

## STM32F407 Discovery düğümü

### Ra-02 (SX1278, LoRa), SPI2
| Ra-02 | STM32 | Not |
|---|---|---|
| 3.3V | 3V | |
| GND | GND | |
| NSS | PB12 | |
| SCK | PB13 | |
| MISO | PB14 | |
| MOSI | PB15 | |
| RST | **PE7** | NRST'ye değil |
| DIO0 | PE8 | isteğe bağlı (yazılım yazmaç yoklar) |

Ra-02'nin pin aralığı 2 mm'dir, breadboard'a (2,54 mm) oturmaz. Dişi uçlu kabloyla doğrudan bağlayın, **kabloları kısa tutun** (uzun ve gevşek SPI kablosu bitleri bozar).

### MPU-6050 (IMU) ve INA219 (akım), I2C1, ikisi aynı hatta
| Modül pini | STM32 | Not |
|---|---|---|
| VCC | 3V | |
| GND | GND | |
| SCL | **PB6** | |
| SDA | **PB9** | |
| MPU-6050 AD0 | boş veya GND | adres 0x68 |
| MPU-6050 XDA, XCL, INT | boş | |
| INA219 VIN+ / VIN− | ölçülen besleme hattına seri | VIN+ kaynak tarafı, VIN− kart tarafı; ölçüm yapılmayacaksa boş |

I2C adresleri: MPU-6050 = **0x68**, INA219 = **0x40**.

### GPS (NEO-6M, GY-GPS6MV2), USART2, 9600 baud
| GPS | STM32 | Not |
|---|---|---|
| VCC | **3V** | 5V'a değil |
| GND | GND | |
| TX | **PA3** | GPS'in TX'i STM'nin RX'ine |
| RX | PA2 | isteğe bağlı |

GPS ilk konumu (fix) **açık havada** 1-5 dakikada bulur. İç mekânda fix çıkmaz, bu normaldir.

### ESP8266 NodeMCU (yardım portalı), USART3, 9600 baud
| NodeMCU | STM32 | Not |
|---|---|---|
| D5 (= IO14, yazılımdaki RX hattı) | **PD8** (STM TX) | |
| D6 (= IO12, yazılımdaki TX hattı) | **PD9** (STM RX) | |
| GND | GND | **şart** |

- **Dikkat:** NodeMCU'da ayrıca **RX** ve **TX** etiketli pinler vardır (IO3 / IO1). Bunlar USB'ye bağlıdır; telleri oraya takmayın. Teller **D5 (IO14)** ve **D6 (IO12)** pinlerine gider. Yanlış pine takılırsa portal "Düğüm yok" der, STM32'nin PD9 girişine USB'den gelen rastgele baytlar düşer ve tellerle takılıyken kart yazılım yüklemeyi de reddeder.
- NodeMCU **kendi USB'sinden** beslenir (güç bankası, şarj aleti). STM32'nin 3V pininden beslemeyin: Wi-Fi anlık 300 mA çeker.
- D3, D4, D8 pinlerine bir şey bağlamayın (NodeMCU açılışta bunlara bakar).
- Düğüm yazılımı `--esp` ile yüklenmiş olmalı. NodeMCU'da `portal.ino` yüklü olmalı. Telefonda **"Afet-Mesh"** ağı (şifresiz) görünür, sayfa `http://192.168.4.1`.

### TFT ekran (2.8" SPI 240x320 V1.2, ILI9341), SPI1, düğüm 4
Ekranın alt kenarındaki 14 pin, **sağdan sola**:

| TFT pini | STM32 | Not |
|---|---|---|
| VCC | **5V** | modülde 3,3 V regülatörü (U1) var; **J1 açık kalmalı** (lehimle birleşikse 5V vermeyin) |
| GND | GND | |
| CS | **PE11** | |
| RESET | **PE10** | |
| DC | **PE9** | |
| SDI (MOSI) | **PA7** | |
| SCK | **PA5** | |
| LED | **3V** | arka ışığı Q1 transistörü sürer; bu pin yalnızca açma sinyali |
| SDO (MISO) | boş | |
| T_CLK, T_CS, T_DIN, T_DO, T_IRQ | boş | dokunmatik kullanılmıyor |

- Üst kenardaki SD_CS, SD_MOSI, SD_MISO, SD_SCK pinleri boş kalır (SD kart yuvası).
- PA5/PA7, kart üstündeki ivmeölçerle paylaşılır; yazılım onu susturur (CS = PE3). **PA6 ve PE8'e** TFT kablosu takmayın.
- **Tuş takımı takılmadı.** Düğüm `--tussuz` ile yüklenir: PIN istemez, ekran 6 sn'de bir durum, komşular ve radar sayfalarını döndürür. Ayrıntı: [tft-tus-kurulum.md](tft-tus-kurulum.md).
- Ekran "PIN belirle" diyorsa düğüm `--tussuz` olmadan yüklenmiştir. Beyaz ya da karışık ekran: RESET, DC, CS, SDI, SCK kabloları. Siyah ekran: VCC ve LED kabloları.

### Güç
- Masada: kartın mini-USB'si (ST-LINK portu) bilgisayara takılır.
- Sahada: 18650 pil yatağı (koruma devreli) → mini-USB → kart. Yatak çıkışı 5 V olmalı.

### Kartın LED'leri (düğüm yazılımı çalışırken)
| LED | Anlamı |
|---|---|
| Yeşil | yayın bitti (paket gönderildi) |
| Mavi | paket alındı |
| Turuncu | gateway'e yol var |
| Kırmızı | Ra-02 bulunamadı (kablo veya besleme) |
| Kırmızı COM (USB yanında) | ST-LINK'in kendi ışığı, yazılımla ilgisi yok |

## Raspberry Pi 4 gateway: Ra-02
Pin numarası 40 pinli sıradaki fiziksel sıradır. 1 numara, microSD tarafındaki iç köşededir. Pi **kapalıyken** bağlayın.

| Ra-02 | Pi pin no | Pi adı |
|---|---|---|
| 3.3V | **1** | 3V3 |
| GND | 6 | GND |
| MOSI | 19 | GPIO10 |
| MISO | 21 | GPIO9 |
| SCK | 23 | GPIO11 |
| NSS | 24 | GPIO8 (CE0) |
| RST | 22 | GPIO25 |
| DIO0 | boş | |

**2 ve 4 numaralı pinler 5 V'tur, Ra-02'yi oraya bağlamayın.**

Pi'ye bilgisayardan bağlanma: güç (USB-C, 5 V / 3 A) ve Ethernet yeterli, HDMI gerekmez. `raspberrypi.local` adı bulunamazsa Pi'nin IPv6 yerel adresiyle bağlanın: [pi-kurulum.md](pi-kurulum.md) bölüm 8.

## Hangi kart hangi düğüm
Kartın ST-LINK seri numarası `python scripts/flash.py --list` ile görünür. Kayıt: `firmware/build/dugumler.json` (`python scripts/dugum.py liste`).

| Düğüm | ST-LINK SN | Bağlı modüller | Yüklenecek yazılım |
|---|---|---|---|
| 2 | 0665FF353055423143243611 | Ra-02, MPU-6050, GPS, NodeMCU | `--sensor --esp` |
| 3 | 066EFF495170535067233256 | Ra-02, MPU-6050, INA219 (GPS VCC'si ayrık) | `--sensor` |
| 4 | 066BFF484978525067252553 | Ra-02, TFT ekran (tuş takımı yok) | `--tussuz` |

Gateway (Pi) düğüm 1'dir. Sahada `--periyot 15` eklenir (bkz. [../saha-gunu.md](../saha-gunu.md)).

## Belirtiye göre ilk bakılacak yer
Bunların hepsi masada gerçekten karşılaştığımız sorunlar.

| Belirti | En olası neden | Ne yapılır |
|---|---|---|
| Programlayıcı `DEV_TARGET_HELD_UNDER_RESET` diyor | NRST pinine kablo gidiyor/değiyor ya da RESET düğmesi basılı | USB'yi çıkarın, NRST'ye giden ya da değen kabloyu bulun |
| `No debug probe detected` | Kartın USB kablosu çıkmış | mini-USB'yi takın (ST-LINK portu) |
| **Ra-02, IMU ve GPS'in hepsi birden** cevap vermiyor | Breadboard 3,3 V / GND hattı modüllere gitmiyor (hat bölünmüş, kablo eksik) | STM 3V ve GND → breadboard hattı; bölünmüş hattı birleştirin; modül VCC'sinde ~2,9 V ölçün |
| Ra-02 sürüm `0x00` veya `0x38`, `0x10` gibi değişken; "modül arızası / yeniden kuruldu" döngüsü | Gevşek ya da uzun SPI kablosu, Ra-02 beslemesi zayıf | Ra-02'nin 8 kablosunu kısa ve yeni kabloyla değiştirin (düğüm 3'te bu çözdü) |
| I2C taramasında hiç cihaz yok | Modülün beslemesi yok veya SCL/SDA ters | VCC ve GND'yi, SCL = PB6, SDA = PB9 olduğunu kontrol edin |
| GPS'ten 0 bayt geliyor | GPS TX → PA3 bağlı değil ya da besleme yok | GPS'in LED'i yanıyor mu bakın; TX'in PA3'e gittiğini kontrol edin |
| GPS bayt gönderiyor ama `gps-yok` | Uydu yok (iç mekân) | açık havada 1-5 dk bekleyin |
| Düğüm rapor yolluyor ama ACK almıyor | Gateway kapalı, uzak ya da düğümün Ra-02'si kesik çalışıyor | panelde düğüm görünüyor mu, logda "modül arızası" var mı bakın |
| Telefonda "Afet-Mesh" ağı yok | NodeMCU'nun gücü yok ya da portal yüklenmemiş | NodeMCU'yu USB'ye takın; gerekirse `portal.ino`'yu yükleyin |
| Portal "Düğüm yok" diyor | NodeMCU ↔ STM32 kablosu (D5/D6/GND) ya da düğüm `--esp`'siz yüklü; teller RX/TX etiketli pinlere takılmış olabilir | teller D5 (IO14) ve D6 (IO12) pinlerinde mi bakın; RX/TX etiketli pinler boş kalmalı |
| NodeMCU'ya yazılım yüklenmiyor ("Timed out waiting for packet header") | D5/D6 yerine RX/TX pinlerinde tel var ya da yanlış COM portu | telleri çıkarıp yükleyin, doğru portu (Aygıt Yöneticisi) seçin |
| Düğüm rapor yolluyor ama kuyruk 8'de donuyor, panelde "haber yok" | Ra-02 / yayın durum makinesi takılmış | kartın RESET tuşuna basın |
