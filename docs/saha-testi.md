# Saha testi kılavuzu

Açık alanda menzil, teslim oranı, kendini onarma ve pil süresi ölçümlerini yapmak için kontrol listesi ve prosedür. Görev dağılımı ve günün sırası: [saha-gunu.md](saha-gunu.md). Bağlantılar: [kurulum/baglantilar.md](kurulum/baglantilar.md). Amaç, sahaya çıkmadan önce her şeyin masada doğrulanmış olması ve sahada yalnızca ölçüm yapılmasıdır.

## 1. Neyi ölçüyoruz

| Deney | Soru | Çıktı |
|---|---|---|
| A. Menzil | Düğüm gateway'den ne kadar uzakta hâlâ ulaşıyor? RSSI mesafeyle nasıl düşüyor? | mesafe kovasına göre RSSI ve teslim oranı, yol kaybı üssü n |
| B. Röle ve kendini onarma | Röle düğümü kesilip geri gelince veri ne kadar sürede yeniden ulaşıyor? | iyileşme süresi (sn), en az 3 tekrar |
| C. Pil süresi | Dolu pille düğüm ne kadar çalışıyor? | saat; akım (INA219) |
| D. GPS'siz konum için veri | GPS'li düğümlerin gerçek konumu ile RSSI birlikte kaydedilir | ham kayıtlar (analiz sonra) |

Deney D için düğümler her 4. raporda duydukları en güçlü 4 komşunun RSSI/SNR ortalamasını da yollar (komşu raporu, adım 39). Gateway bunları `link_samples` tablosuna yazar; böylece düğümler arası bağlantı gücü de kaydedilir. Konum çözümünün kendisi analiz aşamasında (adım 33b) yapılır.

## 2. Yasal ve güvenlik sınırları
- **Yayın gücü 10 dBm'i (10 mW) aşmamalı.** Yazılım zaten 10 dBm'e ve 433,05-434,79 MHz bandına kısıtlıdır. Güç yükseltici veya kazancı yüksek anten kullanmayın; BTK Tablo-1 madde 15a sınırı geçerlidir.
- **Görev çevrimi %1 sınırı:** rapor periyodunu 15 sn'den kısa yapmayın (araç buna izin vermez).
- **Anten takılı olmadan düğümü açmayın.** Antensiz yayın radyo modülünü bozabilir.
- **Gerilim:** tüm modüller 3,3 V mantıkla çalışır; GPS, IMU, INA219 ve Ra-02'ye 5 V vermeyin. Ortak GND şarttır. Ra-02 yayın anında akım çeker; bu yüzden besleme gevşek kablo veya zayıf pilden yapılmamalı.
- **Pil:** 18650 hücreleri yalnızca koruma devreli yatakta kullanın, hücre 2,5 V altına inmişse şarj etmeyin, hücre ısınır veya şişerse bırakın. Pilli düğümleri gözetimsiz bırakmayın, yağmurdan koruyun.
- Ödünç alınan kartlara yazmadan önce sahibinden izin alın.

## 3. Malzeme kontrol listesi
- [ ] Pi gateway + Ra-02 + anten; Pi için güç (laptoptan veya 5 V / 3 A güç bankası); Pi ile laptop arası ağ kablosu veya Wi-Fi paylaşımı
- [ ] Laptop (şarjlı, şarj kablosu), dizüstü SSH ve Python hazır
- [ ] Her düğüm için: STM32 kartı, Ra-02 + anten, GPS, IMU, INA219, 18650 yatak ve dolu pil, mini-USB kablo (yatak → kart)
- [ ] Yedek: ek pil, USB kablo, tel, 4,7 kΩ direnç (I2C çekme), yedek Ra-02 ve anten
- [ ] Mesafe ölçmek için: telefonda GPS uygulaması (gateway konumu ve mesafe doğrulaması), şerit metre veya adım sayacı
- [ ] Kâğıt, kalem veya telefonda not; saat (tüm kayıtlar aynı saatle tutulacak)
- [ ] Düğümlere etiket (düğüm numarası), pillerin dolu olduğunun kaydı

## 4. Sahaya çıkmadan önce masada doğrulama
Her adım geçmeden bir sonrakine geçmeyin.

