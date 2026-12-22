#ifndef FONT5X7_H
#define FONT5X7_H

#include <stdint.h>

/* 5x7 piksel yazı tipi, ASCII 32-126. Her karakter 5 sütun (bit 0 = en üst satır). Türkçe harfler yok: ekranda ASCII yazılır. */
#define FONT5X7_FIRST 32
#define FONT5X7_LAST 126
extern const uint8_t font5x7[(FONT5X7_LAST - FONT5X7_FIRST + 1) * 5];

#endif
