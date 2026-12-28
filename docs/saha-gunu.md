# Saha günü: kim ne yapar, sonuçlar nasıl kaydedilir

Bu sayfa [saha-testi.md](saha-testi.md) içindeki deneyleri iki kişiye böler ve günü sırayla anlatır. Deneylerin ayrıntılı prosedürü orada, donanım bağlantıları [kurulum/baglantilar.md](kurulum/baglantilar.md) içinde.

## Roller

| | **Melih: gateway sorumlusu** (sabit noktada) | **Ayşe: düğüm sorumlusu** (sahada hareketli) |
|---|---|---|
| Ekipman | Pi + Ra-02 + anten, Pi güç bankası, laptop | Düğüm 2, 3, 4 (pilleri dolu), telefon, yedek kablo ve pil, ikinci laptop (varsa) |
| Görev | Gateway'i çalıştırmak, paneli izlemek, **saha defterine kayıt**, verileri indirip analiz etmek, yazılım sorunları | Düğümleri yerleştirip taşımak, mesafe ve konum ölçmek, röleyi kesip takmak, portal testi, **donanım sorunları** |
| Sorumlu olduğu kayıt | Pi'deki `saha.db` ve `saha.csv` (otomatik), `/saha` sayfası | Telefonda durak saatleri, mesafe ve konum, fotoğraflar |

**İletişim:** Saha boyunca telefonla konuşun (hoparlör açık, ya da WhatsApp sesli mesaj). Her olayı aynı kalıpla söyleyin:

> "**Düğüm 2, 200 metre durağı, şimdi.** Görüş açık, anten dik."

Melih bunu duyduğu anda `/saha` sayfasına yazar. Saat Pi'nin saatiyle kaydedilir; bu yüzden **"şimdi" dendiği an** basılması önemli.

## 1. Bir gün önce (masada)

### Ayşe
1. **Pilleri şarj edin.** Her 18650'yi koruma devreli yatakta şarj edin, yatak çıkışının 5 V olduğunu görün.
2. **Düğümleri 15 sn rapor aralığıyla yeniden yükleyin.** Şu anki yazılımda aralık 30 sn; saha testi 15 sn ister. Kartları bilgisayara takıp:
   ```
   python scripts/dugum.py yukle 2 --sn 0665FF353055423143243611 --sensor --esp --periyot 15
   python scripts/dugum.py yukle 3 --sn 066EFF495170535067233256 --sensor --periyot 15
   python scripts/dugum.py yukle 4 --sn 066BFF484978525067252553 --tussuz --periyot 15
   ```
3. **Her düğümün logunu okuyun.** Yükledikten 1-2 dk sonra:
   ```
   python scripts/flash.py dugum-2 --sn 0665FF353055423143243611 --log-only --sifirlama-yok
   ```
   Beklenen: `yol kuruldu`, `ACK alındı`, hiç `modül arızası` yok. Arıza varsa o düğümün Ra-02 kablolarını sahaya çıkmadan düzeltin.
4. **Kartlara düğüm numarası etiketi yapıştırın** (2, 3, 4).
5. **NodeMCU'ya yeni portal sayfasını yükleyin** (Arduino IDE, [kurulum/esp8266-kurulum.md](kurulum/esp8266-kurulum.md)). Telefonda "Afet-Mesh" ağına bağlanıp sayfanın açıldığını görün.
6. **Malzemeyi toplayın** ([saha-testi.md](saha-testi.md) bölüm 3). Yanınıza ayrıca yedek jumper kablo, mini-USB kablo ve [kurulum/baglantilar.md](kurulum/baglantilar.md) (telefonda açık) alın.

### Melih
1. Pi'de son kodu çekin ve servisleri yeniden başlatın:
   ```
   cd ~/afet-mesh && git pull
   sudo cp gateway/deploy/afet-*.service /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl restart afet-dashboard
   ```
2. `.env` içinde `MESH_AES_KEY` (düğümlerle aynı anahtar) ve `AFET_PANEL_PAROLA` olsun.
3. Pi Wi-Fi erişim noktası (**"AfetMesh"**, parolalı) açılıyor mu, telefondan `http://10.42.0.1:8000` ve `http://10.42.0.1:8000/saha` açılıyor mu bakın.
4. Testleri çalıştırın: `python -m pytest sim/tests gateway/tests firmware/tests -q`.
5. Ayşe'nin düğümleriyle 10 dakikalık masa denemesi: panelde 3 düğüm de "Bağlı" görünmeli ([saha-testi.md](saha-testi.md) bölüm 4.6).