1. **Testler:** `python -m pytest sim/tests gateway/tests firmware/tests -q` hepsi geçmeli.
2. **I2C sensörleri:** her düğümün IMU ve INA219'u için `python scripts/build_firmware.py sensortest --mpu --ina`, sonra `python scripts/flash.py sensortest --log --wait 25`. Beklenen: taramada `cihaz 0x40` ve `cihaz 0x68`; düz duran kartta Z ekseni yaklaşık +1000 mg. Tarama boşsa lehimi, SCL = PB6 / SDA = PB9 bağlantısını ve çekme dirençlerini kontrol edin.
3. **GPS:** `python scripts/build_firmware.py gpstest --gps`, `python scripts/flash.py gpstest --log --wait 35`, GPS'i açık havaya veya pencereye koyun. Beklenen: bayt akışı ve birkaç dakikada fix (soğuk başlangıçta 1-5 dk sürebilir). Fix yoksa antenin gökyüzünü görüp görmediğine bakın.
4. **Düğüm yazılımı:** her kart için ayrı kimlikle, sensörlü ve 15 sn periyotla:
   ```
   python scripts/dugum.py kartlar                                       # seri numaraları
   python scripts/dugum.py yukle 2 --sn <SN> --sensor --periyot 15      # düğüm 2
   python scripts/dugum.py yukle 3 --sn <SN> --sensor --periyot 15      # düğüm 3
   ```
   Sahada **süzgeç vermeyin** (`--zincir`/`--duyar` yok): süzgeç yalnızca masa üstü çok sekme deneyi içindir. Karta düğüm numarasını etiketleyin; `python scripts/dugum.py liste` hangi karta ne yüklendiğini gösterir.
5. **Gateway:** Pi'de güncel kodu çekin (`git pull`), anahtarı ortam değişkenine verin (veya `afet-gateway` servisini kurun: [docs/kurulum/pi-kurulum.md](kurulum/pi-kurulum.md), bölüm 6; servis çalışırken elle başlatmadan önce `sudo systemctl stop afet-gateway`). Pi'nin saatini ayarlayın (ağ olmadan saat sapar; kayıtlar bu saatle tutulur):
   ```
   sudo date -s "YYYY-MM-DD HH:MM:SS"      # laptop saatiyle aynı
   ```
6. **Masada 10 dakikalık deneme:** Pi'de gateway'i `--origin <enlem>,<boylam> --kayit deneme.csv` ile başlatın; düğümler yanında iken panelde rapor, GPS konumu ve güç görünmeli. Sonra `python scripts/saha_analiz.py gateway.db` hata vermeden özet yazmalı. Gerçek saha verisine karışmaması için bu deneme sonrası ayrı bir veritabanı ve kayıt dosyası kullanın (`--db saha.db --kayit saha.csv`).
7. **Pil:** tüm düğüm pilleri dolu, her yatak çıkışı 5 V, kartlar açılınca LED yanıyor.

### SF karşılaştırması (isteğe bağlı, menzil deneyi için)
Yayılma faktörü yükseldikçe alıcı duyarlılığı artar (menzil uzar), ama kare süresi katlanır: SF9'da yaklaşık 3,5 kat, SF10'da yaklaşık 6,5 kat uzar. Bu yüzden rapor periyodu da uzar (SF9'da yaklaşık 49 sn, SF10'da yaklaşık 91 sn) ve gecikme artar. Karşılaştırmak için aynı hatta önce SF7, sonra SF9 ile aynı menzil deneyini yapın:
```
python scripts/dugum.py yukle 2 --sn <SN> --sensor --sf 9        # periyotları kendisi hesaplar
python -u -m gateway.radio.run --sf 9 --db saha_sf9.db --origin <enlem>,<boylam> --kayit saha_sf9.csv
```
**Bütün düğümler ve gateway aynı SF'de olmalı**; farklıysa birbirini duymaz (gateway 2 dakika kare alamazsa uyarı yazar). Her SF için ayrı veritabanı kullanın.

## 5. Sahada kurulum
1. Gateway'i açık, yüksek ve engelsiz bir noktaya koyun (anten dik, metal ve duvardan uzak). Gateway konumunu telefondan alın (enlem, boylam, 6 hane).
2. Pi'de gateway'i başlatın (`-u` şart, yoksa çıktı tamponlanır):
   ```
   cd ~/afet-mesh && source venv/bin/activate
   MESH_AES_KEY=<anahtar> python -u -m gateway.radio.run --db saha.db --origin <enlem>,<boylam> --kayit saha.csv
   ```
   Anahtar `.env` dosyasından veya ortam değişkeninden gelir; komutu geçmişe veya başka birine yazmayın.
3. Düğümü gateway yanındayken açın; panelde veya gateway çıktısında ilk raporu görün (en fazla 1-2 dakika: yol kuruluyor, ilk rapor 15 sn periyotla gelir). Gelmeden uzaklaşmayın.
4. Paneli laptoptan SSH tüneliyle açın (`ssh -L 8000:127.0.0.1:8000 pi@<adres>`, tarayıcıda `http://127.0.0.1:8000`).

## 6. Deney prosedürleri

