import struct

# Uygulama yükü (DATA paketinin içi, şifreli gider): tür, x, y (metre, gateway'e göre), pil %, kod, serbest metin
REPORT_FORMAT = ">BhhBB"
REPORT_BYTES = struct.calcsize(REPORT_FORMAT)

KIND_STATUS = 1
KIND_SOS = 2
KIND_SENSOR = 3
KIND_FIELD = 4  # saha raporu: GPS konumu, hareketsizlik, güç (firmware/core/field_report.h ile aynı düzen)
KIND_NEIGH = 5  # komşu raporu: duyulan komşuların RSSI/SNR ortalaması (firmware/core/neigh_report.h)
KIND_HEALTH = 6  # sağlık raporu: sekme gecikmesi (RTT) ve kare sayaçları (firmware/core/health_report.h)
KIND_HELP = 7  # yardım mesajı: Wi-Fi portalından gelen durum, kişi sayısı, konum ve kısa metin (docs/mesaj-arayuzu.md)
KIND_NAMES = {KIND_STATUS: "durum", KIND_SOS: "SOS", KIND_SENSOR: "sensör", KIND_FIELD: "saha", KIND_NEIGH: "komşu",
              KIND_HEALTH: "sağlık", KIND_HELP: "yardım"}

# tür, durum kodu, kişi sayısı, bayraklar, enlem (mikroderece), boylam; ardından en çok 24 bayt UTF-8 metin
HELP_FORMAT = ">BBBBii"
HELP_BYTES = struct.calcsize(HELP_FORMAT)
HELP_FLAG_POS = 1  # konum var
HELP_FLAG_NODE_POS = 2  # konum telefondan değil, portalın bağlı olduğu düğümün GPS'inden (yaklaşık, Wi-Fi menzili kadar)
HELP_CODES = {1: "güvendeyim", 2: "yardım lazım", 3: "yaralı var", 4: "enkaz altındayım", 5: "su/yiyecek lazım", 6: "diğer"}
# Yalnızca düğümün kendi ekran/tuş arayüzünden gelir (PIN'li); portal ve web API'si bu kodları KABUL ETMEZ
DEVICE_HELP_CODES = {7: "sessiz alarm", 8: "check-in", 9: "check-in kaçırıldı"}
ALL_HELP_CODES = {**HELP_CODES, **DEVICE_HELP_CODES}
HEALTH_FORMAT = ">BBIHHHHHHHHHHHHB"
HEALTH_BYTES = struct.calcsize(HEALTH_FORMAT)
HEALTH_FIELDS = ("uptime_s", "rtt_last_ms", "rtt_avg_ms", "rtt_max_ms", "rtt_samples", "tx", "acked", "retx",
                 "drop_retry", "drop_no_route", "drop_security", "rx_crc", "rx_filtered", "faults")
NEIGH_ENTRY = ">BbbB"  # komşu kimliği, RSSI dBm, SNR*4, yaş sn
NEIGH_ENTRY_BYTES = struct.calcsize(NEIGH_ENTRY)
NEIGH_MAX = 4
SNR_UNKNOWN = -128

# tür, x, y, pil %, kod, enlem (mikroderece), boylam, uydu, hdop*10, hareketsiz sn, bus mV, akım mA, bayraklar
FIELD_FORMAT = ">BhhBBiiBBHHhB"
FIELD_BYTES = struct.calcsize(FIELD_FORMAT)
FLAG_GPS, FLAG_IMU, FLAG_INA, FLAG_CAL, FLAG_QUEUED = 1, 2, 4, 8, 16
BATTERY_UNKNOWN = 255
MAX_TEXT = 24


def encode_report(kind, x, y, battery, code=0, text=""):
    raw = text.encode("utf-8")[:MAX_TEXT]
    return struct.pack(REPORT_FORMAT, kind, x, y, battery, code) + raw


def encode_help_report(code, people=1, lat_udeg=None, lon_udeg=None, node_pos=False, text=""):
    """Yardım mesajını üretir (testler, sahte radyo ve portal prototipi için; gerçekte düğüm üretir)."""
    flags = 0
    if lat_udeg is not None:
        flags |= HELP_FLAG_POS | (HELP_FLAG_NODE_POS if node_pos else 0)
    raw = text.encode("utf-8")[:MAX_TEXT]
    return struct.pack(HELP_FORMAT, KIND_HELP, code, min(people, 255), flags, lat_udeg or 0, lon_udeg or 0) + raw


def _decode_help(payload):
    if len(payload) < HELP_BYTES:
        raise ValueError("yardım mesajı çok kısa")
    _, code, people, flags, lat, lon = struct.unpack(HELP_FORMAT, payload[:HELP_BYTES])
    if code not in ALL_HELP_CODES:
        raise ValueError(f"bilinmeyen yardım kodu {code}")
    has_pos = bool(flags & HELP_FLAG_POS)
    if has_pos and not (-90_000_000 <= lat <= 90_000_000 and -180_000_000 <= lon <= 180_000_000):
        raise ValueError("konum aralık dışı")
    return {"kind": KIND_HELP, "x": None, "y": None, "battery": None, "code": code, "people": people,
            "text": payload[HELP_BYTES:].decode("utf-8", errors="replace"),
            "lat": lat / 1e6 if has_pos else None, "lon": lon / 1e6 if has_pos else None,
            "node_pos": bool(flags & HELP_FLAG_NODE_POS), "sats": None, "hdop": None, "still_s": None,
            "bus_mv": None, "cur_ma": None, "flags": flags}


