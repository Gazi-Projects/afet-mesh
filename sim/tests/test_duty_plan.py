"""SF'ye göre rapor ve HELLO periyodu: %1 yayın süresi sınırını aşmamalı."""
from sim import duty_plan
from sim.lora import airtime


def test_periods_grow_with_sf():
    prev = 0
    for sf in range(7, 13):
        p = duty_plan.min_report_period_s(sf)
        assert p > prev
        prev = p
    assert duty_plan.min_report_period_s(7) < 15  # SF7'de 15 sn periyot izinli (mevcut saha ayarı)
    assert duty_plan.default_report_period_s(7) == 30 and duty_plan.default_hello_period_s(7) == 30


def test_default_period_respects_duty_cycle():
    for sf in range(7, 13):
        t = duty_plan.default_report_period_s(sf)
        h = duty_plan.default_hello_period_s(sf)
        a = lambda n: airtime(n, sf, 125_000, 1, 8)
        report_share = (a(36) + a(31) / 4 + a(43) / 8) / t
        hello_share = a(16) / h
        assert report_share + hello_share < 0.01
