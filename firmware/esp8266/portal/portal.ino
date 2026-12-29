// Afet Mesh Wi-Fi portalı (ESP8266, NodeMCU). Biçim ve gerekçe: docs/mesaj-arayuzu.md
//
// Telefon "Afet-Mesh" ağına bağlanır, portal sayfası kendiliğinden açılır (captive portal). Kullanıcı durum, kişi sayısı ve
// kısa not girer; ESP8266 bunu seri hat üzerinden STM32 düğümüne yollar:
//   ESP8266 -> STM32 :  $MSG,<seq>,<kod>,<kisi>,<enlem_udeg>,<boylam_udeg>,<not>*HH
//   STM32 -> ESP8266 :  $ACK,<seq>,<durum>*HH   (0 kuyrukta, 1 yollandı, 2 ulaştı, 3 reddedildi, 4 başarısız)
//                       $STAT,<yol 0/1>,<bekleyen>*HH   (5 sn'de bir)
//   HH = '$' ile '*' arasındaki baytların XOR'u, iki onaltılık hane.
//
// Bağlantı (hepsi 3,3 V mantık):  NodeMCU D5 (GPIO14) <- STM32 PD8 (TX);  NodeMCU D6 (GPIO12) -> STM32 PD9 (RX);  GND ortak.
// NodeMCU'yu kendi USB'sinden (ayrı güç kaynağı) besleyin; STM32'nin 3V pininden beslemeyin (Wi-Fi tepe akımı ~300 mA).
// Seri izleme (USB, 115200) yalnızca hata ayıklama içindir; STM32 hattı SoftwareSerial üzerindedir.
//
// Arduino IDE: Kart "NodeMCU 1.0 (ESP-12E Module)", ESP8266 kart paketi 3.x. Ek kütüphane gerekmez.

#include <DNSServer.h>
#include <ESP8266WebServer.h>
#include <ESP8266WiFi.h>
#include <SoftwareSerial.h>

#include "portal_page.h"

static const char AP_SSID[] = "Afet-Mesh";
static const uint8_t AP_CHANNEL = 6;
static const uint8_t AP_MAX_CLIENTS = 4;
static const IPAddress AP_IP(192, 168, 4, 1);

static const uint8_t PIN_RX = 14;  // D5: STM32 TX'inden gelir
static const uint8_t PIN_TX = 12;  // D6: STM32 RX'ine gider
static const uint32_t STM_BAUD = 9600;

static const uint8_t TEXT_MAX = 24;                  // en çok 24 bayt UTF-8 (ağ yükünün sınırı)
static const uint32_t CLIENT_GAP_MS = 30000;         // aynı telefondan iki mesaj arası
static const uint32_t RESEND_MS = 1500;              // STM32'den ilk ACK gelene kadar yeniden gönderme aralığı
static const uint8_t RESEND_MAX = 4;                 // bu kadar denemeden sonra "düğüm cevap vermiyor"
static const uint32_t STM_ALIVE_MS = 15000;          // son $STAT/$ACK bu kadar yakınsa düğüm canlı sayılır
static const uint8_t SLOTS = 4;                      // aynı anda izlenen mesaj (STM32 ile aynı)

enum : uint8_t { ST_QUEUED = 0, ST_SENT = 1, ST_DELIVERED = 2, ST_REJECTED = 3, ST_FAILED = 4, ST_NO_LINK = 5 };

struct Slot {
  bool used;
  bool acked;          // STM32'den en az bir $ACK geldi (artık yeniden gönderilmez)
  uint8_t seq, state, tries;
  uint32_t last_send;
  char line[128];
};

static SoftwareSerial stm(PIN_RX, PIN_TX);
static ESP8266WebServer server(80);
static DNSServer dns;
static Slot slots[SLOTS];
static uint8_t next_seq = 1;  // setup'ta rastgele başlar: ESP8266 yeniden başlayınca eski seq'lerle çakışmasın
static uint8_t route_ok = 0, pending = 0;
static uint32_t last_stm_ms = 0;
static bool stm_seen = false;

struct PhoneSlot { uint32_t ip; uint32_t last_ms; };
static PhoneSlot clients[8];

static uint8_t xor_sum(const char *s, size_t n) {
  uint8_t x = 0;
  for (size_t i = 0; i < n; i++) x ^= (uint8_t)s[i];
  return x;
}

