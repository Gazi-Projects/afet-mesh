#include "report_queue.h"

#include <string.h>

void afet_rq_init(afet_rq_t *q)
{
    memset(q, 0, sizeof(*q));
}

int afet_rq_push(afet_rq_t *q, const uint8_t *data, size_t len)
{
    if (len > AFET_RQ_MAX_LEN) {
        return 0;
    }
    if (q->count == AFET_RQ_SLOTS) { /* dolu: en eskiyi at */
        q->head = (uint8_t)((q->head + 1) % AFET_RQ_SLOTS);
        q->count--;
        q->dropped++;
    }
    uint8_t slot = (uint8_t)((q->head + q->count) % AFET_RQ_SLOTS);
    memcpy(q->data[slot], data, len);
    q->len[slot] = (uint8_t)len;
    q->count++;
    q->pushed++;
    return 1;
}

const uint8_t *afet_rq_peek(const afet_rq_t *q, size_t *len)
{
    if (!q->count) {
        return NULL;
    }
    *len = q->len[q->head];
    return q->data[q->head];
}

void afet_rq_pop(afet_rq_t *q)
{
    if (q->count) {
        q->head = (uint8_t)((q->head + 1) % AFET_RQ_SLOTS);
        q->count--;
    }
}