### A. Menzil
1. Düğüm 2'yi gateway'den başlayarak düz bir hat boyunca uzaklaştırın. Her durakta (örneğin 100, 200, 300 m...) yaklaşık 2 dakika bekleyin; 15 sn periyotla bu süre durak başına yaklaşık 8 rapor verir.
2. Her durakta kaydedin: saat, yaklaşık mesafe, görüş hattı var mı (açık, ağaç, bina), anten yönü, hava.
3. Ardışık iki durakta rapor gelmiyorsa 3 dakika bekleyin; hâlâ gelmiyorsa menzil sınırına yaklaştınız. Son raporun geldiği durağı ve ilk gelmeyen durağı işaretleyin; sonra geri dönerek ara noktalarla sınırı daraltın.
4. Aynı hattı bir de gateway'e geri doğru yürüyerek tekrarlayın (tek yönlü ölçüm yanıltabilir).
5. Düğümü sabit bir taşıma biçimiyle tutun (aynı yükseklik, gövdeden uzak); anten konumu RSSI'ı birkaç dB değiştirir.

### B. Röle ve kendini onarma (en az 3 tekrar)
1. En az üç düğüm: gateway'e doğrudan ulaşamayan düğümü (uzaktaki) ve ikisinin ortasındaki röleyi yerleştirin. Düğümün gateway'e röle üzerinden ulaştığını panelden doğrulayın (kayıtta `son sekme` röle numarası).
2. Rölenin gücünü kesin; kesme anının saatini yazın.
3. Gücü geri verin; geri takma anını yazın. Uzak düğümün ilk yeni raporunun gateway'de göründüğü saati kaydedin.
4. İyileşme süresi = (uzak düğümün ilk yeni raporu) − (röle geri takıldığı an). Üç tekrarın ortalama ve aralığını alın.
5. Alternatif yolu olan bir yerleşim (elmas: iki röle) kurabiliyorsanız rölelerden biri kesilince veri ikinci röle üzerinden ne sürede geldiğini de ölçün; asıl self-healing ölçümü budur.

### C. Pil süresi
1. Dolu pille düğümü gateway menzilinde sabit bir yerde başlatın; başlangıç saatini yazın.
2. Gateway kayıtta rapor gelmeyi bıraktığı son saati bulun (panel: düğümün son görülme saati). Süre = son rapor − başlangıç.
3. INA219 akımı raporla gelir (panelde düğüm ayrıntısında); farklı durumlarda (yayın anı, alıcı bekleme) akım ortalamasını not edin.

### D. GPS'siz konum için veri
GPS'li düğümleri tanınan noktalara (örneğin üçgen köşelerine) koyun, bir düğümle üçgen içinde yürüyün; gateway kayıtlarını ve rapor konumlarını saklayın. Analiz sonradan yapılır.

### Saha defteri (web sayfası, kâğıt yerine)
Her durağı ve her röle kesme/takma anını kâğıda yazmak yerine panelin `/saha` sayfasına kaydedin. Kayıt Pi'nin saatiyle `gateway.db` içindeki `field_notes` tablosuna yazılır; `saha_analiz.py` bunları gateway kayıtlarıyla eşleyip duraklardaki RSSI'yı ve iyileşme sürelerini kendisi hesaplar.

Açma (bir kez; panel servisi `--saha` seçeneğiyle başlar). **Pi terminali:**
```
cd ~/afet-mesh && git pull
sudo cp gateway/deploy/afet-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl restart afet-dashboard
```
Sonra **bilgisayarda PowerShell** ile tünel: `ssh -L 8000:127.0.0.1:8000 pi@<adres>`, tarayıcıda `http://127.0.0.1:8000/saha`. Panel parolayla korunduğu için sayfa Pi'nin "AfetMesh" Wi-Fi ağına bağlı telefondan da açılır: `http://10.42.0.1:8000/saha` ([kurulum/pi-kurulum.md](kurulum/pi-kurulum.md), Wi-Fi erişim noktası). Konum kutuları bilgisayarda boş kalabilir; telefonun harita uygulamasından enlem/boylamı okuyup yazın. Sayfanın üstünde Pi saati ile cihaz saati arasındaki fark görünür; 5 sn'den büyükse Pi saatini güncelleyin.

Kullanım: olay düğmesini seçin, düğüm numarasını ve gerekiyorsa mesafeyi yazın, Kaydet'e basın.
- **Durak (mesafe):** düğüm no + mesafe (m). Düğümü durağa koyduktan sonra 1-2 dk bekleyip kaydedin; analiz kayıt anından 30 sn öncesi ile 90 sn sonrasını alır.
- **Röle kesildi / geri takıldı:** düğüm no = **rölenin** numarası. Kesme anında ve geri takma anında ayrı ayrı basın. Analiz, o ana kadar rapor yollayan diğer düğümler için "kesmeden sonra ilk rapor" ve "geri takmadan sonra ilk rapor" sürelerini yazar.
- **Düğüm açıldı / kapatıldı** ve **Not:** pil deneyinin başlangıcı, hava, anten yönü gibi her şey için.

