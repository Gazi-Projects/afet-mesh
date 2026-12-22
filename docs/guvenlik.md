# Güvenlik

Simülasyondaki prototip: `sim/security.py`. STM32 uygulaması Adım 23'te aynı biçimle yapılacaktır.

## Tehdit modeli
- **Dinleyen saldırgan:** havadaki paketleri duyar. Karşı önlem: yük şifreli (AES-128).
- **Sahtecilik:** saldırgan kendi paketini ağa sokmak ister. Karşı önlem: 4 baytlık doğrulama etiketi (MAC); anahtarı bilmeyen geçerli etiket üretemez.
- **Tekrar oynatma (replay):** saldırgan geçerli bir paketi kaydedip sonra yeniden yollar. Karşı önlem: her kaynağın artan sayacı.
- **Klon / çalınmış anahtar:** saldırgan bir düğümün anahtarını ve kimliğini kopyalar. Karşı önlem: tam önleme yok; sayaç anomalisi tespit edilip alarm üretilir.
- **Kapsam dışı:** radyo karıştırma (jamming), fiziksel erişimle anahtar okuma, yan kanal saldırıları.

## Biçim
- **AES-128-CCM**, 4 baytlık etiket (mevcut paket formatındaki `tag` alanı). CCM: aynı anahtarla hem şifreler hem doğrular.
- **Nonce (12 bayt):** kaynak (1) + paket türü (1) + 32 bit sayaç (4) + 6 sıfır. Aynı anahtarla aynı nonce'un tekrar kullanılması CCM'i bozar; bu yüzden sayaç asla tekrar etmemeli.
- **Sayaç:** her düğümün 32 bit çerçeve sayacı. Pakette yalnızca alt 16 bit (`seq`) taşınır; alıcı üst 16 biti önceki sayaçtan çıkarır (taşmayı da kapsar). Ek bayt maliyeti yoktur.
- **Doğrulanan başlık (AAD):** `src`, `dst`, `ptype`, `seq`. Hop'ta değişen `next_hop`, `ttl`, `last_hop` doğrulanmaz.
- **Anahtar:** repoda tutulmaz. `MESH_AES_KEY` ortam değişkeninden okunur (yoksa süreç için rastgele üretilir). Gerçek cihazda anahtar flash'ta, repoda yalnızca `.env.example`.

## Alıcı kuralları
| Durum | Anlamı | Davranış |
|---|---|---|
| `ok` | Etiket geçerli, sayaç ileri | Kabul, sayaç güncellenir |
| `ok` (geç) | Etiket geçerli, sayaç geride ama son 32 sayaç penceresinde ve daha önce görülmemiş | Kabul (çok sekmeli ağda sıra dışı gelen paket) |
| `dup` | Aynı kare, son kabul edilenle özdeş | Atılır (yeniden gönderim) |
| `replay` | Daha önce kabul edilmiş eski kare | Atılır |
| `regression` | Etiket geçerli ama sayaç pencerenin dışında geride ve kare yeni | Atılır, anomali olayı |
| `jump` | Sayaç son değerin 1024'ten fazla ilerisinde | Atılır, anomali olayı |
| `bad_tag` | Etiket geçersiz | Atılır |

60 sn içinde 3 anomali olayı (`regression` veya `jump`) aynı kaynaktan gelirse **klon / sıfırlanma şüphesi alarmı** verilir.

## Kalıcı sayaç
Düğüm yeniden başlayınca sayaç geri dönerse meşru düğüm de `regression` verir (klon gibi görünür). Çözüm: flash'a her 64 karede bir "rezerv sınır" yazılır, açılışta sayaç bu sınırdan başlar (en çok 64 numara atlanır, flash aşınması düşük kalır).

