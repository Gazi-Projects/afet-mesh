#ifndef AFET_FIELD_REPORT_H
#define AFET_FIELD_REPORT_H

#include <stddef.h>
#include <stdint.h>

/* Saha raporu (rapor türü 4): GPS konumu, hareketsizlik süresi ve güç ölçümü tek DATA yükünde.
 * Gateway'deki gateway/receiver/report.py ile aynı düzen (büyük uçlu, 24 bayt):
 *   tür(1)=4, x(2)=0, y(2)=0, pil%(1)=255 (bilinmiyor), kod(1),
 *   enlem(4, mikroderece), boylam(4), uydu(1), hdop*10(1), hareketsiz_sn(2), bus_mV(2), akım_mA(2), bayraklar(1)
 * Bayraklar: bit0 = GPS fix var, bit1 = IMU çalışıyor, bit2 = INA219 çalışıyor, bit3 = IMU kalibre,
 * bit4 = gecikmeli (kuyruktan). */

#define AFET_FIELD_KIND 4
#define AFET_FIELD_BYTES 24
#define AFET_FIELD_FLAG_GPS 0x01
#define AFET_FIELD_FLAG_IMU 0x02
#define AFET_FIELD_FLAG_INA 0x04
#define AFET_FIELD_FLAG_CAL 0x08 /* IMU kalibrasyonu oturdu (jiroskop ofseti çıkarılıyor) */
#define AFET_FIELD_FLAG_QUEUED 0x10 /* rapor yol yokken kuyruğa alındı: konum ile alınış anı farklı olabilir */

typedef struct {
    uint8_t code;      /* rapor sayacı (alt 8 bit) */
    uint8_t flags;
    int32_t lat_udeg;
    int32_t lon_udeg;
    uint8_t sats;
    uint16_t hdop_x10;
    uint16_t still_s;  /* son hareketten bu yana geçen saniye (en çok 65535) */
    uint16_t bus_mv;
    int16_t cur_ma;
} afet_field_t;

/* AFET_FIELD_BYTES bayt yazar ve uzunluğu döndürür. */
size_t afet_field_pack(const afet_field_t *f, uint8_t *out);

/* Hareketsizlik izleyici: IMU örneklerinden "son hareket ne zaman" bilgisini çıkarır.
 * Hareket = herhangi bir eksende önceki örneğe göre ivme farkı > 120 mg veya dönüş hızı > 30 derece/sn.
 * Fark kullanıldığı için kartın eğimi (yerçekimi dağılımı) ve jiroskop ofseti sorun olmaz. */
typedef struct {
    int16_t prev[3];
    uint8_t have_prev;
    uint32_t last_move_ms;
} afet_motion_t;

void afet_motion_init(afet_motion_t *m, uint32_t now_ms);
void afet_motion_update(afet_motion_t *m, const int16_t acc_mg[3], const int32_t gyro_mdps[3], uint32_t now_ms);
uint16_t afet_motion_still_s(const afet_motion_t *m, uint32_t now_ms);

#endif