Analizde çıktının sonunda "saha defteri" bölümü görünür (`python scripts/saha_analiz.py saha.db`).

## 7. Ölçüm tablosu (sahada doldurun)

| Saat | Deney | Düğüm | Konum / mesafe (m) | Görüş hattı | Not |
|---|---|---|---|---|---|
| | | | | | |

İyileşme süresi tablosu (`docs/olcumler/veri/lora_iyilesme.csv` biçimiyle):

| Tekrar | Kesme anı | Geri takma anı | Röle ilk veri | Uzak düğüm ilk veri | İyileşme (sn) |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

## 8. Test sonrası
1. Gateway'i `Ctrl+C` ile durdurun (veritabanı düzgün kapanır).
2. Verileri bilgisayara alın: `scp pi@<adres>:~/afet-mesh/saha.db .` ve `saha.csv`. Hem veritabanı hem CSV'yi yedekleyin.
3. Analiz:
   ```
   python scripts/saha_analiz.py saha.db --kaydet saha1
   ```
   Çıktı: `docs/olcumler/veri/saha1.csv` ve `docs/olcumler/grafikler/sekil-saha1.png`; konsolda mesafe kovalarına göre RSSI, teslim oranı ve uydurulan yol kaybı üssü n.
4. CSV ve grafiği commit edebilirsiniz. **Veritabanını (`*.db`) commit etmeyin:** içinde güvenlik sayaçları var, `.gitignore` zaten dışarıda tutar.
5. Sonuçları tez ve README'ye işleyin. Ölçülmeyen şey için başarı iddia etmeyin; kötü çıkan sonuç da nedeniyle birlikte raporlanabilir.

### Tekrarlı ölçüm özeti ve simülasyon kalibrasyonu
Her ölçüm en az 3 kez tekrarlanır. İyileşme sürelerinin ortalamasını ve güven aralığını almak için tabloyu CSV'ye yazıp:
```
python scripts/tekrar_ozet.py docs/olcumler/veri/lora_iyilesme.csv iyilesme_s
```
Raporda "ortalama ± aralık (n = ...)" yazın; n küçükse bunu açıkça belirtin. `saha_analiz.py` çıktısındaki yol kaybı üssü ve 1 m kaybını simülasyonla karşılaştırmak için:
```
python scripts/sim_kalibre.py --n <üs> --pl0 <1 m kaybı> --olculen-menzil <metre>
```

### Ağ koptuğunda raporlar
Düğüm gateway'e yol bulamazken saha raporlarını 8'e kadar kuyruğa alır ve yol gelince sırayla yollar. Bu raporlar "gecikmeli" işaretlenir; konumları alındıkları yerle aynı olduğu için RSSI-mesafe analizine katılmaz, ama panelde ve mesaj sayımında görünür. Düğüm 10 sn'den uzun takılırsa watchdog kartı yeniden başlatır; bu durum sağlık raporunda ve `saha_analiz.py` düğüm sağlığı satırında "watchdog sıfırlaması: evet" olarak görünür.

## 9. Sorun giderme

| Belirti | Olası neden | Ne yapılır |
|---|---|---|
| Düğümde kırmızı LED (turuncu/kırmızı arıza) yanıyor | Ra-02 bulunamadı: kablo veya besleme | SPI kablosu ve 3,3 V'u kontrol edin; modül yeniden kurulmayı dener |
| Rapor gelmiyor, düğüm LED'i yeşil yanıp sönüyor | Gateway'e yol kurulmadı veya menzil dışı | yaklaşın; gateway çalışıyor mu bakın |
| Rapor geliyor ama GPS yok | Fix yok (GPS gökyüzünü görmüyor) | açık alanda bekleyin; ilk fix 1-5 dk |
| Panelde pil "bilinmiyor" | Beklenen: INA219 5 V hattını ölçer, hücre yüzdesi hesaplanmaz | pil süresini saatle ölçün |
| `sayac_esitlendi` olayı | Gateway uzun süre kapalıydı; sayaç otomatik eşitlendi | bilgi amaçlı; yaklaşık iki rapor kaybolur |
| `klon_alarmi` | Sayaç anomalisi (düğüm çok sık yeniden başladı veya sahte kare) | gerçek saldırı yoksa düğüm gücünü kontrol edin |
| Gateway çıktısı görünmüyor | Python çıktıyı tamponluyor | `python -u` ile başlatın |
| Çözülemeyen kareler (`çözülemedi`) | Aynı bandda yabancı 433 MHz cihaz | normal, reddedilir |
| Tarama boş (sensortest) | Lehim, SCL/SDA ters, çekme direnci yok | kabloları ve lehimi kontrol edin; 4,7 kΩ ile SCL ve SDA'yı 3,3 V'a çekin |
