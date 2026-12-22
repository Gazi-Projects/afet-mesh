#include "pin.h"

#include <string.h>

#include "aes128.h"

#define MAGIC 0x4E495041u /* "APIN" */
#define VERSION 1u
#define OFF_MAGIC 0
#define OFF_VERSION 4
#define OFF_FLAGS 5
#define OFF_FAILS 6
#define OFF_ROUNDS 8
#define OFF_SALT 12
#define OFF_MAIN 28
#define OFF_DURESS 44
#define OFF_CRC 60

static uint32_t crc32(const uint8_t *d, size_t n)
{
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) {
        c ^= d[i];
        for (int k = 0; k < 8; k++) {
            c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
        }
    }
    return ~c;
}

static void put32(uint8_t *o, uint32_t v)
{
    o[0] = (uint8_t)v;
    o[1] = (uint8_t)(v >> 8);
    o[2] = (uint8_t)(v >> 16);
    o[3] = (uint8_t)(v >> 24);
}

static uint32_t get32(const uint8_t *o)
{
    return (uint32_t)o[0] | ((uint32_t)o[1] << 8) | ((uint32_t)o[2] << 16) | ((uint32_t)o[3] << 24);
}

static int digits_ok(const char *s)
{
    size_t n = strlen(s);
    if (n < AFET_PIN_MIN || n > AFET_PIN_MAX) {
        return 0;
    }
    for (size_t i = 0; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') {
            return 0;
        }
    }
    return 1;
}

/* Davies-Meyer: anahtar = (PIN rakamları + uzunluk, sıfır dolgulu) XOR tuz; H' = E_K(H ^ tur) ^ (H ^ tur). */
void afet_pin_hash(const uint8_t salt[16], const char *digits, uint16_t rounds, uint8_t out[16])
{
    uint8_t key[16] = {0}, h[16] = {0}, x[16];
    size_t n = strlen(digits);
    memcpy(key, digits, n > 15 ? 15 : n);
    key[15] = (uint8_t)n;
    for (int i = 0; i < 16; i++) {
        key[i] ^= salt[i];
    }
    aes128_ctx ctx;
    aes128_init(&ctx, key);
    for (uint32_t r = 0; r < rounds; r++) {
        memcpy(x, h, 16);
        x[0] ^= (uint8_t)r;
        x[1] ^= (uint8_t)(r >> 8);
        aes128_encrypt_block(&ctx, x, h);
        for (int i = 0; i < 16; i++) {
            h[i] ^= x[i];
        }
    }
    memcpy(out, h, 16);
}

uint32_t afet_pin_lock_delay_ms(uint8_t fails)
{
    if (fails < AFET_PIN_FREE_TRIES) {
        return 0;
    }
    uint32_t shift = (uint32_t)(fails - AFET_PIN_FREE_TRIES);
    if (shift > 7) {
        shift = 7;
    }
    uint32_t d = AFET_PIN_LOCK_BASE_MS << shift;
    return d > AFET_PIN_LOCK_MAX_MS ? AFET_PIN_LOCK_MAX_MS : d;
}

static int ct_equal(const uint8_t *a, const uint8_t *b, size_t n)
{
    uint8_t d = 0;
    for (size_t i = 0; i < n; i++) {
        d |= (uint8_t)(a[i] ^ b[i]);
    }
    return d == 0;
}

static void persist(afet_pin_t *p)
{
    put32(p->rec + OFF_MAGIC, MAGIC);
    p->rec[OFF_VERSION] = VERSION;
    p->rec[OFF_FLAGS] = (uint8_t)((p->has_main ? 1 : 0) | (p->has_duress ? 2 : 0));
    p->rec[OFF_FAILS] = p->fails;
    p->rec[OFF_ROUNDS] = (uint8_t)p->rounds;
    p->rec[OFF_ROUNDS + 1] = (uint8_t)(p->rounds >> 8);
    put32(p->rec + OFF_CRC, crc32(p->rec, OFF_CRC));
    if (p->store.save) {
        p->store.save(p->store.ctx, p->rec);
    }
}

