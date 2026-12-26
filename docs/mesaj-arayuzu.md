# Yardım mesajı arayüzü (Wi-Fi portalı, web paneli, mobil)

Bu belge, Wi-Fi ağımıza bağlanan bir kişinin durum, konum ve kısa mesaj gönderebilmesi ve ekibin bunu görebilmesi için tasarımı anlatır. Hedef: telefonu olan, interneti olmayan bir kişi tek ekranda üç dokunuşla "yardım lazım" diyebilsin. Mesaj telsiz ağı (LoRa) üzerinden gateway'e ulaşsın.

Durum: gateway tarafı ve portal sayfası prototipi (adım 51) ile ESP8266 yazılımı ve STM32 tarafı (adım 32) yazıldı. STM32 tarafı ve protokol bilgisayarda test edildi; ESP8266 taslağı ve donanım bağlantısı henüz kartta denenmedi (bkz. `docs/kurulum/esp8266-kurulum.md`).

## 1. Akış

```
Telefon --Wi-Fi--> ESP8266 (portal) --UART--> STM32 düğümü --LoRa (AES-128-CCM)--> röleler --> Pi gateway --> panel
   ^                                                  |
   +------------- "gönderildi / ulaştı" ---------------+
```

1. Kullanıcı telefonda "Afet-Mesh" Wi-Fi ağına bağlanır (şifresiz, açık ağ). Telefon "oturum aç" bildirimi gösterir ve portal sayfası kendiliğinden açılır (captive portal).
2. Sayfada durum düğmesi (güvendeyim, yardım lazım, yaralı var, enkaz altındayım, su/yiyecek lazım, diğer), kişi sayısı ve en çok 24 baytlık kısa not vardır.
3. ESP8266 isteği doğrular, UART ile STM32'ye yollar. STM32 mesajı şifreleyip LoRa ile ağa verir.
4. Gateway'e ulaşınca ACK zinciriyle STM32'ye, oradan ESP8266'ya "ulaştı" bilgisi döner ve sayfa bunu gösterir.
5. Panelde mesaj, "yardım" türünde ve acil durumlarda kırmızı olarak görünür.

Neden 24 bayt? LoRa karesi küçüktür ve duty cycle %1 ile sınırlıdır (protokol.md). Uzun metin ağı tıkar. Hazır durum düğmeleri asıl bilgiyi taşır, not isteğe bağlıdır.

## 2. Ağ üzerindeki yük (tür 7, "yardım mesajı")

Büyük bayt sıralıdır, `gateway/receiver/report.py` ile `HELP_FORMAT = ">BBBBii"`:

| Alan | Boyut | Anlam |
|---|---|---|
| tür | 1 B | 7 |
| durum kodu | 1 B | 1 güvendeyim, 2 yardım lazım, 3 yaralı var, 4 enkaz altındayım, 5 su/yiyecek lazım, 6 diğer |
| kişi sayısı | 1 B | 1-255 |
| bayraklar | 1 B | bit0: konum var, bit1: konum telefondan değil, düğümün GPS'inden (yaklaşık) |
| enlem | 4 B | mikroderece, işaretli |
| boylam | 4 B | mikroderece, işaretli |
| not | 0-24 B | UTF-8 |

Toplam en çok 36 bayt. Konum kaynağı:
- Telefon konumu verirse (tarayıcı izni) onu kullanırız. Dikkat: tarayıcılar konumu yalnızca https'te verir; captive portal http olduğu için çoğu telefonda **çalışmaz**. Bunu kabul ediyoruz.
- Çalışmazsa STM32 kendi GPS konumunu (varsa) yazar ve bit1'i işaretler. Wi-Fi menzili (açık alanda yaklaşık 30-50 m) kadar belirsizlik vardır; panelde "yaklaşık konum" olarak gösterilir.
- Düğümün GPS'i de yoksa konumsuz gider. Gateway düğümün son bilinen konumunu gösterir.

