# Yardım mesajı arayüzü (Wi-Fi portalı, web paneli, mobil)

Bu belge, Wi-Fi ağımıza bağlanan bir kişinin durum, konum ve kısa mesaj gönderebilmesi ve ekibin bunu görebilmesi için tasarımı anlatır. Hedef: telefonu olan, interneti olmayan bir kişi tek ekranda üç dokunuşla "yardım lazım" diyebilsin. Mesaj telsiz ağı (LoRa) üzerinden gateway'e ulaşsın.

Durum: gateway tarafı ve portal sayfası prototipi yazıldı ve bilgisayarda test edildi (adım 51). ESP8266 ve STM32 tarafı (adım 32) donanım gelince yazılacak; aşağıdaki sözleşme ona göre hazırlandı.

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

## 3. ESP8266 ile STM32 arasındaki UART sözleşmesi

Taslak (adım 32'de donanımla doğrulanacak). 9600 baud, 8N1, satır sonu `\r\n`. Biçim, GPS'te kullandığımız NMEA mantığına benzer: `$...*HH`, `HH` iki hane onaltılık XOR sağlama toplamıdır (aynı çözücü kullanılabilir).

- ESP8266 -> STM32: `$MSG,<seq>,<kod>,<kisi>,<enlem_udeg>,<boylam_udeg>,<not>*HH`. Konum yoksa iki alan boş bırakılır. `<not>` virgül ve yıldız içermez (ESP8266 temizler).
- STM32 -> ESP8266: `$ACK,<seq>,<durum>*HH`; durum 0 kuyruğa alındı, 1 radyoya verildi, 2 gateway'e ulaştı, 3 reddedildi (çok sık), 4 hata.

`<seq>` ESP8266'nın verdiği sıra numarasıdır; telefon sayfası ona bakarak durumu gösterir. STM32 aynı `seq`'i ikinci kez görürse yeniden işlemez, yalnız son durumu tekrar yollar (UART'ta satır kaybı olabilir).

## 4. Kötüye kullanım ve yük sınırı

Ağ şifresiz olduğu için herkes bağlanabilir. Önlemler:
- ESP8266: istemci başına en az 30 sn aralık (prototipte gateway aynısını uygular), toplamda dakikada en çok 6 mesaj.
- STM32: Mesaj, rapor kuyruğuyla (adım 48) aynı kuyruğa girer, doluysa en eskiyi atmak yerine yeni gelen **reddedilir** (durum 3); kurtarma isteği periyodik raporun yerini almamalı. Bu fark kodlanırken ayrıca ele alınacak.
- Radyo duty cycle bütçesi: bir yardım mesajı yaklaşık bir saha raporu kadar yer tutar; sınırlar `sim/duty_plan.py` bütçesinin içinde kalmalı.
- Gizlilik: mesaj ağ boyunca AES-128-CCM ile şifrelidir; Wi-Fi bacağı şifresizdir (telefon ile ESP8266 arası). Konum ve not herkese açık Wi-Fi üzerinden gittiği için bunu sayfada kısaca söylemek gerekir. Panel yalnızca gateway'in kendi ağında erişilebilir.

## 5. Web paneli ve mobil

- **Kurtarma ekibi paneli** (`gateway/dashboard`): "yardım" mesajları akışta görünür; acil kodlar (2, 3, 4) kırmızı ve haritada SOS halkasıyla işaretlenir. Panel zaten telefondan açılabilecek biçimde duyarlı (responsive) yazıldı.
- **Mobil uygulama**: yerel (Android/iOS) uygulama yerine **PWA** (ana ekrana eklenebilen web uygulaması) seçildi. Neden: ek geliştirme ve mağaza yok, aynı kod hem portal hem panel için çalışır, ağ kopsa bile açık kalır. İki kullanım var: (1) portal sayfası (mağdur, ESP8266'dan sunulur), (2) ekip paneli (gateway'den sunulur). Android yerel uygulama, zaman kalırsa adım 35'te kalır.
- **Gateway'e ESP8266 olmadan deneme**: panel `--portal` veya `--demo` ile başlatılırsa `/yardim` sayfası açılır ve gelen mesaj, ağdan gelmiş gibi aynı çözücüden geçirilip veritabanına yazılır.

Denemek için:
```
python -m gateway.dashboard.app --demo --portal --host 0.0.0.0
```
Sonra bilgisayarın IP adresiyle telefondan `http://<ip>:8000/yardim` açılır (aynı Wi-Fi'de). Panel `http://<ip>:8000/` adresindedir. Güvenlik notu: `--host 0.0.0.0` paneli yerel ağdaki herkese açar; yalnızca denemede kullanın.

## 6. ESP8266 donanım uyarıları (adım 32'de tekrar edilecek)

- Mantık seviyesi 3.3 V; ESP8266 pinleri 5 V'a dayanıklı değildir. STM32 de 3.3 V olduğundan doğrudan bağlanır: TX↔RX çapraz, ortak GND.
- Wi-Fi gönderimi sırasında akım tepeleri 300 mA'e çıkabilir. STM32 kartının 3.3 V pininden **beslemeyin**; NodeMCU'yu USB'den (Type-C) ayrı besleyin, yalnızca GND'yi ortak yapın.
- LoRa modülü ve ESP8266 aynı anda gönderirse besleme çöker; ayrı kaynak ve gerekirse 100-470 µF kondansatör.
- Anten LoRa modülünde takılı olmadan gönderim yapmayın.

## 7. Yapılacaklar

- [x] Gateway: tür 7 çözücü ve kodlayıcı, veritabanı sütunları (`people`, `node_pos`), panel akışında gösterim, prototip uç nokta ve portal sayfası, testler.
- [ ] Adım 32: ESP8266 yazılımı (AP, DNS yönlendirme, captive portal algılama adresleri, `/gonder` ucu, UART), STM32 UART ayrıştırıcı ve tür 7 üretimi, test.
- [ ] STM32'de yardım mesajı için öncelikli kuyruk kuralı (bölüm 4).
- [ ] PWA kabuğu: manifest ve basit önbellek; panelin telefon görünümü.
- [ ] Sahada: mesajın uçtan uca gecikmesi ölçülür ve rapora yazılır.
