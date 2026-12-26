"""Çevrimdışı altlık harita hazırlar: seçilen bölgenin OpenStreetMap verisini tek dosyaya (PMTiles) çıkarır.

Neden bu yöntem: OpenStreetMap'in karo sunucusu önceden toplu indirmeyi (çevrimdışı kullanım için) yasaklar. Harita VERİSİ ise
(ODbL lisansı, kaynak göstermek şartıyla) serbesttir. Protomaps her gün dünya haritasını tek dosya olarak yayımlar;
`pmtiles extract` yalnızca seçilen bölgenin parçalarını indirir (birkaç MB).

Kullanım (internet olan bilgisayarda, proje kökünden):
  python scripts/harita_hazirla.py --merkez 39.941412,32.819367 --yaricap-km 2
  python scripts/harita_hazirla.py --bbox 32.80,39.92,32.84,39.96 --enuzak-yakinlik 15
Çıktı: gateway/dashboard/harita.pmtiles (repoya girmez). Pi'ye kopyalayın:
  scp gateway/dashboard/harita.pmtiles pi@<adres>:~/afet-mesh/gateway/dashboard/

Gerekli araç: `pmtiles` komutu (go-pmtiles). İndirme: https://github.com/protomaps/go-pmtiles/releases
(Windows için pmtiles.exe'yi PATH'te bir klasöre ya da proje köküne koyun.)
Protomaps haritasının en yüksek yakınlaştırması 15'tir; paneldeki 16-19 düzeyleri aynı veriyi büyütür (bulanıklaşmaz, çizgiler kalınlaşmaz)."""
import datetime
import math
import os
import shutil
import subprocess
import sys
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "gateway", "dashboard", "harita.pmtiles")
BUILD_URL = "https://build.protomaps.com/{}.pmtiles"
MAX_AREA_KM2 = 2500  # yanlışlıkla tüm ülkeyi indirmeyi önler


def bbox_from_center(lat, lon, radius_km):
    """Merkez ve yarıçaptan (km) dikdörtgen: (min_boylam, min_enlem, maks_boylam, maks_enlem)."""
    dlat = radius_km / 111.32
    dlon = radius_km / (111.32 * math.cos(math.radians(lat)))
    return (round(lon - dlon, 6), round(lat - dlat, 6), round(lon + dlon, 6), round(lat + dlat, 6))


def area_km2(bbox):
    w, s, e, n = bbox
    mid = math.radians((s + n) / 2)
    return (e - w) * 111.32 * math.cos(mid) * (n - s) * 111.32


def check_bbox(bbox):
    w, s, e, n = bbox
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError(f"geçersiz dikdörtgen (min_boylam,min_enlem,maks_boylam,maks_enlem): {bbox}")
    if area_km2(bbox) > MAX_AREA_KM2:
        raise ValueError(f"alan çok büyük ({area_km2(bbox):.0f} km², en çok {MAX_AREA_KM2}); yarıçapı küçültün")


def latest_build(days=14, opener=urllib.request.urlopen):
    """build.protomaps.com'daki en yeni günlük dosyanın adresi (bugünden geriye doğru HEAD ile denenir)."""
    today = datetime.date.today()
    for back in range(days):
        url = BUILD_URL.format((today - datetime.timedelta(days=back)).strftime("%Y%m%d"))
        try:
            # sunucu varsayılan Python istemcisini 403 ile reddeder; kendi adımızı bildiriyoruz
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "afet-mesh-harita/1.0"})
            with opener(req, timeout=20) as r:
                if r.status == 200:
                    return url
        except Exception:
            continue
    return None


def find_pmtiles():
    for cand in (shutil.which("pmtiles"), os.path.join(ROOT, "pmtiles.exe"), os.path.join(ROOT, "pmtiles")):
        if cand and os.path.isfile(cand):
            return cand
    return None


def main():
    argv = sys.argv[1:]

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default

    try:
        if "--bbox" in argv:
            bbox = tuple(float(v) for v in opt("--bbox").split(","))
            if len(bbox) != 4:
                raise ValueError("--bbox dört sayı ister")
        elif "--merkez" in argv:
            lat, lon = (float(v) for v in opt("--merkez").split(","))
            bbox = bbox_from_center(lat, lon, float(opt("--yaricap-km", "2")))
        else:
            sys.exit(__doc__)
        check_bbox(bbox)
    except ValueError as e:
        sys.exit("HATA: " + str(e))
    tool = find_pmtiles()
    if not tool:
        sys.exit("HATA: 'pmtiles' aracı bulunamadı. https://github.com/protomaps/go-pmtiles/releases adresinden indirip PATH'e ya da "
                 "proje köküne koyun.")
    url = opt("--kaynak") or latest_build()
    if not url:
        sys.exit("HATA: Protomaps günlük harita dosyası bulunamadı (internet var mı?). --kaynak <adres> ile elle verebilirsiniz.")
    out = opt("--cikti", OUT)
    maxz = opt("--enuzak-yakinlik", "15")
    print(f"kaynak: {url}\nbölge: {bbox} (~{area_km2(bbox):.1f} km²)\nçıktı: {out}")
    cmd = [tool, "extract", url, out, f"--bbox={','.join(str(v) for v in bbox)}", f"--maxzoom={maxz}"]
    if subprocess.run(cmd).returncode:
        sys.exit("HATA: pmtiles extract başarısız")
    print(f"hazır: {os.path.getsize(out) / 1e6:.1f} MB. Haritayı OpenStreetMap katılımcılarına ve Protomaps'e atıf ile kullanın.")


if __name__ == "__main__":
    main()
