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
