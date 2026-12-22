"""Sahada ölçülen yol kaybını simülasyon parametreleriyle karşılaştırır ve menzil tahminini verir.

Kullanım (proje kökünden):
  python scripts/sim_kalibre.py                                  # simülasyondaki varsayılanlar
  python scripts/sim_kalibre.py --n 2.9 --pl0 31 --sens -123     # sahada uydurulan değerlerle
  python scripts/sim_kalibre.py --n 2.9 --pl0 31 --olculen-menzil 650
Değerler `python scripts/saha_analiz.py gateway.db` çıktısındaki "uydurulan yol kaybı üssü n" ve "1 m kaybı" satırından
alınır. Güç 10 dBm (yasal sınır). --sens hassasiyet eşiğidir (dBm); sahada son rapor gelen en zayıf RSSI buna yakındır.
Betik, sim/mesh_sim.py içindeki PATH_EXPONENT, PATH_LOSS_D0_DB ve SENSITIVITY_DBM sabitlerini güncelleme önerisi yazar;
sabitleri kendisi değiştirmez (simülasyon sonuçlarının hangi parametrelerle üretildiği belli kalsın)."""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))

from sim import mesh_sim  # noqa: E402


def predicted_range_m(n, pl0, sens, tx=None):
    """RSSI(d) = tx - pl0 - 10 n log10(d) >= sens olan en büyük d (metre)."""
    tx = mesh_sim.TX_POWER_DBM if tx is None else tx
    return 10 ** ((tx - pl0 - sens) / (10 * n))


def rssi_at(d, n, pl0, tx=None):
    tx = mesh_sim.TX_POWER_DBM if tx is None else tx
    return tx - pl0 - 10 * n * math.log10(d)


def compare(n, pl0, sens, measured_range=None):
    base = predicted_range_m(mesh_sim.PATH_EXPONENT, mesh_sim.PATH_LOSS_D0_DB, mesh_sim.SENSITIVITY_DBM)
    new = predicted_range_m(n, pl0, sens)
    lines = [f"simülasyon varsayılanı: n = {mesh_sim.PATH_EXPONENT}, 1 m kaybı = {mesh_sim.PATH_LOSS_D0_DB} dB, "
             f"hassasiyet = {mesh_sim.SENSITIVITY_DBM} dBm -> menzil ≈ {base:.0f} m",
             f"verilen değerler:       n = {n}, 1 m kaybı = {pl0} dB, hassasiyet = {sens} dBm -> menzil ≈ {new:.0f} m"]
    for d in (50, 100, 200, 500, 1000):
        lines.append(f"  {d:>4} m: simülasyon {rssi_at(d, mesh_sim.PATH_EXPONENT, mesh_sim.PATH_LOSS_D0_DB):6.1f} dBm, "
                     f"verilen {rssi_at(d, n, pl0):6.1f} dBm")
    if measured_range:
        lines.append(f"ölçülen menzil {measured_range:.0f} m: simülasyon hatası {100 * (base - measured_range) / measured_range:+.0f} %, "
                     f"kalibre model hatası {100 * (new - measured_range) / measured_range:+.0f} %")
    lines.append("Önerilen sabitler (sim/mesh_sim.py): "
                 f"PATH_EXPONENT = {n}, PATH_LOSS_D0_DB = {pl0}, SENSITIVITY_DBM = {sens}")
    return "\n".join(lines)


def main():
    argv = sys.argv[1:]

    def opt(name, default):
        return float(argv[argv.index(name) + 1]) if name in argv else default

    print(compare(opt("--n", mesh_sim.PATH_EXPONENT), opt("--pl0", mesh_sim.PATH_LOSS_D0_DB),
                  opt("--sens", mesh_sim.SENSITIVITY_DBM), opt("--olculen-menzil", None)))


if __name__ == "__main__":
    main()
