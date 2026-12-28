"""Saha testi analizi: gateway.db'deki saha raporlarından mesafe, RSSI ve teslim oranı çıkarır.

Kullanım (proje kökünden):
  python scripts/saha_analiz.py gateway.db                       # özet yazdırır
  python scripts/saha_analiz.py gateway.db --kaydet saha1        # + docs/olcumler/veri/saha1.csv ve grafikler/sekil-saha1.png
  --aralik 100   mesafe kovası genişliği (metre, varsayılan 100)
  --dugum 2      yalnız bu düğümü al
  --bas "2026-12-19 10:00" --son "2026-12-19 12:30"   yalnız bu saat aralığı (gateway saati)

Saha defteri (/saha sayfası) kayıtları varsa duraklardaki RSSI ve röle kesme sonrası iyileşme süreleri de yazılır.

Mesafe: raporun GPS konumu ile gateway konumu (veritabanındaki origin; gateway --origin ile başlatılmışsa
o, yoksa ilk alınan konum) arasındaki büyük daire uzaklığı. Teslim oranı: düğümün rapor sayacındaki (kod, 0-255
döner) atlamalardan hesaplanır; atlanan raporlar, kendinden sonra alınan raporun mesafe kovasına yazılır.
Kuyruktan geç gelen (gecikmeli) raporlar analize katılmaz. Gateway açıldıktan sonra yeniden başlayan düğümün sayacı sıfırlanır: 40'tan büyük atlamalar "yeniden başlama"
sayılır ve kayıp hesabına katılmaz."""
import csv
import math
import os
import sqlite3
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RESTART_GAP = 40
# Simülasyon modeli (sim/): 10 dBm, 1 m'de 25,2 dB yol kaybı, üs 3,5
SIM_TX_DBM, SIM_PL0_DB, SIM_N = 10.0, 25.2, 3.5


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def load_samples(db_path, node=None, start=None, end=None):
    """Saha raporlarını okur. Dönüş: (örnekler, origin). Örnek: kaynak, zaman, mesafe (m), RSSI, kayıp (önceki atlanan rapor)."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    kv = {r["key"]: r["value"] for r in conn.execute("SELECT * FROM kv WHERE key IN ('origin_lat','origin_lon')")}
    if "origin_lat" not in kv:
        raise SystemExit("veritabanında gateway konumu yok (hiç GPS'li rapor alınmamış)")
    origin = (float(kv["origin_lat"]), float(kv["origin_lon"]))
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(messages)")}
    snr_col = "snr" if "snr" in cols else "NULL AS snr"  # SNR sütunu eski veritabanlarında yok
    sql = f"SELECT src, received_at, rssi, {snr_col}, code, lat, lon FROM messages WHERE kind=4 AND lat IS NOT NULL"
    if "delayed" in cols:
        sql += " AND (delayed IS NULL OR delayed=0)"  # kuyruktan gelen raporun konumu alındığı yerden farklı olabilir
    args = []
    if node is not None:
        sql += " AND src=?"
        args.append(node)
    if start is not None:
        sql += " AND received_at>=?"
        args.append(start)
    if end is not None:
        sql += " AND received_at<=?"
        args.append(end)
    rows = conn.execute(sql + " ORDER BY src, received_at", args).fetchall()
    conn.close()
    samples, prev = [], {}
    for r in rows:
        lost = 0
        if r["src"] in prev:
            gap = (r["code"] - prev[r["src"]]) % 256
            if 0 < gap <= RESTART_GAP:
                lost = gap - 1
        prev[r["src"]] = r["code"]
        samples.append({"src": r["src"], "t": r["received_at"], "dist": haversine_m(*origin, r["lat"], r["lon"]),
                        "rssi": r["rssi"], "snr": r["snr"], "lost": lost})
    return samples, origin


def buckets(samples, width=100):
    out = {}
    for s in samples:
        b = int(s["dist"] // width)
        row = out.setdefault(b, {"alt": b * width, "ust": (b + 1) * width, "alinan": 0, "kayip": 0, "rssi": [], "snr": []})
        row["alinan"] += 1
        row["kayip"] += s["lost"]
        if s["rssi"] is not None:
            row["rssi"].append(s["rssi"])
        if s.get("snr") is not None:
            row["snr"].append(s["snr"])
    res = []
    for b in sorted(out):
        r = out[b]
        n = r["alinan"] + r["kayip"]
        rs = r["rssi"]
        res.append({"alt_m": r["alt"], "ust_m": r["ust"], "alinan": r["alinan"], "kayip": r["kayip"],
                    "pdr": round(r["alinan"] / n, 3) if n else None,
                    "rssi_ort": round(sum(rs) / len(rs), 1) if rs else None,
                    "rssi_min": min(rs) if rs else None, "rssi_max": max(rs) if rs else None,
                    "snr_ort": round(sum(r["snr"]) / len(r["snr"]), 1) if r["snr"] else None})
    return res


def fit_path_loss(samples):
    """RSSI = a - 10 n log10(d) doğrusunu en küçük kareler ile uydurur. Dönüş: (n, pl0_db) veya None.
    pl0, TX gücü 10 dBm kabul edilerek 1 m'deki yol kaybıdır (anten kazançları dahil)."""
    pts = [(math.log10(max(s["dist"], 1.0)), s["rssi"]) for s in samples if s["rssi"] is not None]
    if len(pts) < 5:
        return None
    xs = [p[0] for p in pts]
    if max(xs) - min(xs) < 0.3:  # mesafe çeşitliliği yok (hepsi aynı yerde)
        return None
    mx, my = sum(xs) / len(xs), sum(p[1] for p in pts) / len(pts)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (p[1] - my) for x, p in zip(xs, pts)) / sxx
    a = my - slope * mx
    return -slope / 10.0, SIM_TX_DBM - a


