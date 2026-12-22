"""scripts/tekrar_ozet.py ve scripts/sim_kalibre.py"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
import sim_kalibre  # noqa: E402
import tekrar_ozet  # noqa: E402


def test_summary_stats_and_t_interval():
    s = tekrar_ozet.summarize([32, 38, 35])
    assert s["n"] == 3 and s["ort"] == 35 and s["min"] == 32 and s["maks"] == 38
    assert s["std"] == pytest.approx(3.0)
    assert s["ga95"] == pytest.approx(4.303 * 3.0 / 3 ** 0.5, rel=1e-3)  # n = 3: t = 4,303


def test_single_sample_has_no_interval():
    s = tekrar_ozet.summarize([32])
    assert s["ga95"] is None and "tek örnekte" in tekrar_ozet.format_summary("x", s)


def test_reads_csv_with_comments_and_groups(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("# yorum satırı\nsf,iyilesme_s\n7,32\n7,38\n9,60\n9,70\n9,65\n", encoding="utf-8")
    groups = tekrar_ozet.read_column(str(p), "iyilesme_s", "sf")
    assert groups == {"7": [32.0, 38.0], "9": [60.0, 70.0, 65.0]}
    assert tekrar_ozet.read_column(str(p), "yok") == {}


def test_predicted_range_matches_rssi_model():
    d = sim_kalibre.predicted_range_m(3.5, 25.2, -125.0)
    assert sim_kalibre.rssi_at(d, 3.5, 25.2) == pytest.approx(-125.0, abs=0.01)
    assert 1000 < d < 1600  # README'deki ≈ 1,3 km tahmini
    assert sim_kalibre.predicted_range_m(2.5, 25.2, -125.0) > d  # daha düşük üs = daha uzun menzil


def test_compare_text_contains_error_against_measured_range():
    text = sim_kalibre.compare(2.9, 31.0, -123.0, measured_range=650)
    assert "ölçülen menzil 650 m" in text and "Önerilen sabitler" in text