Yalnız düğümün ekran/tuş arayüzünden gelen ek kodlar (portal ve web API'si bunları kabul etmez): **7 sessiz alarm** (zorlama PIN'i), **8 check-in**, **9 check-in kaçırıldı**. Ayrıntı: [guvenlik.md](guvenlik.md), kurulum: [kurulum/tft-tus-kurulum.md](kurulum/tft-tus-kurulum.md).

## 3. ESP8266 ile STM32 arasındaki UART sözleşmesi

9600 baud, 8N1, satır sonu `\r\n`. STM32 tarafı `firmware/core/help_msg.c`, ESP8266 tarafı `firmware/esp8266/portal/portal.ino`. Biçim, GPS'te kullandığımız NMEA mantığına benzer: `$...*HH`, `HH` iki hane onaltılık XOR sağlama toplamıdır (aynı çözücü kullanılabilir).

- ESP8266 -> STM32: `$MSG,<seq>,<kod>,<kisi>,<enlem_udeg>,<boylam_udeg>,<not>*HH`. Konum yoksa iki alan boş bırakılır. `<not>` virgül ve yıldız içermez (ESP8266 temizler).
- STM32 -> ESP8266: `$ACK,<seq>,<durum>*HH`; durum 0 kuyruğa alındı, 1 radyoya verildi, 2 gateway'e ulaştı, 3 reddedildi (çok sık veya yer yok), 4 başarısız (yeniden denemeler bitti veya 3 dk içinde ulaşmadı). ESP8266 kendi üretir: 5 = düğüm hiç cevap vermedi.
- STM32 -> ESP8266: `$STAT,<yol 0/1>,<bekleyen>*HH`, 5 sn'de bir; sayfa bundan "ağa bağlı / bağlı değil" bilgisini gösterir.
- Yanlış sağlama toplamlı satıra yanıt verilmez; ESP8266 ACK gelene kadar 1,5 sn aralıkla en çok 4 kez yeniden yollar.
- STM32 aynı `seq` ve aynı içerikle gelen satırı yeniden işlemez (yalnız durumu tekrar bildirir). Aynı `seq` başka içerikle gelirse ve eski kayıt bittiyse yeni mesaj sayılır (ESP8266 yeniden başlamış olabilir; seq rastgele başlar).

`<seq>` ESP8266'nın verdiği sıra numarasıdır; telefon sayfası ona bakarak durumu gösterir. STM32 aynı `seq`'i ikinci kez görürse yeniden işlemez, yalnız son durumu tekrar yollar (UART'ta satır kaybı olabilir).

## 4. Kötüye kullanım ve yük sınırı

Ağ şifresiz olduğu için herkes bağlanabilir. Önlemler:
- ESP8266: istemci başına en az 30 sn aralık (prototipte gateway aynısını uygular), toplamda dakikada en çok 6 mesaj.
- STM32: Yardım mesajları rapor kuyruğundan (adım 48) ayrı, 4 yuvalık kendi tablosunda tutulur. Yer yoksa yeni mesaj **reddedilir** (durum 3); eskisi atılmaz. Dakikada en çok 4 mesaj kabul edilir. Yol yokken bekleyen mesaj yol gelince gider; 3 dakikada ulaşmazsa başarısız (durum 4) sayılır.
- Radyo duty cycle bütçesi: bir yardım mesajı yaklaşık bir saha raporu kadar yer tutar; sınırlar `sim/duty_plan.py` bütçesinin içinde kalmalı.
- Gizlilik: mesaj ağ boyunca AES-128-CCM ile şifrelidir; Wi-Fi bacağı şifresizdir (telefon ile ESP8266 arası). Konum ve not herkese açık Wi-Fi üzerinden gittiği için bunu sayfada kısaca söylemek gerekir. Panel yalnızca gateway'in kendi ağında erişilebilir.

## 5. Web paneli ve mobil

- **Kurtarma ekibi paneli** (`gateway/dashboard`): "yardım" mesajları akışta görünür; acil kodlar (2, 3, 4) kırmızı ve haritada SOS halkasıyla işaretlenir. Panel zaten telefondan açılabilecek biçimde duyarlı (responsive) yazıldı.
- **Mobil uygulama**: yerel (Android/iOS) uygulama yerine **PWA** (ana ekrana eklenebilen web uygulaması) seçildi. Neden: ek geliştirme ve mağaza yok, aynı kod hem portal hem panel için çalışır, ağ kopsa bile açık kalır. İki kullanım var: (1) portal sayfası (mağdur, ESP8266'dan sunulur), (2) ekip paneli (gateway'den sunulur). Android yerel uygulama, zaman kalırsa adım 35'te kalır.
- **Gateway'e ESP8266 olmadan deneme**: panel `--portal` veya `--demo` ile başlatılırsa `/yardim` sayfası açılır ve gelen mesaj, ağdan gelmiş gibi aynı çözücüden geçirilip veritabanına yazılır. Sayfa, düğümdeki ESP8266'nın sunduğu `firmware/esp8266/portal/portal_page.html` ile aynı dosyadır ve aynı `/gonder`, `/durum`, `/yol` uç noktalarını kullanır; böylece afetzedenin düğümde göreceği ekran Pi'de de aynen görülür (Pi'de mesaj radyodan geçmez, doğrudan veritabanına yazılır).