def summary(samples, origin, width):
    lines = [f"gateway konumu: {origin[0]:.6f}, {origin[1]:.6f}", f"örnek: {len(samples)}"]
    if not samples:
        return "\n".join(lines)
    lines.append(f"en uzak alınan rapor: {max(s['dist'] for s in samples):.0f} m")
    lines.append("kova (m)      alınan kayıp   PDR   RSSI ort (min..maks)  SNR ort")
    for b in buckets(samples, width):
        lines.append(f"{b['alt_m']:>4}-{b['ust_m']:<4}   {b['alinan']:>5} {b['kayip']:>5}  "
                     f"{'-' if b['pdr'] is None else format(b['pdr'], '.2f'):>5}   {b['rssi_ort']} ({b['rssi_min']}..{b['rssi_max']})  {b['snr_ort']}")
    fit = fit_path_loss(samples)
    if fit:
        lines.append(f"uydurulan yol kaybı üssü n = {fit[0]:.2f} (simülasyon {SIM_N}), 1 m kaybı = {fit[1]:.1f} dB (simülasyon {SIM_PL0_DB})")
    else:
        lines.append("yol kaybı uydurması için yeterli örnek veya mesafe çeşitliliği yok")
    return "\n".join(lines)


def save(name, samples, width):
    veri = os.path.join(ROOT, "docs", "olcumler", "veri", name + ".csv")
    grafik = os.path.join(ROOT, "docs", "olcumler", "grafikler", f"sekil-{name}.png")
    rows = buckets(samples, width)
    with open(veri, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    pts = [s for s in samples if s["rssi"] is not None]
    a1.scatter([s["dist"] for s in pts], [s["rssi"] for s in pts], s=14, label="ölçüm")
    ds = [max(1.0, i) for i in range(1, int(max(s["dist"] for s in pts)) + 50, 5)]
    a1.plot(ds, [SIM_TX_DBM - SIM_PL0_DB - 10 * SIM_N * math.log10(d) for d in ds], "--", label="simülasyon modeli")
    fit = fit_path_loss(samples)
    if fit:
        a1.plot(ds, [SIM_TX_DBM - fit[1] - 10 * fit[0] * math.log10(d) for d in ds], label=f"uydurma (n={fit[0]:.2f})")
    a1.set_xlabel("gateway'e uzaklık (m)")
    a1.set_ylabel("RSSI (dBm)")
    a1.legend()
    a1.grid(alpha=0.3)
    a2.bar([(r["alt_m"] + r["ust_m"]) / 2 for r in rows], [r["pdr"] or 0 for r in rows], width=width * 0.8)
    a2.set_ylim(0, 1.05)
    a2.set_xlabel("gateway'e uzaklık (m)")
    a2.set_ylabel("rapor teslim oranı")
    a2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(grafik, dpi=150)
    plt.close(fig)
    return veri, grafik


def health_summary(db_path):
    """Her düğümün son sağlık raporundan: sekme teslim oranı, yeniden gönderim oranı, sekme gecikmesi (RTT).
    Sayaçlar açılıştan beri birikir (16 bit); açılış süresi küçüldüyse düğüm yeniden başlamıştır."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT h.* FROM health_samples h JOIN (SELECT src, MAX(id) AS m FROM health_samples "
                        "GROUP BY src) g ON h.id = g.m ORDER BY h.src").fetchall()
    conn.close()
    lines = []
    for r in rows:
        done = r["acked"] + r["drop_retry"]
        hop = f"{r['acked'] / done:.2f}" if done else "-"
        retx = f"{r['retx'] / r['tx']:.2f}" if r["tx"] else "-"
        lines.append(f"düğüm {r['src']}: sekme teslim {hop} (onay {r['acked']}, vazgeçilen {r['drop_retry']}), "
                     f"yeniden gönderim oranı {retx}, RTT ort {r['rtt_avg_ms']} ms maks {r['rtt_max_ms']} ms "
                     f"({r['rtt_samples']} örnek), CRC hatalı {r['rx_crc']}, süzülen {r['rx_filtered']}, "
                     f"modül arızası {r['faults']}, watchdog sıfırlaması {'evet' if r['wdt_reset'] else 'hayır'}, "
                     f"açılıştan beri {r['uptime_s']} sn")
    return "\n".join(lines)


def route_summary(db_path):
    """Her düğümün raporlarının gateway'e hangi son sekmeden geldiği ve yolun ne zaman değiştiği.
    Son sekme kaynakla aynıysa doğrudan, farklıysa o düğüm röle olmuştur. Eski veritabanında sütun yoktur."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    if "last_hop" not in {r["name"] for r in conn.execute("PRAGMA table_info(messages)")}:
        conn.close()
        return ""
    rows = conn.execute("SELECT src, received_at, last_hop FROM messages WHERE last_hop IS NOT NULL "
                        "AND (delayed IS NULL OR delayed=0) ORDER BY src, received_at, id").fetchall()
    conn.close()
    by_src = {}
    for r in rows:
        by_src.setdefault(r["src"], []).append(r)
    lines = []
    for src, rs in by_src.items():
        counts = {}
        for r in rs:
            counts[r["last_hop"]] = counts.get(r["last_hop"], 0) + 1
        sayim = ", ".join(f"{('doğrudan' if h == src else 'düğüm %d üzerinden' % h)}: {n}" for h, n in sorted(counts.items()))
        lines.append(f"düğüm {src}: {sayim}")
        prev = None
        for r in rs:
            if prev is not None and r["last_hop"] != prev["last_hop"]:
                a = "doğrudan" if prev["last_hop"] == src else f"düğüm {prev['last_hop']}"
                b = "doğrudan" if r["last_hop"] == src else f"düğüm {r['last_hop']}"
                lines.append(f"  {time.strftime('%H:%M:%S', time.localtime(r['received_at']))} yol değişti: {a} -> {b}")
            prev = r
    return "\n".join(lines)


def field_summary(db_path):
    """Saha defterinden (/saha sayfası): duraklardaki RSSI ve röle kesme/takma sonrası iyileşme süreleri.
    Durak: kayıttan 30 sn önce ile 90 sn sonra arasında o düğümden gelen raporların sayısı ve RSSI ortalaması.
    Röle deneyi: 'röle kesildi' kaydındaki düğüm rölenin numarasıdır. Kesmeden önceki 5 dk içinde rapor yollayan
    diğer düğümler uzak düğüm sayılır. Her biri için kesmeden sonra gelen ilk rapor ve 'röle geri takıldı' anından
    sonra gelen ilk rapor (iyileşme süresi) bulunur. Kuyruktan geç gelen raporlar da sayılır: yol geri geldiğini
    onlar gösterir."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    if not conn.execute("SELECT name FROM sqlite_master WHERE name='field_notes'").fetchone():
        conn.close()
        return ""
    notes = [dict(r) for r in conn.execute("SELECT * FROM field_notes ORDER BY ts, id")]

    def stamp(ts):
        return time.strftime("%H:%M:%S", time.localtime(ts))

    def msgs(where, args, delayed_ok=True):
        extra = "" if delayed_ok else " AND (delayed IS NULL OR delayed=0)"
        return [dict(r) for r in conn.execute(
            "SELECT src, received_at, rssi FROM messages WHERE kind IN (1,3,4)" + extra + " AND " + where +
            " ORDER BY received_at", args)]

    lines = []
    stops = [n for n in notes if n["kind"] == "durak" and n["node"] is not None]
    if stops:
        lines.append("duraklar (saha defteri):")
        for n in stops:
            m = msgs("src=? AND received_at BETWEEN ? AND ?", (n["node"], n["ts"] - 30, n["ts"] + 90), delayed_ok=False)
            rs = [x["rssi"] for x in m if x["rssi"] is not None]
            avg = f"{sum(rs) / len(rs):.1f} dBm" if rs else "-"
            lines.append(f"  {stamp(n['ts'])} düğüm {n['node']}, {n['dist_m']:.0f} m: {len(m)} rapor, RSSI ort {avg}"
                         + (f" ({n['note']})" if n["note"] else ""))
    cuts = [n for n in notes if n["kind"] == "role_kesildi"]
    backs = [n for n in notes if n["kind"] == "role_takildi"]
    if cuts:
        lines.append("röle kesme deneyleri (kesmeden önce 5 dk içinde rapor yollayan diğer düğümler izlenir):")
    for c in cuts:
        back = next((b for b in backs if b["node"] == c["node"] and b["ts"] > c["ts"]), None)
        far = sorted({m["src"] for m in msgs("received_at BETWEEN ? AND ?", (c["ts"] - 300, c["ts"])) if m["src"] != c["node"]})
        lines.append(f"  röle {c['node']} kesildi {stamp(c['ts'])}" + (f", geri takıldı {stamp(back['ts'])}" if back else ", geri takılma kaydı yok"))
        for f in far:
            after_cut = msgs("src=? AND received_at>?", (f, c["ts"]))
            first_cut = after_cut[0]["received_at"] - c["ts"] if after_cut else None
            txt = f"    düğüm {f}: kesmeden sonra ilk rapor " + (f"{first_cut:.0f} sn sonra" if first_cut is not None else "gelmedi")
            if back:
                after_back = [m for m in after_cut if m["received_at"] >= back["ts"]]
                if after_back:
                    txt += f"; geri takmadan sonra ilk rapor {after_back[0]['received_at'] - back['ts']:.0f} sn sonra (iyileşme süresi)"
                else:
                    txt += "; geri takmadan sonra rapor gelmedi"
            lines.append(txt)
    conn.close()
    return "\n".join(lines)


def parse_time(text):
    return time.mktime(time.strptime(text, "%Y-%m-%d %H:%M"))


def main():
    argv = sys.argv[1:]
    if not argv:
        sys.exit(__doc__)

    def opt(name, conv=str, default=None):
        return conv(argv[argv.index(name) + 1]) if name in argv else default

    width = opt("--aralik", int, 100)
    samples, origin = load_samples(argv[0], opt("--dugum", int), opt("--bas", parse_time), opt("--son", parse_time))
    print(summary(samples, origin, width))
    hs = health_summary(argv[0])
    if hs:
        print("--- düğüm sağlığı (son rapor) ---\n" + hs)
    rt = route_summary(argv[0])
    if rt:
        print("--- yol (son sekme) ---\n" + rt)
    fs = field_summary(argv[0])
    if fs:
        print("--- saha defteri ---\n" + fs)
    name = opt("--kaydet")
    if name and samples:
        veri, grafik = save(name, samples, width)
        print("yazıldı:", veri, "ve", grafik)


if __name__ == "__main__":
    main()
