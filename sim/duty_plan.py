"""Yayılma faktörüne (SF) göre en kısa rapor ve HELLO periyodu: %1 yayın süresi (görev çevrimi) sınırını aşmamak için.

Bir düğümün kendi yayınları için bütçe: rapor döngüsü %0,75, HELLO %0,2 (toplam %0,95). Gönderilen ACK'ler ve başkasının
yolladığı karelerin iletilmesi (röle) bu bütçenin üstüne biner; düğümdeki jeton kovası uzun vadede %1'i yine de aşmaz,
yani sıkışırsa kare gecikir.
Rapor döngüsü: saha raporu (36 bayt) + komşu raporu (31 bayt) / 4 + sağlık raporu (43 bayt) / 8.
Kare uzunluğu = 8 bayt başlık + yük + 4 bayt etiket."""
import math

from sim.lora import airtime

REPORT_BUDGET = 0.0075
HELLO_BUDGET = 0.002
FIELD_FRAME, NEIGH_FRAME, HEALTH_FRAME, HELLO_FRAME = 36, 31, 43, 16
NEIGH_EVERY, HEALTH_EVERY = 4, 8


def _air(n, sf, bw):
    return airtime(n, sf, bw, 1, 8)


def min_report_period_s(sf, bw=125_000):
    cycle = _air(FIELD_FRAME, sf, bw) + _air(NEIGH_FRAME, sf, bw) / NEIGH_EVERY + _air(HEALTH_FRAME, sf, bw) / HEALTH_EVERY
    return cycle / REPORT_BUDGET


def min_hello_period_s(sf, bw=125_000):
    return _air(HELLO_FRAME, sf, bw) / HELLO_BUDGET


def default_report_period_s(sf, bw=125_000):
    """Yeterince uzun, yuvarlak saniye: SF7'de 30 sn (mevcut davranış), yüksek SF'de bütçeyi aşmayan en kısa."""
    return max(30, math.ceil(min_report_period_s(sf, bw)))


def default_hello_period_s(sf, bw=125_000):
    return max(30, math.ceil(min_hello_period_s(sf, bw)))