## Gateway uzun süre kapalı kalırsa: sayaç eşitleme
Düğüm gateway'e ulaşamasa da sayacını ilerletir (HELLO ve rapor başına 1; yaklaşık saatte 240). Gateway birkaç saat kapalı kalırsa sayaç 1024'ten fazla ilerler ve `jump` kuralı yüzünden düğüm sonsuza dek reddedilirdi (elle `security_state` satırı silmek gerekirdi). Gateway artık şu koşulda kendiliğinden yeniden eşitler:
- etiketi geçerli ve sayaç 1024'ten fazla ilerde olan kare geldi,
- bu kaynaktan son geçerli kare en az 120 sn önce kabul edilmişti (düğüm sessizdi),
- art arda 3 farklı, artan sayaçlı geçerli kare geldi (aynı karenin yeniden gönderimi sayılmaz).

O zaman sayaç yeni değere çekilir ve panelde `sayac_esitlendi` olayı görünür (bilgi amaçlı). Eşitleme sürerken ilk iki kare kabul edilmez (ACK verilmez), bu yüzden yaklaşık iki rapor kaybolur. Eşitleme sürerken `klon_alarmi` verilmez. Düğüm aktifken (son 120 sn içinde geçerli kare varsa) büyük sıçrama hâlâ saldırı sayılır ve alarm verir. 16 bit sıra numarası en çok 9 tur döndüğü durumlar (yaklaşık 590 bin kare, haftalarca kapalı kalma) için de çözülür.

Kalan risk: anahtarı çalan bir saldırgan, meşru düğüm sessizken sayacı ileri çekebilir ve düğümün sonraki kareleri `regression` olarak reddedilir; bu durum alarm verir (`sayac_esitlendi` + `klon_alarmi`). Anahtar çalınmışsa zaten her kare sahte üretilebilir; bu yüzden eşitleme güvenliği anahtarın gizliliğinden fazla azaltmaz.

