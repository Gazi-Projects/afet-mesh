# Çevrimdışı harita

Panelin "Gerçek harita" sekmesi, Pi'deki `gateway/dashboard/harita.pmtiles` dosyasını kullanır (OpenStreetMap verisinden üretilmiş vektör harita). Dosya varsa internet gerekmez; yoksa panel çevrimiçi OpenStreetMap karolarına düşer. Telefonlara bir şey indirmek gerekmez: telefon Pi'nin ağına bağlanıp paneli açar, harita Pi'den gelir.

**Neden karo indirmiyoruz:** OpenStreetMap'in karo sunucusu (`tile.openstreetmap.org`) çevrimdışı kullanım için önceden toplu indirmeyi yasaklar ([kullanım politikası](https://operations.osmfoundation.org/policies/tiles/)). Harita *verisi* ise ODbL lisansıyla, kaynak gösterilerek serbesttir. Bu yüzden Protomaps'in günlük harita dosyasından yalnızca çalışma bölgemizi çıkarıyoruz.

## Hazırlama (internet olan bilgisayarda, bir kez)
1. `pmtiles` aracını indirin: https://github.com/protomaps/go-pmtiles/releases (Windows için `pmtiles.exe`; proje köküne koyun).
2. Bölgeyi çıkarın (merkez = gateway konumu; yarıçap km):
   ```
   python scripts/harita_hazirla.py --merkez 39.941412,32.819367 --yaricap-km 2
   ```
   Çıktı: `gateway/dashboard/harita.pmtiles` (birkaç MB; repoya girmez). En çok 2500 km² alana izin verilir.
3. Pi'ye kopyalayın (Windows PowerShell): `scp gateway/dashboard/harita.pmtiles pi@<adres>:~/afet-mesh/gateway/dashboard/`
4. Paneli yenileyin; harita sekmesinin sağ altında "OpenStreetMap, Protomaps" yazar.

## Sınırlar
- Protomaps haritası en çok 15. yakınlaştırma düzeyine kadar ayrıntılıdır; 16-19 aynı veriyi büyütür. Sokak ve bina düzeyi için yeterlidir, tek tek bina kapısı için değil.
- Harita yalnızca hazırladığınız bölgeyi kapsar. Bölge dışına çıkınca altlık boş görünür; düğüm işaretleri yine görünür.
- Etiketler sistem yazı tipiyle çizilir; telefonda ve bilgisayarda biraz farklı görünebilir.
- Yayınlarda ve raporda atıf: "© OpenStreetMap katılımcıları, Protomaps".
