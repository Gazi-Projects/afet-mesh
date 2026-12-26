# TFT ekran ve tuş takımı: bağlantı ve deneme

Amaç: düğümün üzerinde PIN ile açılan, SOS menüsü, check-in ve radar ekranı olan bir arayüz. Tasarım ve güvenlik gerekçesi: [guvenlik.md](../guvenlik.md) ("Cihaz PIN'i"), mesaj kodları: [mesaj-arayuzu.md](../mesaj-arayuzu.md).

**Donanım uyarıları (önce okuyun)**
- STM32 pinleri 3,3 V mantıkla çalışır. **5 V'u hiçbir sinyal pinine vermeyin.** TFT modülünün SCK, MOSI, CS, DC, RESET girişleri 3,3 V'u kaldırır; modülün besleme (VCC) pini kart üzerindeki regülatöre bağlıysa 5 V'tan beslenebilir. Modülünüzün üzerindeki yazıya veya satıcı sayfasına bakın: regülatör yoksa VCC'yi 3,3 V'a verin.
- Arka ışık (LED) 60-100 mA çeker. STM32'nin bir GPIO'sundan **beslemeyin**; modülün LED pinini 3,3 V'a (ya da modülün üzerindeki dirençten VCC'ye) bağlayın.
- Zil (buzzer): GPIO en çok birkaç mA verebilir. Pasif/aktif 5 V zil doğrudan PE2'ye bağlanmaz; NPN transistör (örn. BC547) ve 1 kΩ taban direnci ile sürün, ya da çok düşük akımlı 3,3 V aktif zil kullanın.
- Tüm modüller ve STM32 arasında **ortak GND** olmalı.
- STM32 kartlarına lehim yapmayın; dupont kablo kullanın.

## 1. Bağlantı tablosu

| İşlev | STM32 pini | Not |
|---|---|---|
| TFT SCK | PA5 | SPI1, AF5 |
| TFT MOSI (SDI) | PA7 | SPI1, AF5 |
| TFT CS | PE11 | yazılım ile sürülür |
| TFT DC (RS) | PE9 | |
| TFT RESET | PE10 | |
| TFT MISO / T_* (dokunmatik) | bağlanmaz | okuma ve dokunmatik kullanılmaz |
| TFT VCC, GND, LED | 3,3 V veya 5 V (modüle göre), GND, 3,3 V | yukarıdaki uyarılara bakın |
| Tuş takımı satırları R1..R4 | PD0, PD1, PD2, PD3 | çıkış |
| Tuş takımı sütunları C1..C4 | PD6, PD7, PD10, PD11 | giriş, dahili yukarı çekme |
| Zil | PE2 (transistör üzerinden) | yüksek = öter |
| (kart içi) ivmeölçer CS | PE3 | SPI1'i paylaşır; yazılım yüksek tutar |

Kullanılmayan pinler: LED'lerin (PD12-15), ESP8266'nın (PD8, PD9), GPS'in (PA2/PA3), IMU/INA'nın (PB6, PB9), LoRa'nın (PB12-15 ve PC/PD kontrol pinleri) pinlerine dokunulmaz. Tuş takımının hangi kablonun hangi satır/sütun olduğunu çoklu ölçerle bulabilirsiniz (basılı tuşta iki kablo arası kısa devre).

Tuş yerleşimi:

```
1 2 3 A
4 5 6 B
7 8 9 C
* 0 # D
```

## 2. Derleme ve yükleme

```
python scripts/dugum.py yukle 2 --sn <seri no> --sensor --ui
```

`--ui` hem ekran/tuş sürücülerini hem de `-DUSE_UI` seçeneğini ekler; `--esp` ile birlikte kullanılabilir. İsteğe bağlı derleme seçenekleri (`build_firmware.py` sonuna `-D...`):

| Seçenek | Anlamı | Varsayılan |
|---|---|---|
| `UI_AUTOLOCK_MS` | son tuştan sonra otomatik kilit | 60000 |
| `CHECKIN_PERIOD_S` | check-in aralığı, 0 = kapalı | 0 |
| `GW_LAT_UDEG`, `GW_LON_UDEG` | gateway konumu (radarda yön için) | yok |
| `RSSI_1M_X10`, `PATHLOSS_N_X10` | mesafe modeli (dBm x10, üs x10) | -300, 27 |

### Tuş takımı olmadan (yalnızca ekran): `--tussuz`

Tuş takımı bağlanmayacaksa PIN kurulumunda takılmamak için düğümü şu seçenekle yükleyin (`--ui` gerekmez, kendiliğinden eklenir):
```
python scripts/dugum.py yukle 4 --sn <seri no> --tussuz
```
Bu modda PIN, kilit, SOS menüsü ve check-in yoktur; arayüzden mesaj yollanamaz (düğümün ağdaki görevi değişmez: rapor, röle). Ekran 6 saniyede bir şu sayfaları döndürür:

