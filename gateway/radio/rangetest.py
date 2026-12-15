"""Menzil ölçümü: STM32'nin "AFET ping N" yayınlarını belirli süre dinler (YAYIN YAPMAZ) ve özet verir.

  venv/bin/python -m gateway.radio.rangetest --label 3m --seconds 60 [--out ölçüm.csv]

Karşı kartta apps/loraping çalışmalıdır. Paket alım oranı (PDR) ping sıra numaralarından bulunur:
beklenen = en büyük - en küçük sıra + 1. Çıktı bir CSV satırıdır (başlık ilk dosya yazımında eklenir).
"""
import argparse
import os
import statistics
import time

from gateway.radio.sx127x import SX127x

PREFIX = b"AFET ping "
HEADER = "etiket,alinan,beklenen,pdr,rssi_ort,rssi_min,rssi_max,snr_ort"


def summarize(label, samples):
    """samples: (sıra numarası, rssi, snr) listesi. Dönüş: CSV satırı (str)."""
    if not samples:
        return f"{label},0,0,0.00,,,,"
    seqs = {s[0] for s in samples}
    expected = max(seqs) - min(seqs) + 1
    rssis = [s[1] for s in samples]
    snrs = [s[2] for s in samples]
    pdr = len(seqs) / expected
    return (f"{label},{len(seqs)},{expected},{pdr:.2f},{statistics.mean(rssis):.1f},"
            f"{min(rssis):.0f},{max(rssis):.0f},{statistics.mean(snrs):.1f}")


def parse_ping(data):
    """b'AFET ping 12' -> 12, başka bir şeyse None."""
    if not data.startswith(PREFIX):
        return None
    tail = data[len(PREFIX):]
    return int(tail) if tail.isdigit() else None


def main():
    from gateway.radio.hw import open_spi, pi_reset, spi_xfer

    parser = argparse.ArgumentParser(description="LoRa RSSI/PDR ölçümü (yalnızca dinler)")
    parser.add_argument("--label", required=True, help="örn. 3m (mesafe) ya da bir konum adı")
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--out", help="CSV dosyası (satır eklenir)")
    args = parser.parse_args()

    spi = open_spi()
    radio = SX127x(spi_xfer(spi), pi_reset)
    radio.begin()
    radio.start_rx()
    samples = []
    end = time.monotonic() + args.seconds
    print(f"{args.label}: {args.seconds:.0f} sn dinleniyor...")
    try:
        while time.monotonic() < end:
            event = radio.poll()
            if event and event[0] == "rx":
                seq = parse_ping(event[1])
                if seq is not None:
                    samples.append((seq, event[2], event[3]))
                    print(f"  ping {seq}: RSSI {event[2]:.0f} dBm, SNR {event[3]:.1f} dB")
            time.sleep(0.005)
    except KeyboardInterrupt:
        pass
    finally:
        spi.close()
    row = summarize(args.label, samples)
    print(HEADER)
    print(row)
    if args.out:
        new = not os.path.exists(args.out)
        with open(args.out, "a", encoding="utf-8") as f:
            if new:
                f.write(HEADER + "\n")
            f.write(row + "\n")


if __name__ == "__main__":
    main()