## 2. Sahada kurulum (ikiniz birlikte, ~20 dk)

| Sıra | Melih | Ayşe |
|---|---|---|
| 1 | Gateway'i yüksek, açık bir yere koyar (anten dik, metal ve duvardan uzak) | Gateway noktasının konumunu telefondan alır (enlem, boylam, 6 hane) ve Melih'e verir |
| 2 | Pi saatini ayarlar: `sudo date -s "YYYY-MM-DD HH:MM:SS"` (telefon saatiyle aynı) | Telefonun saatinin otomatik olduğunu kontrol eder |
| 3 | Servisi durdurur, gateway'i **saha veritabanıyla** başlatır (aşağıda) | Düğümleri gateway'in yanında açar (anten takılı!) |
| 4 | Panelde düğüm 2, 3, 4'ün "Bağlı" olduğunu görür ve söyler | 2 dk bekler, üçü de bağlanmadan uzaklaşmaz |
| 5 | `/saha` sayfasında Pi saati ile telefon saati farkına bakar (5 sn'den azsa iyi) | — |

Gateway'i başlatma (Pi terminali):
```
sudo systemctl stop afet-gateway
cd ~/afet-mesh && source venv/bin/activate
python -u -m gateway.radio.run --db saha.db --origin <enlem>,<boylam> --kayit saha.csv
```
Her ayrı test günü için yeni ad verin (`saha2.db`, `saha2.csv`). Masa denemesinin verisi saha verisine karışmasın.

## 3. Deneyler (sırayla)

### A. Menzil: ~45 dk, düğüm 2 (GPS'li)
| Melih | Ayşe |
|---|---|
| Panelde düğüm 2'nin son haberini ve RSSI'ı izler | Düğüm 2'yi aynı yükseklikte, gövdeden uzak tutarak düz bir hatta yürür |
| Ayşe "Düğüm 2, X metre durağı, şimdi" dediğinde `/saha`'da **Durak** seçer, düğüm 2 ve mesafeyi yazıp Kaydet'e basar | Her durakta (100, 200, 300 m…) durur, söyler, **2 dakika** bekler |
| 2 durak üst üste rapor gelmezse Ayşe'ye söyler | Rapor gelmiyorsa 3 dk daha bekler, sonra geri dönerek sınırı daraltır |
| Görüş hattını ve havayı **Not** olarak yazar | Her durakta telefon haritasından konumu ve görüş durumunu (açık / ağaç / bina) not eder, bir fotoğraf çeker |

Dönüşte aynı hattı ters yönde tekrar edin.

### B. Röle ve kendini onarma: ~40 dk, 3 tekrar
Yerleşim: **gateway ← düğüm 4 (röle) ← düğüm 3 (uzak)**. Düğüm 3'ü gateway'i doğrudan duyamayacağı bir yere koyun (bina arkası, uzak köşe).

| Melih | Ayşe |
|---|---|
| Panelde ya da gateway çıktısında düğüm 3'ün **düğüm 4 üzerinden** geldiğini doğrular ve söyler | Düğüm 3 ve 4'ü yerleştirir |
| Ayşe "röle kesildi, şimdi" dediğinde `/saha`'da **Röle kesildi**, düğüm **4** | Düğüm 4'ün pilini çıkarır, söyler |
| — | 2 dk bekler |
| Ayşe "röle takıldı, şimdi" dediğinde **Röle geri takıldı**, düğüm **4** | Pili geri takar, söyler |
| Düğüm 3'ün ilk yeni raporunun saatini söyler | — |

En az 3 kez tekrar edin. İyileşme sürelerini `saha_analiz.py` kendisi hesaplar.

### C. Yardım mesajı (portal) uçtan uca: ~15 dk, düğüm 2
| Melih | Ayşe |
|---|---|
| Paneli açık tutar | Düğüm 2 ve NodeMCU'yu açar (NodeMCU kendi güç bankasından), telefonla **"Afet-Mesh"** ağına bağlanır |
| "Yardım çağrıları" bölümünde mesajın göründüğü saati söyler | Bir mesaj gönderir (örn. "Enkaz altındayım", 3 kişi, "test 1"), gönderme saatini ve sayfadaki "ekibe ulaştı" saatini not eder |
| Her mesaj için **Not** yazar: "portal testi N, gönderim hh:mm:ss" | 3 farklı mesajla, en az 30 sn arayla tekrarlar (ESP aynı telefondan 30 sn'de bir mesaj kabul eder) |

### D. Pil süresi: günün sonunda başlatılır
| Melih | Ayşe |
|---|---|
| `/saha`'da **Düğüm açıldı**, düğüm 3 | Dolu pille düğüm 3'ü gateway menzilinde sabit bir yere koyar |
| Gateway çalışmaya devam eder; ertesi gün paneldeki "son haber" saatine bakar | — |

## 4. Sonuçları kaydetme

Kayıt üç katmanlıdır. Biri bozulsa diğerleri kalır.

| Katman | Ne kaydeder | Kim | Nerede |
|---|---|---|---|
| **1. Otomatik** | Gateway'in aldığı her paket: saat, düğüm, RSSI, SNR, son sekme (kareyi gateway'e kimin ilettiği), konum, güç | Gateway kendisi | Pi: `~/afet-mesh/saha.db` (mesajlarda `last_hop` sütunu), `saha.csv` |
| **2. Saha defteri** | Duraklar ve mesafeleri, röle kesme/takma anları, notlar | Melih (`/saha` sayfası) | Aynı `saha.db` içinde (`field_notes`) |
| **3. Yedek** | Durak saatleri, telefon konumu, görüş hattı, fotoğraflar | Ayşe (telefon) | Telefonda not ve fotoğraf; günün sonunda ortak klasöre |

Ayşe'nin yedek notu için kalıp (telefonda not uygulaması):
```
14:05  A  düğüm 2  200 m  39.94xxxx, 32.82xxxx  açık, anten dik
14:31  B  röle 4 kesildi
14:33  B  röle 4 takıldı   düğüm 3 ilk rapor 14:33:41
```

### Test bittikten sonra (Melih)
1. Gateway'i `Ctrl+C` ile durdurun (veritabanı düzgün kapanır), servisi geri açın: `sudo systemctl start afet-gateway`.
2. Verileri bilgisayara alın (bilgisayarda PowerShell):
   ```
   scp pi@<adres>:~/afet-mesh/saha.db .
   scp pi@<adres>:~/afet-mesh/saha.csv .
   ```
   İkisini de ayrıca yedekleyin (harici disk ya da bulut).
3. Analiz:
   ```
   python scripts/saha_analiz.py saha.db --kaydet saha1
   ```
   Çıktılar: `docs/olcumler/veri/saha1.csv` ve `docs/olcumler/grafikler/sekil-saha1.png`. Konsolda mesafeye göre RSSI, teslim oranı, her düğümün hangi yoldan (doğrudan ya da hangi röle üzerinden) geldiği ve yolun ne zaman değiştiği, iyileşme süreleri ve saha defteri özeti görünür.
4. CSV'yi ve grafiği commit edin. **`saha.db`'yi commit etmeyin** (içinde güvenlik sayaçları var).

### Test bittikten sonra (Ayşe)
1. Fotoğrafları ve telefon notunu ortak klasöre koyun.
2. Notlarınızı analiz çıktısındaki duraklarla karşılaştırın; eksik ya da yanlış kaydedilen durak varsa Melih'e söyleyin.
3. Donanımda yaşanan sorunları (hangi düğüm, ne oldu, nasıl çözüldü) [kurulum/baglantilar.md](kurulum/baglantilar.md) içindeki tabloya ekleyin.

## 5. Sahada bir şey ters giderse
- **Düğüm panelde "Haber yok":** Ayşe düğümün LED'lerine bakar ([kurulum/baglantilar.md](kurulum/baglantilar.md)). Kırmızı yanıyorsa Ra-02 kablosu sorunludur. Laptop varsa kartı USB'ye takıp logu okur:
  `python scripts/flash.py dugum-2 --sn <SN> --log-only --sifirlama-yok`. Bu komut kartı sıfırlamaz, düğüm çalışmaya devam eder.
- **Panelde hiç mesaj yok ("Gateway'e mesaj gelmiyor"):** Melih gateway çıktısına bakar; Pi'nin Ra-02 kabloları ve anteni kontrol edilir.
- **Panelde "Bağlantı yok":** Telefon ya da laptop Pi'nin ağından düşmüştür. Gateway kayda devam eder, veri kaybolmaz. Yeniden bağlanın.
- **Pi saati kaydı:** Pi yeniden başlarsa saat geri gidebilir; `sudo date -s ...` ile tekrar ayarlayıp `/saha`'ya "Pi saati düzeltildi" notu yazın.
