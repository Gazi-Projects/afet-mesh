"""Tekrarlı ölçümlerin özeti: ortalama, standart sapma, en küçük/büyük ve %95 güven aralığı.

Kullanım (proje kökünden):
  python scripts/tekrar_ozet.py docs/olcumler/veri/lora_iyilesme.csv iyilesme_s
  python scripts/tekrar_ozet.py dosya.csv sutun_adi [--grup sutun]     # gruplara ayırarak (ör. SF'ye göre)
CSV'de '#' ile başlayan satırlar yorumdur. Güven aralığı t dağılımıyla hesaplanır (az örnekte normalden geniştir);
tek örnekte aralık verilmez. Rapora "ortalama ± aralık (n = ...)" biçiminde yazın; n küçükse bunu açıkça belirtin."""
import csv
import math
import statistics
import sys

# Çift yönlü %95 için t kritik değerleri (serbestlik derecesi 1-30); sonrası ~1,96
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120,
       2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def summarize(values):
    n = len(values)
    mean = statistics.fmean(values)
    out = {"n": n, "ort": mean, "min": min(values), "maks": max(values), "std": None, "ga95": None}
    if n >= 2:
        out["std"] = statistics.stdev(values)
        t = T95[n - 2] if n - 1 <= len(T95) else 1.96
        out["ga95"] = t * out["std"] / math.sqrt(n)
    return out


def read_column(path, column, group=None):
    with open(path, encoding="utf-8", newline="") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        groups = {}
        for row in rows:
            try:
                v = float(row[column])
            except (KeyError, ValueError):
                continue
            groups.setdefault(row[group] if group else "hepsi", []).append(v)
    return groups


def format_summary(name, s):
    if s["ga95"] is None:
        return f"{name}: {s['ort']:.2f} (n = {s['n']}; tek örnekte aralık verilemez)"
    return (f"{name}: {s['ort']:.2f} ± {s['ga95']:.2f} (%95 GA), std {s['std']:.2f}, "
            f"aralık {s['min']:.2f}-{s['maks']:.2f}, n = {s['n']}")


def main():
    argv = sys.argv[1:]
    if len(argv) < 2:
        sys.exit(__doc__)
    group = argv[argv.index("--grup") + 1] if "--grup" in argv else None
    groups = read_column(argv[0], argv[1], group)
    if not groups:
        sys.exit(f"'{argv[1]}' sütununda sayısal değer bulunamadı")
    for name, values in groups.items():
        print(format_summary(name, summarize(values)))
    if any(len(v) < 3 for v in groups.values()):
        print("UYARI: her koşul için en az 3 tekrar önerilir (yol haritası, adım 47)")


if __name__ == "__main__":
    main()
