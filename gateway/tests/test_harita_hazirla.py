import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
import harita_hazirla as hh  # noqa: E402


def test_merkezden_dikdortgen():
    w, s, e, n = hh.bbox_from_center(39.94, 32.82, 2.0)
    assert w < 32.82 < e and s < 39.94 < n
    assert abs((n - s) * 111.32 - 4.0) < 0.01          # kuzey-güney 4 km
    assert abs((e - w) * 111.32 * 0.7669 - 4.0) < 0.05  # doğu-batı da ~4 km (enlemde daralır)
    assert 15 < hh.area_km2((w, s, e, n)) < 17


def test_gecersiz_ve_cok_buyuk_alan():
    with pytest.raises(ValueError):
        hh.check_bbox((10, 5, 5, 6))
    with pytest.raises(ValueError):
        hh.check_bbox((32.0, 39.0, 34.0, 41.0))  # ~ 18000 km²
    hh.check_bbox(hh.bbox_from_center(39.94, 32.82, 5))


def test_son_derleme_bulma():
    class R:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    calls = []

    def opener(req, timeout):
        calls.append(req.full_url)
        if len(calls) < 3:
            raise OSError("404")
        return R()

    url = hh.latest_build(opener=opener)
    assert url == calls[2] and url.endswith(".pmtiles")
    assert hh.latest_build(days=2, opener=lambda r, timeout: (_ for _ in ()).throw(OSError())) is None
