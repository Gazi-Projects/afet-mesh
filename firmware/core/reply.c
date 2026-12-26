#include "reply.h"

#include <stdio.h>
#include <string.h>

static const char *const NAMES[8] = {"", "Mesajiniz alindi", "Ekip yola cikti", "Bulundugunuz yerde kalin",
                                     "Sesinizi duyurun", "Su/yiyecek getiriliyor", "Konumunuzu bildirin", ""};

int afet_reply_parse(const uint8_t *p, size_t len, afet_reply_t *r)
{
    if (len < AFET_REPLY_HEAD_BYTES || p[0] != AFET_REPLY_KIND || p[1] < 1 || p[1] > AFET_REPLY_FREE) {
        return 0;
    }
    memset(r, 0, sizeof(*r));
    r->code = p[1];
    r->eta_min = p[2];
    size_t tl = len - AFET_REPLY_HEAD_BYTES;
    if (tl > AFET_REPLY_TEXT_MAX) {
        tl = AFET_REPLY_TEXT_MAX;
    }
    for (size_t i = 0; i < tl; i++) {
        uint8_t c = p[AFET_REPLY_HEAD_BYTES + i];
        if (c >= 0x20 && c != 0x7F && c != '$' && c != '*' && c != ',') { /* ESP satırını bozan karakterler atılır */
            r->text[r->text_len++] = (char)c;
        }
    }
    r->text[r->text_len] = 0;
    return r->code != AFET_REPLY_FREE || r->text_len > 0;
}

size_t afet_reply_pack(const afet_reply_t *r, uint8_t *out)
{
    out[0] = AFET_REPLY_KIND;
    out[1] = r->code;
    out[2] = r->eta_min;
    out[3] = 0;
    size_t tl = r->code == AFET_REPLY_FREE ? r->text_len : 0;
    memcpy(out + AFET_REPLY_HEAD_BYTES, r->text, tl);
    return AFET_REPLY_HEAD_BYTES + tl;
}

void afet_reply_text(const afet_reply_t *r, char *out, size_t n)
{
    if (n == 0) {
        return;
    }
    size_t k = 0;
    if (r->code >= 1 && r->code < AFET_REPLY_FREE) {
        snprintf(out, n, "%s", NAMES[r->code]);
        k = strlen(out);
    } else {
        for (size_t i = 0; i < r->text_len && k + 1 < n; i++) {
            uint8_t c = (uint8_t)r->text[i];
            if (c >= 0x80) { /* UTF-8 Türkçe harfler: ğ ü ş ı ö ç İ Ğ Ü Ş Ö Ç -> ASCII */
                uint8_t d = (uint8_t)r->text[i + 1];
                char f = '?';
                if (c == 0xC4 && (d == 0x9F || d == 0x9E)) { f = d == 0x9F ? 'g' : 'G'; }
                else if (c == 0xC4 && (d == 0xB1 || d == 0xB0)) { f = d == 0xB1 ? 'i' : 'I'; }
                else if (c == 0xC5 && (d == 0x9F || d == 0x9E)) { f = d == 0x9F ? 's' : 'S'; }
                else if (c == 0xC3 && (d == 0xBC || d == 0x9C)) { f = d == 0xBC ? 'u' : 'U'; }
                else if (c == 0xC3 && (d == 0xB6 || d == 0x96)) { f = d == 0xB6 ? 'o' : 'O'; }
                else if (c == 0xC3 && (d == 0xA7 || d == 0x87)) { f = d == 0xA7 ? 'c' : 'C'; }
                out[k++] = f;
                i += (d >= 0x80 && d < 0xC0) ? 1 : 0;
            } else {
                out[k++] = (char)c;
            }
        }
        out[k] = 0;
    }
    if (r->eta_min && k + 14 < n) {
        snprintf(out + k, n - k, " (~%u dk)", (unsigned)r->eta_min);
    }
}

size_t afet_reply_line(const afet_reply_t *r, char *out, size_t n)
{
    static const char hexd[] = "0123456789ABCDEF";
    int w = snprintf(out, n, "$REPLY,%u,%u,%s", (unsigned)r->code, (unsigned)r->eta_min, r->code == AFET_REPLY_FREE ? r->text : "");
    if (w < 0 || (size_t)w + 6 > n) {
        return 0;
    }
    uint8_t x = 0;
    for (int i = 1; i < w; i++) {
        x ^= (uint8_t)out[i];
    }
    out[w++] = '*';
    out[w++] = hexd[x >> 4];
    out[w++] = hexd[x & 15];
    out[w++] = '\r';
    out[w++] = '\n';
    out[w] = 0;
    return (size_t)w;
}
