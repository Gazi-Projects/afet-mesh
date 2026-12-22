"""scripts/dugum.py: kimlik, süzgeç maskesi ve derleme argümanları."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
import dugum  # noqa: E402


def test_mask():
    assert dugum.mask_of([3]) == 8
    assert dugum.mask_of([1, 2]) == 6  # README'deki örnek: -DHEAR_MASK=6


def test_chain():
    chain = [1, 3, 2]
    assert dugum.chain_hears(chain, 2) == [3]
    assert dugum.chain_hears(chain, 3) == [1, 2]
    assert dugum.chain_hears(chain, 1) == [3]
    with pytest.raises(ValueError):
        dugum.chain_hears(chain, 4)


def test_build_args():
    assert dugum.build_args(2) == ["loranode", "--lora", "-DNODE_ID=2"]
    a = dugum.build_args(2, sensor=True, hear=[3])
    assert "-DUSE_SENSORS" in a and "-DHEAR_MASK=8u" in a and "--gps" in a and "-DNODE_ID=2" in a


def test_rejects_bad_ids():
    for bad in (0, 1, 32, -3):
        with pytest.raises(ValueError):
            dugum.build_args(bad)
    with pytest.raises(ValueError):
        dugum.parse_ids("2,x")
    with pytest.raises(ValueError):
        dugum.parse_ids("2,40")


def test_options():
    sensor, hear, sn, log, chain, period = dugum.parse_options(["--sensor", "--sn", "ABC", "--zincir", "1,3,2", "--log"])
    assert (sensor, hear, sn, log, chain, period) == (True, None, "ABC", True, [1, 3, 2], None)
    with pytest.raises(ValueError):
        dugum.parse_options(["--duyar", "1", "--zincir", "1,2"])


def test_period():
    assert "-DDATA_PERIOD_MS=15000u" in dugum.build_args(2, period_s=15)
    with pytest.raises(ValueError):
        dugum.build_args(2, period_s=10)
    assert dugum.parse_options(["--periyot", "20"])[5] == 20