## Bilinen sınırlar
- **Tek ortak ağ anahtarı:** bir düğüm ele geçirilirse tüm ağ anahtarı gider. Düğüm başına anahtar türetme (ör. ağ anahtarı + düğüm kimliği) ileride değerlendirilecek.
- **Hop alanları doğrulanmaz:** saldırgan `ttl` veya `next_hop`'u değiştirip paketi düşürtebilir (hizmet engelleme).
- **Çalınmış anahtarla ileri sayaç:** klon, meşru düğümün sayacının biraz ilerisinde (1024'ten az) başlarsa kabul edilir ve meşru düğümün sonraki kareleri reddedilir.
- **4 baytlık etiket:** rastgele tahminle kabul olasılığı kare başına 2^-32. LoRa'nın düşük hızı ve duty cycle sınırı nedeniyle saldırganın deneme sayısı sınırlıdır (20000 denemede 0 kabul).
- **Replay penceresi:** yalnızca son 64 kare özdeş mi diye karşılaştırılır; daha eski tekrarlar `regression` olarak sınıflanır.

## Sıra dışı gelen mesaj ve röle sayaç eşitlemesi

- **Geç gelen mesajın kaydı:** Çok sekmeli ağda paketler sıra değiştirebilir. Geç kabul penceresinden giren paketin kaydı artık paketin kendi sayacıyla yapılır (`Receiver.accepted`). Önceden en yüksek sayaç kullanıldığı için bu mesaj, daha önce kaydedilmiş bir mesajla aynı kimliği alıp sessizce atılıyordu ve düğüm onu teslim edilmiş sanıyordu. Test: `gateway/tests/test_gec_gelen.py`.
- **Rölelerde eşitleme:** Gateway'deki sayaç eşitleme (sessizlik 120 sn, art arda 3 tutarlı kare, en çok 9 sarma) C alıcısına da eklendi ve düğüm kodunda açık. Röle uzun süre kopuk kalsa da komşusunu geri alır; sessiz olmayan kaynağın sıçraması yine alarm üretir. Python ile C aynı davranır (`firmware/tests/test_c_core.py`).
- Bilinen küçük fark: geçmiş tablosu 64 girişi aşınca Python simülasyonu geç kabul edilen kayıtları sınırsız tutar, C sınırlıdır. Gerçek davranış C'dir.

## Cihaz PIN'i, zorlama PIN'i ve check-in

Düğümün ekranı (TFT + tuş takımı) PIN ile kilitlenir. Kod: `firmware/core/pin.c`, `firmware/core/ui.c`.

- **Saklama:** PIN düz metin tutulmaz. 4-8 haneli PIN, 16 baytlık rastgele tuzla birleştirilip 2048 turlu AES tabanlı (Davies-Meyer) bir özete çevrilir. Tuz donanım rastgele sayı üretecinden (PLL açıkken; yoksa çevrim sayacı ve çip kimliğinden) gelir. Kayıt 64 bayttır (sürüm, tur sayısı, tuz, iki özet, CRC-32) ve flash sektör 10'a eklenir.
- **Deneme sınırı:** yanlış deneme sayısı doğrulamadan **önce** flash'a yazılır; kartın gücünü kesmek denemeyi geri almaz. 5 yanlıştan sonra bekleme 30 sn'den başlar, her yanlışta ikiye katlanır, en çok 64 dk. Bekleme sırasında doğru PIN de kabul edilmez. Yeniden açılışta bekleme baştan başlar.
- **Zorlama (duress) PIN'i:** kurulumda ikinci bir PIN belirlenir. Bu PIN ile kilit açılır, ekran normal görünür, ama gateway'e tür 7 mesajı **kod 7 (sessiz alarm)** gider. O oturumdaki check-in de kod 7 taşır. Amaç, baskı altında PIN vermek zorunda kalan kişinin durumunu belli etmeden haber verebilmesidir.
- **SOS PIN'siz:** yardım istemek kilide takılmamalı; `A` tuşu kilit ekranından da SOS menüsünü açar. Kilit yalnızca ayrıntılara ve check-in'e erişimi korur.
- **Check-in:** isteğe bağlı sürede (`CHECKIN_PERIOD_S`) PIN ile check-in yapılmazsa **kod 9 (check-in kaçırıldı)** gider ("ölü adam anahtarı"). Normal check-in kod 8'dir.
- **Ağ üzerinden challenge-response yapılmadı:** ağ katmanı zaten kimlik doğrulamalı (AES-CCM etiketi) ve tekrara karşı korumalı (sayaç). PIN cihazdan hiç çıkmaz; yalnızca ekrandaki yerel erişimi korur. Ağ üzerinden PIN sorgusu eklemek yeni saldırı yüzeyi (PIN deneme kanalı) açardı.
- **Kod 7-9 yalnız cihazdan:** gateway bu kodları çözer ve panelde gösterir; ama Wi-Fi portalı ve web API'si yalnız kod 1-6'yı kabul eder. Böylece telefondan sessiz alarm veya check-in uydurulamaz.

**Sınırlar (dürüst olmak için):**
- 4-8 haneli PIN'in uzayı küçüktür (10^4 - 10^8). Flash okuma koruması (RDP) açık değilse kartın flash'ı dökülüp özet çevrimdışı denenebilir; 2048 tur bunu yavaşlatır ama engellemez. Bu bir kaba kuvvet engeli değil, günlük kurcalamaya karşı bir önlemdir.
- Kart ele geçirilirse ve ağ anahtarı flash'ta açıksa PIN koruması anlamsızlaşır (yukarıdaki "tek ortak ağ anahtarı" sınırı).
- Yardım mesajı kuyruğu dakikada 4 mesaj kabul eder; arka arkaya çok mesaj basılırsa sessiz alarm da reddedilebilir (ekranda durum 3).
- Zorlama PIN'i yalnız ekranı yanıltır; saldırgan kartı ağdan koparsa alarm gitmez (yol yoksa kuyrukta bekler, 3 dk sonra başarısız sayılır).
