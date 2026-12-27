# Play Store: mağaza metinleri ve form cevapları

Bu sayfadaki metinler Play Console'a kopyalanmak için hazırlandı. `[...]` ile işaretli yerler doldurulmalı.

## Dosyalar

| Ne | Nerede |
|---|---|
| Yüklenecek paket (AAB) | `android/app/build/outputs/bundle/release/app-release.aab` (`./gradlew bundleRelease` ile üretilir) |
| Uygulama simgesi 512×512 | `android/play/simge-512.png` |
| Öne çıkan görsel 1024×500 | `android/play/one-cikan-1024x500.png` |
| Ekran görüntüleri | Masaüstü → `AfetMesh-ekran-goruntuleri` (1080×2400, en az 2 tane) |
| Gizlilik politikası | `android/play/gizlilik-politikasi.html` (bir adrese yüklenip linki verilmeli) |

Her yeni sürümde `android/app/build.gradle.kts` içindeki `versionCode` bir artırılmalı.

## Ana mağaza girişi

**Uygulama adı** (en çok 30 karakter):
```
Afet Mesh: İnternetsiz Yardım
```

**Kısa açıklama** (en çok 80 karakter):
```
Şebeke ve internet yokken telsiz ağıyla kurtarma ekibine yardım çağrısı gönderin.
```

**Uzun açıklama** (en çok 4000 karakter):
```
Afet Mesh, deprem gibi afetlerden sonra cep şebekesi ve internet çökmüşken yardım çağrısı göndermeniz için yapıldı. Uygulamayı afetten ÖNCE indirin; afet anında indirmek mümkün olmayabilir.

NASIL ÇALIŞIR?
Afet bölgesine kurulan Afet-Mesh düğümleri "Afet-Mesh" adlı bir Wi-Fi ağı yayar. Telefonunuz bu ağı görünce mesajınızı düğüme iletir. Düğümler mesajı LoRa telsiz ağıyla, birbirine aktararak kurtarma ekibinin ağ geçidine ulaştırır. Bu sırada internete ya da şebekeye ihtiyaç yoktur.

ÖZELLİKLER
• Tek dokunuşla durum bildirimi: Enkaz altındayım, Yaralı var, Yardım lazım, Su / yiyecek lazım, Güvendeyim, Diğer
• Kişi sayısı ve kısa not (ör. "3. kat, kalp hastası")
• Telefonunuzun GPS konumu mesaja kendiliğinden eklenir
• Yakında düğüm yoksa mesaj telefonda bekler; ağ görünür görünmez kendiliğinden gider, ekran kapalıyken ve telefon yeniden başlasa bile
• Mesajınızın düğüme ve telsiz ağına iletilip iletilmediğini görürsünüz, iletilince bildirim gelir
• Bilgilerinizi afetten önce doldurun; afet anında yazmakla vakit kaybetmeyin
• İnternetsiz afet rehberi: deprem anında, enkaz altında, deprem sonrası ve afete hazırlık

GİZLİLİK
Hesap gerekmez, reklam yoktur, uygulama internete bağlanmaz. Bilgileriniz yalnızca telefonunuzda durur ve yalnızca siz mesaj gönderdiğinizde Afet-Mesh düğümüne iletilir. Bilgiler bulut yedeğine alınmaz.

ÖNEMLİ
Afet Mesh bir öğrenci projesidir ve yalnızca Afet-Mesh düğümlerinin kurulu olduğu yerlerde çalışır. 112 Acil Çağrı'nın yerini tutmaz: telefonunuz çekiyorsa 112'yi de arayın.
```

**Kategori:** Araçlar
**Etiketler:** Acil durum, Güvenlik
**İletişim e-postası:** akdogan2004@gmail.com
**Gizlilik politikası URL'si:** [GİZLİLİK SAYFASININ ADRESİ]

## Uygulama içeriği formları

**Reklamlar:** Uygulamada reklam yok.

