# ESP8266 Wi-Fi portalı: kurulum ve deneme

Amaç: telefonlar "Afet-Mesh" Wi-Fi ağına bağlanıp durum, kişi sayısı ve kısa not gönderebilsin; mesaj STM32 düğümü üzerinden telsiz ağıyla gateway'e ulaşsın. Tasarım: [mesaj-arayuzu.md](../mesaj-arayuzu.md).

**Donanım uyarıları (önce okuyun)**
- ESP8266 ve STM32 3,3 V mantıkla çalışır. **5 V'u hiçbir sinyal pinine vermeyin.**
- NodeMCU'yu **kendi USB kablosundan** besleyin (bilgisayar, powerbank veya 5 V adaptör). STM32 kartının 3V pininden beslemeyin: Wi-Fi yayını sırasında akım tepeleri 300 mA'e çıkar ve kartın regülatörü ile LoRa modülünü çökertebilir.
- İki kart arasında yalnızca üç kablo: TX, RX ve **ortak GND**. GND'yi bağlamazsanız veri bozuk gelir.
- STM32 kartlarına lehim yapmayın; dupont kablo kullanın.

## 1. Bağlantı

| STM32F407 Discovery | NodeMCU (ESP8266) |
|---|---|
| PD8 (USART3 TX) | D5 (GPIO14, RX) |
| PD9 (USART3 RX) | D6 (GPIO12, TX) |
| GND | GND |

TX ve RX çaprazdır. D3 (GPIO0), D4 (GPIO2) ve D8 (GPIO15) açılışta belirli seviyede olmak zorundadır; bu pinlere bir şey bağlamayın.

## 2. ESP8266 yazılımını yükleme (Arduino IDE, bir kez)

1. Arduino IDE 2.x kurun (arduino.cc).
2. Dosya > Tercihler > "Ek kart yöneticisi adresleri" alanına `https://arduino.esp8266.com/stable/package_esp8266com_index.json` ekleyin.
3. Araçlar > Kart > Kart Yöneticisi: "esp8266" (ESP8266 Community) paketini kurun.
4. `firmware/esp8266/portal/portal.ino` dosyasını açın (aynı klasördeki `portal_page.h` kendiliğinden gelir).
5. Araçlar > Kart: "NodeMCU 1.0 (ESP-12E Module)"; Port: NodeMCU'nun COM portu (Type-C ile bilgisayara takılı).
6. Yükle'ye basın. Derleme hatası olursa hata metnini bana iletin; taslak bilgisayarda derlenemedi (Arduino araçları kurulu değil), yalnızca protokol tarafı test edildi.
7. Araçlar > Seri Port Ekranı, 115200: `AP "Afet-Mesh" hazır: http://192.168.4.1/` yazmalı.

Portal sayfası `firmware/esp8266/portal/portal_page.html`. Değiştirirseniz `python scripts/esp_sayfa.py` ile `portal_page.h` yeniden üretilir (elle düzenlemeyin; test bunu denetler).

## 3. Önce ESP8266'yı tek başına deneyin (STM32 bağlı değil)

1. Telefondan Wi-Fi listesinde **Afet-Mesh** ağına bağlanın (şifresiz). "Oturum aç" bildirimi gelmeli ve sayfa açılmalı. Açılmazsa tarayıcıdan `http://192.168.4.1/` yazın.
2. Sayfanın üstünde "Düğümle bağlantı yok. Mesaj gönderilemeyebilir." uyarısı görünmeli (STM32 yok).
3. Bir durum seçip Gönder'e basın: yaklaşık 6 sn sonra "Düğüm cevap vermiyor" çıkmalı (ESP8266 4 kez dener, sonra vazgeçer). Bu, ESP8266 tarafının çalıştığını gösterir.
4. 30 sn içinde ikinci mesaj denerseniz "Biraz bekleyin" yanıtı gelmeli (telefon başına sınır).

## 4. STM32'ye bağlayın ve uçtan uca deneyin

1. Düğüm yazılımını portal seçeneğiyle derleyip yükleyin (anten takılı olsun, yayın yapar):
   ```
   python scripts/dugum.py yukle 3 --sn <SN> --esp               # sensörsüz
   python scripts/dugum.py yukle 3 --sn <SN> --sensor --esp      # sensörlü
   ```
2. Kabloları bağlayın (bölüm 1). Pi'de gateway çalışıyor olmalı (`journalctl -u afet-gateway -f`).
3. Telefon sayfasındaki uyarı kaybolmalı; yol varsa "Telsiz ağına bağlı." yazmalı (5-10 sn sürer).
4. Mesaj gönderin. Sırayla: "ağa verilmeyi bekliyor" (0), "gönderildi" (1), "Mesajınız kurtarma merkezine ulaştı" (2).
5. Pi günlüğünde kaynak 3'ten bir DATA karesi görünmeli (36 bayta kadar). Paneldeki mesaj akışında "yardım" türünde, durum adı ve kişi sayısıyla görünmeli. Acil kodlar (yardım lazım, yaralı var, enkaz altındayım) kırmızıdır.
6. Gateway'in güncel olması gerekir (`git pull`); eski sürüm tür 7'yi çözemez ve `rapor_hatasi` alarmı verir.

Düğüm günlüğü (`python scripts/flash.py dugum-3 --log-only --sifirlama-yok --sn <SN>`): `ESP mesaj #n kod k` ve `ESP ack #n durum d` satırları.

## 5. Sorun giderme

| Belirti | Olası neden | Ne yapılır |
|---|---|---|
| "Afet-Mesh" ağı görünmüyor | NodeMCU açılmadı, yazılım yüklenmedi | Seri port ekranına bakın |
| Sayfa kendiliğinden açılmıyor | Telefon "internetsiz ağ" diye bağlantıyı kesti | Wi-Fi ayarlarında "yine de bağlı kal" deyin, `http://192.168.4.1/` açın |
| Hep "Düğümle bağlantı yok" | TX/RX ters, GND yok, yanlış pin | Bölüm 1; TX↔RX çaprazı ve GND'yi kontrol edin |
| "Düğüm cevap vermiyor" | STM32'de `--esp` olmadan yazılım var | `dugum.py ... --esp` ile yeniden yükleyin |
| "Mesaj ulaştırılamadı" (4) | Ağa yol yok veya 3 dk içinde onay gelmedi | Gateway ve düğümler açık mı, yol var mı (`yol kuruldu` satırı) |
| "Çok sık mesaj" (3) | STM32 dakikada 4 mesaj sınırı veya yuvalar dolu | Bir dakika bekleyin |
| Konum yok | Tarayıcı https olmadığı için konumu vermiyor | Beklenen; sensörlü düğüm kendi GPS'ini ekler (panelde "yaklaşık konum") |