def encode_field_report(code, lat_udeg=None, lon_udeg=None, sats=0, hdop_x10=0, still_s=None, bus_mv=None, cur_ma=None):
    """Saha raporunu üretir (testler ve sahte radyo için; gerçekte düğüm üretir). None = o sensör yok."""
    flags = 0
    if lat_udeg is not None:
        flags |= FLAG_GPS
    if still_s is not None:
        flags |= FLAG_IMU
    if bus_mv is not None:
        flags |= FLAG_INA
    return struct.pack(FIELD_FORMAT, KIND_FIELD, 0, 0, BATTERY_UNKNOWN, code, lat_udeg or 0, lon_udeg or 0, sats,
                       hdop_x10, still_s or 0, bus_mv or 0, cur_ma or 0, flags)


def encode_neigh_report(code, links):
    """links: [(komşu, rssi_dbm, snr_db veya None, yaş_sn)]. Testler ve sahte radyo için; gerçekte düğüm üretir."""
    out = struct.pack(">BBB", KIND_NEIGH, code, len(links))
    for nbr, rssi, snr, age in links:
        out += struct.pack(NEIGH_ENTRY, nbr, rssi, SNR_UNKNOWN if snr is None else round(snr * 4), age)
    return out


def encode_health_report(code, **v):
    """Testler ve sahte radyo için; gerçekte düğüm üretir. Verilmeyen alan 0."""
    return struct.pack(HEALTH_FORMAT, KIND_HEALTH, code, *(v.get(f, 0) for f in HEALTH_FIELDS))


def _decode_health(payload):
    if len(payload) != HEALTH_BYTES:
        raise ValueError("sağlık raporu 31 bayt olmalı")
    vals = struct.unpack(HEALTH_FORMAT, payload)
    health = dict(zip(HEALTH_FIELDS, vals[2:]))
    # "faults" baytı: alt 7 bit radyo modülü arıza sayısı, bit 7 = son açılış watchdog sıfırlamasıyla başladı
    health["wdt_reset"] = health["faults"] >> 7
    health["faults"] &= 0x7F
    return {"kind": KIND_HEALTH, "x": None, "y": None, "battery": None, "code": vals[1], "text": "",
            "lat": None, "lon": None, "sats": None, "hdop": None, "still_s": None, "bus_mv": None, "cur_ma": None,
            "flags": 0, "health": health}


def _decode_neigh(payload):
    if len(payload) < 3:
        raise ValueError("komşu raporu çok kısa")
    code, count = payload[1], payload[2]
    if count > NEIGH_MAX or len(payload) != 3 + count * NEIGH_ENTRY_BYTES:
        raise ValueError("komşu raporu uzunluğu sayıyla uyuşmuyor")
    links = []
    for i in range(count):
        nbr, rssi, snr4, age = struct.unpack_from(NEIGH_ENTRY, payload, 3 + i * NEIGH_ENTRY_BYTES)
        if rssi > 0:
            raise ValueError("RSSI pozitif olamaz")
        links.append({"id": nbr, "rssi": rssi, "snr": None if snr4 == SNR_UNKNOWN else snr4 / 4.0, "age_s": age})
    return {"kind": KIND_NEIGH, "x": None, "y": None, "battery": None, "code": code, "text": "",
            "lat": None, "lon": None, "sats": None, "hdop": None, "still_s": None, "bus_mv": None, "cur_ma": None,
            "flags": 0, "links": links}


def _decode_field(payload):
    if len(payload) != FIELD_BYTES:
        raise ValueError("saha raporu 24 bayt olmalı")
    (_, _, _, battery, code, lat, lon, sats, hdop, still, bus_mv, cur_ma, flags) = struct.unpack(FIELD_FORMAT, payload)
    if flags & ~(FLAG_GPS | FLAG_IMU | FLAG_INA | FLAG_CAL | FLAG_QUEUED):
        raise ValueError("bilinmeyen bayrak")
    has_gps = bool(flags & FLAG_GPS)
    if has_gps and not (-90_000_000 <= lat <= 90_000_000 and -180_000_000 <= lon <= 180_000_000):
        raise ValueError("konum aralık dışı")
    return {"kind": KIND_FIELD, "x": None, "y": None, "battery": None if battery == BATTERY_UNKNOWN else battery,
            "code": code, "text": "",
            "lat": lat / 1e6 if has_gps else None, "lon": lon / 1e6 if has_gps else None,
            "sats": sats if has_gps else None, "hdop": hdop / 10 if has_gps else None,
            "still_s": still if flags & FLAG_IMU else None,
            "bus_mv": bus_mv if flags & FLAG_INA else None, "cur_ma": cur_ma if flags & FLAG_INA else None,
            "flags": flags, "delayed": 1 if flags & FLAG_QUEUED else 0}


def decode_report(payload):
    if payload and payload[0] == KIND_NEIGH:
        return _decode_neigh(payload)
    if payload and payload[0] == KIND_HEALTH:
        return _decode_health(payload)
    if payload and payload[0] == KIND_HELP:
        return _decode_help(payload)
    if len(payload) < REPORT_BYTES:
        raise ValueError("rapor çok kısa")
    if payload[0] == KIND_FIELD:
        return _decode_field(payload)
    kind, x, y, battery, code = struct.unpack(REPORT_FORMAT, payload[:REPORT_BYTES])
    if kind not in KIND_NAMES:
        raise ValueError(f"bilinmeyen rapor türü {kind}")
    if battery > 100:
        raise ValueError("pil yüzdesi 0-100 olmalı")
    return {"kind": kind, "x": x, "y": y, "battery": battery, "code": code,
            "text": payload[REPORT_BYTES:].decode("utf-8", errors="replace"),
            "lat": None, "lon": None, "sats": None, "hdop": None, "still_s": None, "bus_mv": None, "cur_ma": None,
            "flags": 0}