**Uygulama erişimi:** Tüm işlevler kısıtlama olmadan kullanılabilir (giriş yok).
Not olarak eklenebilir: "Mesaj gönderme, yakında 'Afet-Mesh' Wi-Fi düğümü gerektirir. Düğüm yokken mesaj 'Bekliyor' durumunda kalır; bu beklenen davranıştır."

**Hedef kitle:** 18 ve üzeri. Çocuklara yönelik değil.

**İçerik derecelendirmesi:** Kategori "Yardımcı program / Araç". Şiddet, cinsellik, kumar vb. sorularının hepsine "Hayır". Kullanıcılar arası iletişim sorusu: kullanıcılar birbirine mesaj göndermiyor, mesaj yalnızca kurtarma ekibine gidiyor; "Hayır" denebilir. Konum paylaşımı sorusu varsa "Evet" (mesajla birlikte konum gönderiliyor).

**Haber uygulaması:** Hayır. **Sağlık uygulaması:** Hayır. **Devlet uygulaması:** Hayır (resmî kurum uygulaması değil).

### Veri güvenliği

| Soru | Cevap |
|---|---|
| Uygulama kullanıcı verisi topluyor ya da paylaşıyor mu? | Evet |
| Veriler aktarım sırasında şifreleniyor mu? | **Hayır** (Afet-Mesh Wi-Fi'ı şifresiz, telefon ile düğüm arası HTTP. Telsiz ağı şifreli ama form tüm yolu soruyor.) |
| Kullanıcı verilerin silinmesini isteyebilir mi? | Evet (uygulamada silme, ya da gizlilik sayfasındaki e-posta) |

Toplanan veri türleri:

| Veri türü | Toplanıyor | Paylaşılıyor | İsteğe bağlı mı | Amaç |
|---|---|---|---|---|
| Konum → Kesin konum | Evet | Hayır* | İsteğe bağlı (izin verilmezse mesaj konumsuz gider) | Uygulama işlevi |
| Mesajlar → Diğer uygulama içi mesajlar (kısa not, durum, kişi sayısı) | Evet | Hayır* | Zorunlu (mesajın kendisi) | Uygulama işlevi |

\* Mesaj, kullanıcının kendi başlattığı gönderimle kurtarma ekibine gider. Google'ın tanımında kullanıcının bilerek başlattığı aktarım "paylaşım" sayılmaz. Veriler geçici işlenmiyor (ağ geçidinde kayıt tutuluyor), o yüzden "geçici işleme" işaretlenmemeli.

### Ön plan servisi beyanı (Uygulama içeriği → Ön plan hizmetleri)

**Türler:** `connectedDevice` ve `location`

**Açıklama (connectedDevice):**
```
Kullanıcı yardım çağrısı gönderdiğinde ve yakında Afet-Mesh düğümü yoksa mesaj telefonda bekler. Servis, ekran kapalıyken de yakındaki "Afet-Mesh" Wi-Fi düğümünü (harici bir LoRa telsiz cihazı) arar, ona bağlanır, mesajı iletir ve ağa iletildi onayını bekler. Gönderilecek mesaj kalmayınca servis kendiliğinden kapanır. Servis çalışırken kalıcı bildirim görünür.
```

**Açıklama (location):**
```
Bekleyen yardım mesajı düğüme gönderilmeden hemen önce, kurtarma ekibinin kişiyi bulabilmesi için telefonun GPS konumu bir kez alınıp mesaja eklenir. Konum sürekli izlenmez ve arka plan konum izni istenmez; servis yalnızca kullanıcının kendi başlattığı gönderim sırasında çalışır.
```

**Kullanıcıya etkisi:** Görev ertelenirse ya da sistem durdurursa enkaz altındaki kişinin yardım çağrısı kurtarma ekibine ulaşmaz.

**Video:** Emülatörde kaydedilen kısa ekran videosu: durum seçimi → Gönder → "Bekliyor" mesajı ve bildirim çubuğundaki servis bildirimi. YouTube'a "liste dışı" yüklenip linki verilir.