1. **Durum:** yol var mı (ve sonraki sekme), GPS uydu sayısı, komşu sayısı, son ACK'ten beri geçen süre ve toplam ACK, INA219 varsa besleme voltajı ve akım, çalışma süresi.
2. **Komşular:** duyulan düğümler, RSSI ve RSSI'dan tahmin edilen mesafe.
3. **Radar:** komşular halkalar üzerinde (yön bilinmez, yalnız mesafe); gateway konumu verilmişse gateway yönü.

Besleme gerilimi yalnızca INA219 takılı ve `--sensor` ile yüklenmişse görünür; INA219 5 V hattını ölçer, pil yüzdesi hesaplanmaz. Sonradan tuş takımı bağlanırsa düğümü `--tussuz` olmadan `--ui` ile yeniden yükleyin.

## 3. İlk açılış ve kullanım

1. İlk açılışta ekran PIN kurulumunu ister: 4-8 hane PIN, tekrar, sonra **zorlama PIN'i** (normal PIN'den farklı) ve tekrar. `#` onay, `*` geri sil.
2. Sonraki açılışlarda kilit ekranı gelir. `A` (SOS) PIN gerektirmez; `C` (check-in) önce PIN ister.
3. Ana ekran: `A` SOS menüsü, `B` radar, `C` check-in, `D` durum, `#` kilitle.
4. SOS menüsü: `1` güvendeyim, `2` yardım lazım (varsayılan), `3` yaralı var, `4` enkaz altındayım, `5` su/yiyecek, `6` diğer; `#` gönderir, `*` geri.
5. Zorlama PIN'i kilidi normal PIN gibi açar, ekranda hiçbir fark göstermez, ama gateway'e **kod 7 (sessiz alarm)** gider. Bu oturumdaki check-in de kod 7 taşır.
6. 5 yanlış PIN'den sonra 30 sn bekleme, her yanlışta ikiye katlanır (en çok 64 dk). Sayaç flash'a yazıldığı için kartın gücünü kesmek denemeyi sıfırlamaz.

Radar: log-uzaklık modeli `d = 10^((RSSI_1m - RSSI) / (10 n))` ile komşuların **mesafesi** halkalar üzerinde gösterilir. Pusula olmadığı için komşuların **yönü bilinmez**; ekranda eşit aralıklı açılara yerleştirilir ve bu yazıyla belirtilir. Gateway'in yönü yalnız `GW_LAT_UDEG/GW_LON_UDEG` verilmişse ve düğümün GPS'i varsa gerçektir (kuzey yukarı).

## 4. Deneme sırası (donanımda)

1. Yalnız TFT: kartı `--ui` ile yükleyin. Ekran açılırsa SPI ve pinler doğrudur. Beyaz/karışık ekran: RESET ve DC kablolarını, besleme gerilimini kontrol edin.
2. Tuş takımı: PIN kurulum ekranında her tuşa basın; hanelerin `*` ile gözükmesi gerekir. Yanlış tuş çıkıyorsa satır/sütun kablolarını yer değiştirin.
3. PIN: kur, kilitle, yanlış PIN dene, bekleme süresini gör, kartın gücünü kesip aç, sayacın korunduğunu gör.
4. Zorlama PIN'i: Pi'de `gateway` panelinde "sessiz alarm" satırı görünmeli; ekranda fark olmamalı.
5. SOS menüsü: `A`, `2`, `#`; ekranda durum "kuyrukta -> yollandi -> ulasti" ilerlemeli, panelde "yardım lazım" görünmeli.
6. Check-in: `CHECKIN_PERIOD_S=60` ile derleyip bir dakika bekleyin; süre dolmadan sesli uyarı, dolunca panelde "check-in kaçırıldı".

## 5. Olası hatalar

- Ekran siyah: arka ışık (LED) bağlı değil ya da RESET sürekli düşük.
- Ekran bozuk renk: modül farklı bir ILI9341 sürümü olabilir; `ili9341.c` içindeki bellek erişim kontrolü (MADCTL) değeri değiştirilir.
- Tuşlar çift basıyor / yanlış: tuş takımı yukarı çekmeyle sütunları okur; sütun kabloları PD6, PD7, PD10, PD11 olmalı, PD8/PD9 ESP8266'ya aittir.
- PIN kaydı silindi sanılıyor: kayıt flash sektör 10'dadır; yeni program yüklemesi bu sektörü silmeyebilir ama "tüm flash'ı sil" işlemi siler. O zaman ilk kurulum yeniden istenir.