static int hex_val(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

// Metni ağ yüküne uygun hale getirir: ayırıcı karakterleri ve kontrol baytlarını boşluğa çevirir,
// 24 bayta UTF-8 karakter ortasından kesmeden indirir.
static String clean_text(const String &in) {
  String s;
  for (size_t i = 0; i < in.length(); i++) {
    uint8_t c = (uint8_t)in[i];
    if (c < 0x20 || c == 0x7F || c == ',' || c == '*' || c == '$') c = ' ';
    s += (char)c;
  }
  s.trim();
  if (s.length() > TEXT_MAX) {
    size_t cut = TEXT_MAX;
    while (cut > 0 && (((uint8_t)s[cut]) & 0xC0) == 0x80) cut--;
    s = s.substring(0, cut);
  }
  return s;
}

static bool parse_coord(const String &v, long lo, long hi, long &out) {
  if (v.length() == 0) return false;
  double d = v.toDouble();
  long u = lround(d * 1e6);
  if (u < lo || u > hi) return false;
  out = u;
  return true;
}

static void stm_send_line(const char *line) {
  stm.print(line);
  stm.print("\r\n");
  Serial.printf("-> %s\n", line);
}

static void send_slot(Slot &s) {
  stm_send_line(s.line);
  s.last_send = millis();
  s.tries++;
}

static Slot *find_slot(uint8_t seq) {
  for (auto &s : slots)
    if (s.used && s.seq == seq) return &s;
  return nullptr;
}

static Slot *free_slot() {
  Slot *best = nullptr;
  for (auto &s : slots) {
    if (!s.used) return &s;
    bool done = s.state >= ST_DELIVERED;  // bitmiş (ulaştı, reddedildi, başarısız, bağlantı yok)
    if (done && (!best || (int32_t)(s.last_send - best->last_send) < 0)) best = &s;
  }
  return best;  // hepsi sürüyorsa nullptr
}

// ---- STM32'den gelen satırlar ----
static char rx_line[96];
static uint8_t rx_len = 0;
static bool rx_started = false;

static void handle_stm_line(const char *line) {
  size_t n = strlen(line);
  const char *star = strrchr(line, '*');
  if (n < 6 || line[0] != '$' || !star || strlen(star) != 3) { Serial.printf("<- bozuk(biçim) %s\n", line); return; }
  int h1 = hex_val(star[1]), h2 = hex_val(star[2]);
  if (h1 < 0 || h2 < 0) { Serial.printf("<- bozuk(hex) %s\n", line); return; }
  if (xor_sum(line + 1, (size_t)(star - line - 1)) != (uint8_t)((h1 << 4) | h2)) { Serial.printf("<- bozuk(toplam) %s\n", line); return; }  // bozuk satır atılır
  last_stm_ms = millis();
  stm_seen = true;
  int a, b;
  if (sscanf(line, "$ACK,%d,%d*", &a, &b) == 2) {
    Slot *s = find_slot((uint8_t)a);
    if (s && b >= 0 && b <= ST_FAILED) {
      s->acked = true;
      s->state = (uint8_t)b;
    }
    Serial.printf("<- ACK %d durum %d\n", a, b);
  } else if (sscanf(line, "$STAT,%d,%d*", &a, &b) == 2) {
    route_ok = a ? 1 : 0;
    pending = (uint8_t)b;
  }
}

static void poll_stm() {
  static uint32_t rx_bytes, last_logged, next_log;
  if (millis() >= next_log) {
    next_log = millis() + 5000;
    if (rx_bytes != last_logged) { last_logged = rx_bytes; Serial.printf("STM rx %u bayt\n", (unsigned)rx_bytes); }
  }
  while (stm.available()) {
    char c = (char)stm.read();
    rx_bytes++;
    if (c == '$') {
      rx_started = true;
      rx_len = 0;
    }
    if (!rx_started) continue;
    if (c == '\n' || c == '\r') {
      rx_started = false;
      if (rx_len) {
        rx_line[rx_len] = 0;
        handle_stm_line(rx_line);
      }
      continue;
    }
    if (rx_len < sizeof(rx_line) - 1) rx_line[rx_len++] = c;
    else rx_started = false;  // çok uzun satır: at
  }
}

static void service_slots() {
  uint32_t now = millis();
  for (auto &s : slots) {
    if (!s.used || s.acked || s.state >= ST_DELIVERED) continue;
    if (now - s.last_send < RESEND_MS) continue;
    if (s.tries >= RESEND_MAX) {
      s.state = ST_NO_LINK;  // STM32 hiç yanıt vermedi
      continue;
    }
    send_slot(s);
  }
}

// ---- web ----
static bool client_allowed(uint32_t ip) {
  uint32_t now = millis();
  PhoneSlot *slot = nullptr;
  for (auto &c : clients) {
    if (c.ip == ip) {
      if (now - c.last_ms < CLIENT_GAP_MS) return false;
      c.last_ms = now;
      return true;
    }
    if (!slot || (int32_t)(c.last_ms - slot->last_ms) < 0) slot = &c;
  }
  slot->ip = ip;
  slot->last_ms = now;
  return true;
}

static void json_err(int code, const char *msg) {
  server.send(code, "application/json", String("{\"ok\":false,\"hata\":\"") + msg + "\"}");
}

static void handle_send() {
  long kod = server.arg("kod").toInt();
  long kisi = server.arg("kisi").toInt();
  if (kod < 1 || kod > 6) return json_err(422, "Durum seçilmedi");
  if (kisi < 1 || kisi > 255) return json_err(422, "Kişi sayısı 1-255 olmalı");
  String text = clean_text(server.arg("not"));
  long lat = 0, lon = 0;
  bool has_pos = false;
  if (server.hasArg("lat") && server.hasArg("lon")) {
    has_pos = parse_coord(server.arg("lat"), -90000000L, 90000000L, lat) && parse_coord(server.arg("lon"), -180000000L, 180000000L, lon);
  }
  if (!client_allowed((uint32_t)server.client().remoteIP())) return json_err(429, "Biraz bekleyin: yeni mesaj için 30 sn dolmadı");
  Slot *s = free_slot();
  if (!s) return json_err(503, "Düğüm meşgul, birkaç saniye sonra tekrar deneyin");

  uint8_t seq = next_seq++;
  char body[110];
  if (has_pos) snprintf(body, sizeof(body), "MSG,%u,%ld,%ld,%ld,%ld,%s", seq, kod, kisi, lat, lon, text.c_str());
  else snprintf(body, sizeof(body), "MSG,%u,%ld,%ld,,,%s", seq, kod, kisi, text.c_str());
  memset(s, 0, sizeof(*s));
  s->used = true;
  s->seq = seq;
  s->state = ST_QUEUED;
  snprintf(s->line, sizeof(s->line), "$%s*%02X", body, xor_sum(body, strlen(body)));
  send_slot(*s);
  server.send(200, "application/json", String("{\"ok\":true,\"seq\":") + seq + "}");
}

static void handle_status() {
  Slot *s = find_slot((uint8_t)server.arg("seq").toInt());
  server.send(200, "application/json", String("{\"durum\":") + (s ? s->state : ST_FAILED) + "}");
}

static void handle_route() {
  bool alive = stm_seen && (millis() - last_stm_ms < STM_ALIVE_MS);
  server.send(200, "application/json",
              String("{\"stm\":") + (alive ? 1 : 0) + ",\"yol\":" + (route_ok ? 1 : 0) + ",\"bekleyen\":" + pending + "}");
}

static void handle_root() {
  server.sendHeader("Cache-Control", "no-store");
  server.send_P(200, "text/html; charset=utf-8", PORTAL_PAGE);
}

// Telefonların "internet var mı" denetimleri (Android generate_204, iOS hotspot-detect, Windows connecttest ...)
// ve bilinmeyen her adres portal sayfasına yönlendirilir; böylece "oturum aç" bildirimi çıkar.
static void handle_captive() {
  server.sendHeader("Location", String("http://") + AP_IP.toString() + "/", true);
  server.send(302, "text/plain", "");
}

void setup() {
  Serial.begin(115200);
  stm.begin(STM_BAUD);
  stm.enableIntTx(false);  // bayt gönderirken kesme kapalı: Wi-Fi kesmeleri bit zamanlamasını bozmasın
  next_seq = (uint8_t)(RANDOM_REG32 & 0xFF);
  Serial.println("\nAfet Mesh portalı başlıyor");

  WiFi.mode(WIFI_AP);
  WiFi.softAPConfig(AP_IP, AP_IP, IPAddress(255, 255, 255, 0));
  WiFi.softAP(AP_SSID, nullptr, AP_CHANNEL, 0, AP_MAX_CLIENTS);  // şifresiz açık ağ (acil durumda herkes bağlanabilsin)
  dns.setErrorReplyCode(DNSReplyCode::NoError);
  dns.start(53, "*", AP_IP);  // her alan adı portal adresine çözülür

  server.on("/", HTTP_GET, handle_root);
  server.on("/gonder", HTTP_POST, handle_send);
  server.on("/durum", HTTP_GET, handle_status);
  server.on("/yol", HTTP_GET, handle_route);
  server.onNotFound(handle_captive);
  server.begin();
  Serial.printf("AP \"%s\" hazır: http://%s/\n", AP_SSID, AP_IP.toString().c_str());
}

void loop() {
  dns.processNextRequest();
  server.handleClient();
  poll_stm();
  service_slots();
}
