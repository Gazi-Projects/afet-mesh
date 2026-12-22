#ifndef IMU_CALIB_H
#define IMU_CALIB_H

#include <stdint.h>

/* IMU kendiliğinden kalibrasyonu (MPU-6050 ucuz bir sensördür; ham veri ofsetli ve ölçekli gelir):
 *  - Jiroskop ofseti: kart hareketsizken gerçek dönüş hızı 0'dır, okunan değer ofsettir. Hareketsiz örneklerin
 *    kayan ortalaması ofset olarak tutulur ve çıkarılır. Ofset çıkarılmazsa ölü hesapta yön dakikada derecelerce kayar.
 *  - İvme ölçeği: hareketsizken ivme vektörünün büyüklüğü 1 g (1000 mg) olmalıdır; sapma tek bir ölçek çarpanıyla
 *    düzeltilir (eksen başına ofset için 6 konumlu kalibrasyon gerekir, burada yapılmaz).
 * Hareketsizlik bilgisini çağıran verir (hareket izleyiciden). Kart döndürülüyorsa (ofsetten 5 derece/sn fazla)
 * örnek kullanılmaz, ofset bozulmaz. Kalibrasyon her açılışta yeniden öğrenilir (birkaç saniye hareketsizlik). */

typedef struct {
    int32_t bias_mdps[3];
    uint16_t n;        /* ofsete giren örnek sayısı */
    uint8_t has_bias;  /* ofset yeterli örnekle oturdu mu */
    int32_t scale_q15; /* ivme çarpanı, 32768 = 1,0 */
} imucal_t;

#define IMUCAL_MIN_SAMPLES 8
#define IMUCAL_WINDOW 64
#define IMUCAL_FIRST_MAX_MDPS 25000 /* ilk ofsetin kabul sınırı (25 derece/sn): ucuz sensörlerde tipik ofset +-5-20 */
#define IMUCAL_ROTATING_MDPS 5000   /* ofsetten bu kadar sapma = dönüyor, örnek atılır */

void imucal_init(imucal_t *c);
void imucal_update(imucal_t *c, const int16_t acc_mg[3], const int32_t gyro_mdps[3], int still);
/* Ofset ve ölçek uygulanmış değerler. Kalibrasyon henüz oturmadıysa ilgili kısım ham geçer. */
void imucal_apply(const imucal_t *c, const int16_t acc_mg[3], const int32_t gyro_mdps[3], int16_t acc_out[3],
                  int32_t gyro_out[3]);

#endif
