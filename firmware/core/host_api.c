/* Yalnızca bilgisayarda test için: ctypes'ın yapı boyutlarını ve alanları okuyabilmesi için yardımcılar. */
#include <string.h>

#include "lora_time.h"
#include "node.h"
#include "routing.h"
#include "security.h"

size_t afet_sizeof_sender(void) { return sizeof(afet_sender_t); }
size_t afet_sizeof_receiver(void) { return sizeof(afet_receiver_t); }
size_t afet_sizeof_routing(void) { return sizeof(afet_routing_t); }
size_t afet_sizeof_duty(void) { return sizeof(afet_duty_t); }
size_t afet_sizeof_node(void) { return sizeof(afet_node_t); }
size_t afet_sizeof_node_cfg(void) { return sizeof(afet_node_cfg_t); }
size_t afet_sizeof_stats(void) { return sizeof(afet_stats_t); }

void afet_node_get(const afet_node_t *n, uint8_t *route_valid, uint8_t *next_hop, uint16_t *metric, uint32_t *switches,
                   afet_stats_t *stats)
{
    *route_valid = n->routing.route.valid;
    *next_hop = n->routing.route.next_hop;
    *metric = n->routing.route.metric;
    *switches = n->routing.switches;
    *stats = n->stats;
}

void afet_routing_get(const afet_routing_t *t, uint8_t *valid, uint8_t *next_hop, uint16_t *metric, uint16_t *gw_seq,
                      uint32_t *switches)
{
    *valid = t->route.valid;
    *next_hop = t->route.next_hop;
    *metric = t->route.metric;
    *gw_seq = t->route.gw_seq;
    *switches = t->switches;
}

#include "health_report.h"
#include "neigh_report.h"

size_t afet_node_neigh_pack(const afet_node_t *n, uint32_t now_ms, uint8_t code, uint8_t *out)
{
    return afet_neigh_pack(n->neigh, AFET_MAX_NEIGH, now_ms, n->cfg.timeout_ms, code, out);
}

size_t afet_node_health_pack(const afet_node_t *n, uint32_t uptime_s, uint32_t rx_crc, uint32_t rx_filtered, uint8_t faults,
                             uint8_t code, uint8_t *out)
{
    afet_health_extra_t x = {uptime_s, rx_crc, rx_filtered, faults};
    return afet_health_pack(&n->stats, &x, code, out);
}

#include "calls.h"
#include "reply.h"

size_t afet_sizeof_calls(void) { return sizeof(afet_calls_t); }

/* i. satırı okur: f[0..5] = kullanımda, kaynak, kod, kişi, konum var, düğüm konumu */
void afet_call_get(const afet_calls_t *l, int i, uint8_t *f, int32_t *lat, int32_t *lon, char *text, uint32_t *t_ms,
                   uint32_t *counter)
{
    const afet_call_t *c = &l->c[i];
    f[0] = c->used;
    f[1] = c->src;
    f[2] = c->code;
    f[3] = c->people;
    f[4] = c->has_pos;
    f[5] = c->node_pos;
    *lat = c->lat_udeg;
    *lon = c->lon_udeg;
    memcpy(text, c->text, sizeof(c->text));
    *t_ms = c->t_ms;
    *counter = c->counter;
}

size_t afet_sizeof_reply(void) { return sizeof(afet_reply_t); }
