"use strict";

// Panel kurtarma ekibi içindir: önce "ağ çalışıyor mu" ve "kim yardım istiyor", teknik ayrıntılar katlanmış bölümde.

const STATUS_TEXT = {canli: "Bağlı", gecikmis: "Gecikiyor", kayip: "Haber yok"};
let serverNow = Date.now() / 1000;      // sunucu saati (demo modunda gerçek saatten farklı olabilir)
let serverNowAt = Date.now();           // bu değerin alındığı tarayıcı zamanı
let nodes = [];
let lastHealth = null;
const markers = new Map();
let sosNodes = new Set();

function nowS() { return serverNow + (Date.now() - serverNowAt) / 1000; }
function ago(t) {
  const s = Math.max(0, Math.round(nowS() - t));
  if (s < 60) return s + " sn önce";
  if (s < 3600) return Math.round(s / 60) + " dk önce";
  return Math.round(s / 3600) + " saat önce";
}
function clockText(t) {
  const d = new Date(t * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}
async function getJSON(url) { const r = await fetch(url); return r.json(); }
function esc(t) { return String(t ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

// ---------- simgeler (çizgi simgeler, internet gerekmez) ----------
const ICON_PATHS = {
  check: '<path d="M20 6 9 17l-5-5"/>',
  warn: '<path d="M12 3 2 20h20Z"/><path d="M12 10v4"/><path d="M12 17.5v.5"/>',
  stop: '<circle cx="12" cy="12" r="9"/><path d="m15 9-6 6M9 9l6 6"/>',
  lifebuoy: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="m5.6 5.6 3.6 3.6m5.6 5.6 3.6 3.6m0-12.8-3.6 3.6m-5.6 5.6-3.6 3.6"/>',
  map: '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2Z"/><path d="M9 4v14M15 6v14"/>',
  radio: '<circle cx="12" cy="12" r="2"/><path d="M7.8 7.8a6 6 0 0 0 0 8.4m8.4 0a6 6 0 0 0 0-8.4M5 5a10 10 0 0 0 0 14m14 0a10 10 0 0 0 0-14"/>',
  sliders: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  siren: '<path d="M7 18v-6a5 5 0 0 1 10 0v6"/><path d="M4 21h16M5 18h14M12 3v2M4.2 6.2l1.4 1.4M19.8 6.2l-1.4 1.4"/>',
  building: '<path d="M4 21V8l8-5 8 5v13"/><path d="M9 21v-6h6v6M3 21h18"/><path d="m14 9-3 3 2 1-2 3"/>',
  medical: '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M12 8v8M8 12h8"/>',
  droplet: '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11Z"/>',
  safe: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
  message: '<path d="M4 5h16v11H8l-4 4Z"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4Z"/><path d="M10 21h4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  users: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20a6 6 0 0 1 12 0"/><path d="M16 5a3 3 0 0 1 0 6M18 20a6 6 0 0 0-3-5.2"/>',
  pin: '<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/>',
  shield: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6Z"/><path d="M12 8v5M12 16v.5"/>',
};
function icon(name, cls) {
  return '<svg class="ic ' + (cls || "") + '" viewBox="0 0 24 24" aria-hidden="true">' + (ICON_PATHS[name] || "") + "</svg>";
}
document.querySelectorAll("[data-icon]").forEach(el => el.innerHTML = icon(el.dataset.icon));

// ---------- yardım kodları ----------
const HELP_CODES = {1: "Güvendeyim", 2: "Yardım lazım", 3: "Yaralı var", 4: "Enkaz altında", 5: "Su / yiyecek lazım", 6: "Diğer",
  7: "Sessiz alarm", 8: "Check-in", 9: "Check-in kaçırıldı"};
const HELP_URGENT = new Set([2, 3, 4, 7, 9]);
function isUrgent(m) { return m.kind_name === "SOS" || (m.kind_name === "yardım" && HELP_URGENT.has(m.code)); }
function helpLabel(m) {
  if (m.kind_name === "SOS") return "SOS";
  return HELP_CODES[m.code] || "Yardım";
}
const HELP_ICONS = {1: "safe", 2: "lifebuoy", 3: "medical", 4: "building", 5: "droplet", 6: "message", 7: "bell", 8: "clock", 9: "clock"};
function helpIcon(m) { return m.kind_name === "SOS" ? "siren" : HELP_ICONS[m.code] || "message"; }

// ---------- harita (çevrimdışı koordinat düzlemi, yalnızca demo) ----------
const map = L.map("map", {crs: L.CRS.Simple, minZoom: -3, maxZoom: 1, zoomSnap: 0.25, attributionControl: false});
const bounds = [[-120, -120], [1120, 1120]];
for (let v = 0; v <= 1000; v += 250) {
  L.polyline([[v, -120], [v, 1120]], {color: css("--grid"), weight: 1, interactive: false}).addTo(map);
  L.polyline([[-120, v], [1120, v]], {color: css("--grid"), weight: 1, interactive: false}).addTo(map);
  if (v > 0) {
    L.marker([-60, v], {interactive: false, icon: L.divIcon({className: "node-label", html: v + " m", iconSize: [40, 14]})}).addTo(map);
    L.marker([v, -80], {interactive: false, icon: L.divIcon({className: "node-label", html: v + " m", iconSize: [40, 14]})}).addTo(map);
  }
}
map.fitBounds(bounds);
function gwIcon() {
  return L.divIcon({className: "", html: '<div style="width:16px;height:16px;background:' + css("--accent") + ';transform:rotate(45deg);margin:-8px 0 0 -8px"></div>', iconSize: [0, 0]});
}
L.marker([0, 0], {icon: gwIcon()}).bindTooltip("Gateway", {permanent: true, direction: "right", className: "node-label"}).addTo(map);

// ---------- gerçek harita (GPS konumları) ----------
// Altlık: Pi'de harita.pmtiles varsa (OpenStreetMap verisinden üretilmiş vektör harita, internet gerekmez) o çizilir;
// yoksa çevrimiçi OpenStreetMap karoları. ?cevrimdisi=1 ile çevrimiçi karo hiç istenmez (konum ipucu sızdırmaz).
const geoMap = L.map("geomap", {zoomSnap: 0.5, maxZoom: 19, attributionControl: true}).setView([39.0, 35.0], 5);
(async () => {
  try {
    const r = await fetch("/harita.pmtiles", {method: "HEAD"});
    if (r.ok) {
      const dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      protomapsL.leafletLayer({url: "/harita.pmtiles", flavor: dark ? "dark" : "light", lang: "tr",
        attribution: "&copy; OpenStreetMap, Protomaps"}).addTo(geoMap);
      return;
    }
  } catch (e) { /* ağ hatası: çevrimiçi altlığa düş */ }
  if (!new URLSearchParams(location.search).has("cevrimdisi")) {
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, attribution: "&copy; OpenStreetMap"}).addTo(geoMap);
  }
})();
const geoNodes = new Map(), geoMsgs = new Map();
const NODE_POS_RADIUS_M = 50;      // portal mesajında konum düğümünden gelirse belirsizlik (Wi-Fi menzili)
let origin = null, gwLayer = null, fitted = false;

function geoColor(m) { return css(isUrgent(m) ? "--bad" : m.code === 1 ? "--ok" : "--warn"); }

function drawOrigin() {
  if (!origin || gwLayer) return;
  gwLayer = L.layerGroup().addTo(geoMap);
  for (const r of [50, 100, 200]) {
    L.circle([origin.lat, origin.lon], {radius: r, color: css("--accent"), weight: 1, fill: false, opacity: 0.35, interactive: false}).addTo(gwLayer);
  }
  L.marker([origin.lat, origin.lon], {icon: gwIcon()}).bindTooltip("Gateway", {permanent: true, direction: "right", className: "node-label"}).addTo(gwLayer);
}

function fitGeo(force) {
  if (fitted && !force) return;
  const pts = [];
  geoNodes.forEach(m => pts.push(m.getLatLng()));
  geoMsgs.forEach(m => pts.push(m.getLatLng()));
  if (origin) pts.push([origin.lat, origin.lon]);
  if (!pts.length) return;
  fitted = true;
  geoMap.fitBounds(L.latLngBounds(pts).pad(0.3), {maxZoom: 17});
}

function geoPopup(m) {
  const approx = m.node_pos ? "<br><i>Yaklaşık konum: düğüm #" + m.src + " çevresinde ~" + NODE_POS_RADIUS_M + " m</i>" : "";
  return "<b>" + esc(helpLabel(m)) + "</b>" + (m.people ? "<br>" + m.people + " kişi" : "") +
    (m.text ? "<br>" + esc(m.text) : "") + approx + "<br>" + clockText(m.received_at) + " (" + ago(m.received_at) + ")" +
    "<br>" + m.lat.toFixed(6) + ", " + m.lon.toFixed(6) +
    '<br><a href="geo:' + m.lat + "," + m.lon + "?q=" + m.lat + "," + m.lon + '">Telefonun harita uygulamasında aç</a>';
}

function addGeoMessage(m) {
  if (m.lat == null || m.lon == null || geoMsgs.has(m.id)) return;
  if (m.kind_name !== "yardım" && m.kind_name !== "SOS") return;
  const col = geoColor(m);
  const mk = m.node_pos
    ? L.circle([m.lat, m.lon], {radius: NODE_POS_RADIUS_M, color: col, weight: 2, dashArray: "6 5", fillColor: col, fillOpacity: 0.15})
    : L.circleMarker([m.lat, m.lon], {radius: 11, color: col, weight: 3, fillColor: col, fillOpacity: 0.6});
  mk.bindPopup(geoPopup(m)).addTo(geoMap);
  geoMsgs.set(m.id, mk);
  fitGeo(false);
}

function nodePopup(n) {
  return "<b>Düğüm " + n.node_id + "</b><br>" + STATUS_TEXT[n.status] + ", son haber " + ago(n.last_seen) +
    "<br>pil: " + (n.battery == null ? "bilinmiyor" : "%" + n.battery) + gpsText(n) + stillText(n) + powerText(n);
}

function drawGeoNodes() {
  for (const n of nodes) {
    if (n.lat == null) continue;
    let m = geoNodes.get(n.node_id);
    const col = statusColor(n.status);
    const style = {radius: 9, color: col, weight: 2, fillColor: col, fillOpacity: 0.85};
    if (!m) {
      m = L.circleMarker([n.lat, n.lon], style).addTo(geoMap);
      m.bindTooltip("#" + n.node_id, {permanent: true, direction: "top", className: "node-label", offset: [0, -7]});
      geoNodes.set(n.node_id, m);
      fitGeo(false);
    } else { m.setStyle(style); m.setLatLng([n.lat, n.lon]); }
    m.bindPopup(nodePopup(n));
  }
}

let isDemo = false;
function showTab(geo) {
  document.getElementById("geomap").hidden = !geo;
  document.getElementById("map").hidden = geo;
  document.getElementById("tab-geo").setAttribute("aria-selected", geo);
  document.getElementById("tab-grid").setAttribute("aria-selected", !geo);
  document.getElementById("mapnote").hidden = !geo;
  if (geo) geoMap.invalidateSize();
  else { map.invalidateSize(); map.fitBounds(bounds); }
}
document.getElementById("tab-geo").onclick = () => showTab(true);
document.getElementById("tab-grid").onclick = () => showTab(false);

// Çağrıya veya düğüme dokununca haritada o konuma git
function focusGeo(layer, latlng) {
  showTab(true);
  document.getElementById("geomap").scrollIntoView({behavior: "smooth", block: "center"});
  geoMap.flyTo(latlng, Math.max(geoMap.getZoom(), 17), {duration: 0.8});
  layer.openPopup();
}

function gpsText(n) {
  if (n.lat == null) return "<br>konum: GPS yok";
  return "<br>GPS: " + n.lat.toFixed(6) + ", " + n.lon.toFixed(6) + " (" + (n.sats ?? "?") + " uydu, " + ago(n.fix_at) + ")";
}
function stillText(n) {
  if (n.still_s == null) return "";
  const t = n.still_s < 60 ? n.still_s + " sn" : Math.round(n.still_s / 60) + " dk";
  return "<br>hareketsiz: " + t;
}
function powerText(n) {
  if (n.bus_mv == null) return "";
  return "<br>güç: " + (n.bus_mv / 1000).toFixed(2) + " V, " + n.cur_ma + " mA";
}

function statusColor(s) { return css(s === "canli" ? "--ok" : s === "gecikmis" ? "--warn" : "--bad"); }

function drawNodes() {
  for (const n of nodes) {
    if (n.x == null) continue;
    let m = markers.get(n.node_id);
    const sos = sosNodes.has(n.node_id);
    const style = {radius: 9, color: sos ? css("--bad") : statusColor(n.status), weight: sos ? 4 : 2,
                   fillColor: statusColor(n.status), fillOpacity: 0.85};
    if (!m) {
      m = L.circleMarker([n.y, n.x], style).addTo(map);
      m.bindTooltip("#" + n.node_id, {permanent: true, direction: "top", className: "node-label", offset: [0, -6]});
      markers.set(n.node_id, m);
    } else { m.setStyle(style); }
    m.bindPopup(nodePopup(n) + "<br>konum: " + n.x + ", " + n.y + " m");
  }
}

// ---------- üstteki durum şeridi ----------
// Yeşil: her şey yolunda. Sarı: bazı düğümlerden haber yok. Kırmızı: gateway'e hiç mesaj gelmiyor.
function renderStatus() {
  const h = lastHealth;
  if (!h) return;
  document.getElementById("st-nodes").textContent = h.nodes_total ? h.canli + "/" + h.nodes_total : "0";
  document.getElementById("st-last").textContent = h.last_message_age == null ? "–" : shortAge(h.last_message_age);
  const box = document.getElementById("status");
  const main = document.getElementById("status-main");
  const sub = document.getElementById("status-sub");
  const silent = nodes.filter(n => n.status !== "canli");
  let level, text, detail = "";
  if (h.nodes_total === 0) {
    level = "warn"; text = "Henüz hiçbir düğümden mesaj gelmedi";
    detail = "Düğümler açıldıktan sonra 1-2 dakika içinde burada görünür.";
  } else if (h.last_message_age != null && h.last_message_age > 150) {
    level = "bad"; text = "Gateway'e mesaj gelmiyor";
    detail = "Son mesaj " + ago(h.now - h.last_message_age) + " geldi. Gateway'in anteni ve LoRa bağlantısı kontrol edilmeli.";
  } else if (silent.length) {
    level = "warn";
    text = h.nodes_total + " düğümün " + h.canli + " tanesi bağlı";
    detail = "Haber alınamayan: " + silent.map(n => "düğüm " + n.node_id + " (son haber " + ago(n.last_seen) + ")").join(", ") +
      ". Pili bitmiş, kapanmış ya da menzil dışında kalmış olabilir.";
  } else {
    level = "ok"; text = "Ağ çalışıyor: " + h.nodes_total + " düğümün hepsi bağlı";
    detail = h.last_message_age == null ? "" : "Son mesaj " + Math.round(h.last_message_age) + " sn önce geldi.";
  }
  box.className = "hero " + level;
  document.getElementById("status-icon").innerHTML = icon(level === "ok" ? "check" : level === "warn" ? "warn" : "stop");
  main.textContent = text;
  sub.textContent = detail;
}
function shortAge(s) {
  s = Math.max(0, Math.round(s));
  if (s < 60) return s + " sn";
  if (s < 3600) return Math.round(s / 60) + " dk";
  return Math.round(s / 3600) + " sa";
}

// Panel sunucudan haber alamıyorsa (Pi kapandı, Wi-Fi koptu) sağ üstte "Bağlantı yok" görünür.
let lastHealthAt = 0;
function renderLive() {
  const ok = Date.now() - lastHealthAt < 10000;
  document.getElementById("live").className = "live " + (ok ? "on" : "off");
  document.getElementById("live-text").textContent = ok ? "Canlı" : "Bağlantı yok";
}

function chip(text, cls) { return '<span class="chip ' + (cls || "") + '">' + text + "</span>"; }
function renderHealth(h) {
  serverNow = h.now; serverNowAt = Date.now();
  lastHealth = h;
  lastHealthAt = Date.now();
  renderLive();
  isDemo = !!h.demo;
  const age = h.last_message_age == null ? "-" : Math.round(h.last_message_age) + " sn";
  document.getElementById("chips").innerHTML =
    chip("Bağlı düğüm <b>" + h.canli + "/" + h.nodes_total + "</b>") +
    chip("Son 1 dk'da mesaj <b>" + h.messages_last_min + "</b>") +
    chip("Toplam mesaj <b>" + h.messages_total + "</b>") +
    chip("Son mesaj <b>" + age + "</b>") +
    chip("Uzak sunucuya gönderilmeyi bekleyen <b>" + h.outbox_pending + "</b>") +
    chip("Son 10 dk güvenlik olayı <b>" + h.alarms_last_10min + "</b>");
  document.getElementById("demo").hidden = !h.demo;
  document.getElementById("tabs").hidden = !h.demo;   // metre ızgarası yalnızca demoda anlamlı
  renderStatus();
}

// ---------- düğüm listesi ----------
function renderNodes() {
  const ul = document.getElementById("nodes");
  ul.innerHTML = nodes.map(n => {
    const low = n.battery != null && n.battery < 25;
    const batt = n.battery == null ? '<span class="batt-text">pil bilinmiyor</span>' :
      '<span class="batt' + (low ? " low" : "") + '"><i style="width:' + n.battery + '%"></i></span><span class="batt-text' + (low ? " low" : "") + '">%' + n.battery + "</span>";
    const gps = n.lat == null ? '<span class="nopos">' + icon("pin") + "konum yok</span>" : '<span class="haspos">' + icon("pin") + "konum var</span>";
    return '<li class="' + n.status + '" data-id="' + n.node_id + '">' +
      '<div class="n-top"><span class="name">Düğüm ' + n.node_id + '</span><span class="pill ' + n.status + '"><i class="dot ' + n.status + '"></i>' + STATUS_TEXT[n.status] + "</span></div>" +
      '<div class="n-batt">' + batt + "</div>" +
      '<div class="n-foot"><span>' + icon("clock") + ago(n.last_seen) + "</span>" + gps + "</div></li>";
  }).join("");
  ul.querySelectorAll("li").forEach(li => {
    const mk = geoNodes.get(Number(li.dataset.id));
    if (mk) { li.classList.add("clickable"); li.title = "Haritada göster"; li.onclick = () => focusGeo(mk, mk.getLatLng()); }
  });
  const alive = nodes.filter(n => n.status === "canli").length;
  document.getElementById("nodecount").textContent = nodes.length ? alive + " / " + nodes.length + " bağlı" : "";
  const sel = document.getElementById("killsel");
  if (sel.options.length !== nodes.length) sel.innerHTML = nodes.map(n => '<option value="' + n.node_id + '">#' + n.node_id + "</option>").join("");
}

// ---------- yardım çağrıları ----------
// Acil olanlar her zaman üstte; aynı öncelikte en yeni üstte.
const helpMsgs = [];
const HELP_MAX = 60;
function addHelp(m) {
  if (helpMsgs.some(x => x.id === m.id)) return;
  helpMsgs.push(m);
  if (isUrgent(m)) sosNodes.add(m.src);
  helpMsgs.sort((a, b) => (isUrgent(b) - isUrgent(a)) || (b.received_at - a.received_at));
  helpMsgs.length = Math.min(helpMsgs.length, HELP_MAX);
  if (m.lat != null) addGeoMessage(m);
  renderHelp();
}
function renderHelp() {
  const ul = document.getElementById("help");
  ul.innerHTML = helpMsgs.map(m => {
    const urgent = isUrgent(m);
    const cls = urgent ? "urgent" : m.code === 1 ? "safe" : "info";
    const people = m.people ? '<span class="people">' + icon("users") + m.people + " kişi</span>" : "";
    const where = m.lat == null ? "Konum yok · düğüm " + m.src + " üzerinden geldi"
      : m.node_pos ? "Yaklaşık konum · düğüm " + m.src + " yakını" : "GPS konumu var";
    const btn = m.lat == null ? "" : '<button class="show" data-id="' + m.id + '">' + icon("pin") + "Haritada göster</button>";
    return '<li class="' + cls + '"><div class="h-badge">' + icon(helpIcon(m)) + "</div><div class=\"h-body\">" +
      '<div class="row1"><span class="what">' + esc(helpLabel(m)) + "</span>" + people +
      '<span class="when" data-t="' + m.received_at + '">' + clockText(m.received_at) + " · " + ago(m.received_at) + "</span></div>" +
      (m.text ? '<div class="text">“' + esc(m.text) + "”</div>" : "") +
      '<div class="row2"><span class="where">' + where + "</span>" + btn + "</div></div></li>";
  }).join("");
  ul.querySelectorAll("button.show").forEach(b => b.onclick = () => {
    const mk = geoMsgs.get(Number(b.dataset.id));
    if (mk) focusGeo(mk, mk.getLatLng());
  });
  const urgentN = helpMsgs.filter(isUrgent).length;
  document.getElementById("help-empty").hidden = helpMsgs.length > 0;
  document.getElementById("helpcount").textContent = helpMsgs.length ? helpMsgs.length + " çağrı" : "";
  document.querySelector(".help-card").classList.toggle("has-urgent", urgentN > 0);
  document.getElementById("st-urgent").textContent = urgentN;
  document.getElementById("st-urgent-box").classList.toggle("on", urgentN > 0);
}

// ---------- teknik: tüm mesajlar ve güvenlik olayları ----------
const KIND_TEXT = {"durum": "Durum raporu", "sensör": "Sensör ölçümü", "saha": "Saha ölçümü", "komşu": "Komşu listesi",
  "sağlık": "Bağlantı sağlığı", "SOS": "SOS", "yardım": "Yardım çağrısı"};
const feed = document.getElementById("feed");
function addMessage(m, prepend) {
  if (m.kind_name === "yardım" || m.kind_name === "SOS") addHelp(m);
  const li = document.createElement("li");
  let label = KIND_TEXT[m.kind_name] || m.kind_name;
  if (m.kind_name === "yardım") label = "Yardım: " + (HELP_CODES[m.code] || "?");
  if (isUrgent(m)) li.className = "sos";
  li.innerHTML = '<span class="kind">' + esc(label) + '</span><span class="src">düğüm ' + m.src + "</span><span>" +
    esc(m.text || "") + '</span><span class="t" data-t="' + m.received_at + '">' + ago(m.received_at) + "</span>";
  if (prepend) feed.prepend(li); else feed.append(li);
  while (feed.children.length > 60) feed.lastChild.remove();
}

const alarmList = document.getElementById("alarms");
const ALARM_TEXT = {bad_tag: "Çözülemeyen paket (bozuk ya da sahte)", replay: "Daha önce alınmış paket tekrar geldi",
  regression: "Sayaç geriledi (düğüm sıfırlanmış ya da kopyalanmış olabilir)", jump: "Sayaç beklenmedik şekilde ileri atladı",
  klon_alarmi: "KLON UYARISI: bu düğüm taklit ediliyor olabilir", rapor_hatasi: "Okunamayan rapor içeriği"};
const cloneAlarms = [];   // {src, ts}
function addAlarm(a, prepend) {
  const li = document.createElement("li");
  if (a.kind === "klon_alarmi") { li.className = "sos"; cloneAlarms.push({src: a.src, ts: a.ts}); renderSecurity(); }
  li.innerHTML = '<span class="src">' + (a.src == null ? "" : "düğüm " + a.src) + "</span><span>" +
    esc(ALARM_TEXT[a.kind] || a.kind) + '</span><span class="t" data-t="' + a.ts + '">' + ago(a.ts) + "</span>";
  if (prepend) alarmList.prepend(li); else alarmList.append(li);
  while (alarmList.children.length > 40) alarmList.lastChild.remove();
  document.getElementById("alarmcount").textContent = "(" + alarmList.children.length + ")";
}
// Ana ekranda yalnızca gerçekten önemli güvenlik olayı (klon) gösterilir; bozuk paketler teknik bölümde kalır.
function renderSecurity() {
  const recent = cloneAlarms.filter(c => nowS() - c.ts <= 600);
  const bar = document.getElementById("security");
  if (!recent.length) { bar.hidden = true; return; }
  const ids = [...new Set(recent.map(c => c.src))].filter(x => x != null);
  bar.hidden = false;
  bar.innerHTML = icon("shield") + "<span><b>Güvenlik uyarısı:</b> " + (ids.length ? ids.map(i => "düğüm " + i).join(", ") : "bir düğüm") +
    " taklit ediliyor olabilir. Bu düğümden gelen bilgilere dikkatle yaklaşın ve teknik ekibe haber verin.</span>";
}

async function refreshNodes() { nodes = await getJSON("/api/nodes"); renderNodes(); drawNodes(); drawGeoNodes(); renderStatus(); }

let polling = false;
function startPolling(msgs, alarms) {
  if (polling) return;
  polling = true;
  let lastMsg = msgs.length ? Math.max(...msgs.map(m => m.id)) : 0;
  let lastAlarm = alarms.length ? Math.max(...alarms.map(a => a.id)) : 0;
  setInterval(async () => {
    try {
      const [h, nm, na] = await Promise.all([getJSON("/api/health"), getJSON("/api/messages?after_id=" + lastMsg + "&limit=100"), getJSON("/api/alarms?limit=50")]);
      renderHealth(h);
      for (const m of nm.reverse()) { addMessage(m, true); lastMsg = Math.max(lastMsg, m.id); }
      for (const a of na.filter(a => a.id > lastAlarm).reverse()) { addAlarm(a, true); lastAlarm = Math.max(lastAlarm, a.id); }
    } catch (e) { /* bağlantı yoksa sonraki turda tekrar dener */ }
  }, 2000);
}

async function init() {
  // Yardım çağrıları ayrıca istenir: rutin raporlar dakikada onlarca olduğundan son N mesajın içinde kaybolabilirler.
  const [h, msgs, alarms, helps] = await Promise.all([getJSON("/api/health"), getJSON("/api/messages?limit=60"), getJSON("/api/alarms?limit=20"),
    getJSON("/api/messages?limit=" + HELP_MAX + "&kinds=" + encodeURIComponent("yardım,SOS"))]);
  renderHealth(h);
  for (const m of helps) addHelp(m);
  for (const m of msgs.reverse()) addMessage(m, true);
  for (const a of alarms.reverse()) addAlarm(a, true);
  renderHelp();
  origin = await getJSON("/api/origin").catch(() => null);
  drawOrigin();
  await refreshNodes();
  fitGeo(true);  // ilk yüklemeden sonra tüm işaretleri kapsayacak şekilde bir kez sığdır
  if (new URLSearchParams(location.search).has("poll") || typeof EventSource === "undefined") startPolling(msgs, alarms);
  else {
    const es = new EventSource("/api/stream");
    es.addEventListener("message", e => { addMessage(JSON.parse(e.data), true); });
    es.addEventListener("alarm", e => addAlarm(JSON.parse(e.data), true));
    es.addEventListener("health", e => renderHealth(JSON.parse(e.data)));
    es.onerror = () => { es.close(); startPolling(msgs, alarms); };
  }
  setInterval(refreshNodes, 3000);
  setInterval(() => {
    document.querySelectorAll("[data-t]").forEach(el => {
      const t = parseFloat(el.dataset.t);
      el.textContent = el.classList.contains("when") ? clockText(t) + " · " + ago(t) : ago(t);
    });
    document.getElementById("clock").textContent = clockText(nowS());
    renderSecurity();
    renderLive();
  }, 1000);
}

document.getElementById("killbtn").onclick = () => fetch("/api/demo/kill/" + document.getElementById("killsel").value, {method: "POST"});
document.querySelectorAll("[data-attack]").forEach(b => b.onclick = () => fetch("/api/demo/attack/" + b.dataset.attack, {method: "POST"}));
init();