static void arm_lock(afet_pin_t *p, uint32_t now_ms)
{
    uint32_t d = afet_pin_lock_delay_ms(p->fails);
    p->locked = d != 0;
    p->lock_until_ms = now_ms + d;
}

void afet_pin_init(afet_pin_t *p, const afet_pin_store_t *store, uint32_t now_ms)
{
    memset(p, 0, sizeof(*p));
    p->store = *store;
    p->rounds = AFET_PIN_ROUNDS;
    uint8_t rec[AFET_PIN_REC_BYTES];
    if (store->load && store->load(store->ctx, rec) && get32(rec + OFF_MAGIC) == MAGIC && rec[OFF_VERSION] == VERSION &&
        get32(rec + OFF_CRC) == crc32(rec, OFF_CRC)) {
        memcpy(p->rec, rec, sizeof(rec));
        p->has_main = rec[OFF_FLAGS] & 1;
        p->has_duress = (rec[OFF_FLAGS] >> 1) & 1;
        p->fails = rec[OFF_FAILS];
        p->rounds = (uint16_t)(rec[OFF_ROUNDS] | (rec[OFF_ROUNDS + 1] << 8));
        arm_lock(p, now_ms); /* açılışta bekleme baştan başlar: gücü kesmek süreyi kısaltmaz */
    }
}

int afet_pin_is_set(const afet_pin_t *p)
{
    return p->has_main && p->has_duress;
}

afet_pin_result_t afet_pin_set(afet_pin_t *p, const char *pin, const char *duress, const uint8_t salt[16], uint32_t now_ms)
{
    (void)now_ms;
    if (afet_pin_is_set(p)) {
        return AFET_PIN_BAD_FORMAT; /* değiştirmek için önce kayıt silinmeli (kilit açıkken arayüz bunu ayrıca ister) */
    }
    if (!digits_ok(pin) || !digits_ok(duress) || strcmp(pin, duress) == 0) {
        return AFET_PIN_BAD_FORMAT;
    }
    memcpy(p->rec + OFF_SALT, salt, 16);
    afet_pin_hash(salt, pin, p->rounds, p->rec + OFF_MAIN);
    afet_pin_hash(salt, duress, p->rounds, p->rec + OFF_DURESS);
    p->has_main = p->has_duress = 1;
    p->fails = 0;
    p->locked = 0;
    persist(p);
    return AFET_PIN_OK;
}

uint32_t afet_pin_lock_remaining_ms(const afet_pin_t *p, uint32_t now_ms)
{
    if (!p->locked) {
        return 0;
    }
    int32_t left = (int32_t)(p->lock_until_ms - now_ms);
    return left > 0 ? (uint32_t)left : 0;
}

afet_pin_result_t afet_pin_check(afet_pin_t *p, const char *digits, uint32_t now_ms)
{
    if (!afet_pin_is_set(p)) {
        return AFET_PIN_NOT_SET;
    }
    if (afet_pin_lock_remaining_ms(p, now_ms) > 0) {
        return AFET_PIN_LOCKED;
    }
    p->locked = 0;
    if (!digits_ok(digits)) {
        return AFET_PIN_BAD_FORMAT; /* biçim hatası deneme sayılmaz (tuş takımı hatası olabilir) */
    }
    /* Önce deneme sayısını kalıcı yap, sonra doğrula */
    if (p->fails < 255) {
        p->fails++;
    }
    persist(p);
    uint8_t h[16];
    afet_pin_hash(p->rec + OFF_SALT, digits, p->rounds, h);
    int is_main = ct_equal(h, p->rec + OFF_MAIN, 16);
    int is_duress = ct_equal(h, p->rec + OFF_DURESS, 16);
    if (is_main || is_duress) {
        p->fails = 0;
        persist(p);
        return is_duress ? AFET_PIN_OK_DURESS : AFET_PIN_OK;
    }
    arm_lock(p, now_ms);
    return AFET_PIN_WRONG;
}

uint8_t afet_pin_fails(const afet_pin_t *p)
{
    return p->fails;
}

void afet_pin_clear(afet_pin_t *p)
{
    memset(p->rec, 0, sizeof(p->rec));
    p->has_main = p->has_duress = 0;
    p->fails = 0;
    p->locked = 0;
    persist(p);
}