Denemek için:
```
python -m gateway.dashboard.app --demo --portal --host 0.0.0.0
```
Sonra bilgisayarın IP adresiyle telefondan `http://<ip>:8000/yardim` açılır (aynı Wi-Fi'de). Panel `http://<ip>:8000/` adresindedir. Güvenlik notu: `--host 0.0.0.0` paneli yerel ağdaki herkese açar; yalnızca denemede kullanın.

## 6. ESP8266 donanım uyarıları (adım 32'de tekrar edilecek)

- Mantık seviyesi 3.3 V; ESP8266 pinleri 5 V'a dayanıklı değildir. STM32 de 3.3 V olduğundan doğrudan bağlanır: STM32 PD8 (TX) → NodeMCU D5 (GPIO14); STM32 PD9 (RX) ← NodeMCU D6 (GPIO12); ortak GND. GPIO15 (D8) ve GPIO0 (D3) kullanılmaz: açılışta belirli seviyede olmaları gerekir.
- Wi-Fi gönderimi sırasında akım tepeleri 300 mA'e çıkabilir. STM32 kartının 3.3 V pininden **beslemeyin**; NodeMCU'yu USB'den (Type-C) ayrı besleyin, yalnızca GND'yi ortak yapın.
- LoRa modülü ve ESP8266 aynı anda gönderirse besleme çöker; ayrı kaynak ve gerekirse 100-470 µF kondansatör.
- Anten LoRa modülünde takılı olmadan gönderim yapmayın.

## 7. Yapılacaklar

- [x] Gateway: tür 7 çözücü ve kodlayıcı, veritabanı sütunları (`people`, `node_pos`), panel akışında gösterim, prototip uç nokta ve portal sayfası, testler.
- [x] Adım 32 yazılımı: ESP8266 taslağı (AP, DNS yönlendirme, captive portal adresleri, `/gonder`, `/durum`, `/yol`, seri hat), STM32 USART3 sürücüsü ve `help_msg` (ayrıştırma, tür 7 üretimi, kuyruk, hız sınırı), düğümün kendi DATA sonucunu bildirmesi. Testler bilgisayarda geçti.
- [ ] Adım 32 donanım denemesi: ESP8266'yı yükleyip telefondan denemek, STM32'ye bağlayıp uçtan uca denemek (`docs/kurulum/esp8266-kurulum.md`).
- [ ] PWA kabuğu: manifest ve basit önbellek; panelin telefon görünümü.
- [ ] Sahada: mesajın uçtan uca gecikmesi ölçülür ve rapora yazılır.
