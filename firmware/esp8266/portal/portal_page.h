// portal_page.html dosyasından scripts/esp_sayfa.py ile üretilir; elle düzenlemeyin.
#pragma once
#include <pgmspace.h>

static const char PORTAL_PAGE[] PROGMEM = R"rawliteral(<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#16232f">
<title>Afet Mesh - Durum Bildir</title>
<style>
:root{--bg:#eef1f4;--card:#fff;--ink:#18212b;--muted:#647080;--line:#dfe4ea;--soft:#f5f7f9;--accent:#2563a8;
  --bad:#c0352b;--bad-bg:#fce8e6;--ok:#17824f;--ok-bg:#e3f4eb;--warn:#a46300;--warn-bg:#fcf1dc;--top:#16232f;--top2:#1f3346;
  --shadow:0 1px 2px rgba(16,24,40,.05),0 4px 14px rgba(16,24,40,.07)}
@media (prefers-color-scheme:dark){:root{--bg:#0f1418;--card:#171e24;--ink:#e7ebef;--muted:#9aa6b2;--line:#2a343e;--soft:#1d252d;
  --accent:#6ea8e8;--bad:#ff7c70;--bad-bg:#3a1c1a;--ok:#56c48a;--ok-bg:#15301f;--warn:#e6b35c;--warn-bg:#33281a;--top:#0b1116;--top2:#131c24;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 6px 18px rgba(0,0,0,.25)}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 system-ui,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
.ic{width:1.15em;height:1.15em;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
header{background:linear-gradient(135deg,var(--top),var(--top2));color:#fff;padding:14px 18px 58px}
.bar{max-width:480px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:10px}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:18px}
.brand svg{width:30px;height:30px;fill:#7fb5ff;color:#7fb5ff}
#net{display:inline-flex;align-items:center;gap:7px;padding:5px 11px;border-radius:999px;font-size:13px;font-weight:600;background:rgba(255,255,255,.12)}
#net i{width:8px;height:8px;border-radius:50%;background:#9aa6b2}
#net.ok i{background:#4ade80}#net.warn{background:rgba(255,180,80,.2);color:#ffe2b8}#net.warn i{background:#f5b14c}
main{max-width:480px;margin:-44px auto 0;padding:0 14px 24px}
.card{background:var(--card);border-radius:16px;box-shadow:var(--shadow);padding:18px}
h1{font-size:22px;margin:0 0 4px}
p.sub{margin:0;color:var(--muted);font-size:15px}
#netmsg{margin-top:12px;padding:10px 12px;border-radius:10px;font-size:14.5px;background:var(--warn-bg);color:var(--warn)}
#netmsg:empty{display:none}
.step{display:flex;align-items:center;gap:10px;margin:22px 0 10px;font-weight:700;font-size:17px}
.step b{display:grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--accent);color:#fff;font-size:14px}
.step small{font-weight:400;color:var(--muted);font-size:14px}
.tip{margin:-4px 0 12px;font-size:14.5px;color:var(--muted)}
.tip b{color:var(--ink)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.grid button{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;min-height:92px;padding:10px 6px;
  border:2px solid var(--line);border-radius:14px;background:var(--soft);color:var(--ink);font:inherit;font-weight:600;font-size:16px;line-height:1.2;cursor:pointer}
.grid button .ic{width:30px;height:30px}
.grid button.urgent{background:var(--bad-bg);border-color:transparent;color:var(--bad)}
.grid button.safe{background:var(--ok-bg);border-color:transparent;color:var(--ok)}
.grid button[aria-pressed="true"]{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}
.grid button.urgent[aria-pressed="true"]{background:var(--bad);color:#fff;border-color:var(--bad);box-shadow:none}
.grid button.safe[aria-pressed="true"]{background:var(--ok);color:#fff;border-color:var(--ok);box-shadow:none}
.grid button[aria-pressed="true"]::after{content:"✓";position:absolute;top:6px;right:9px;font-size:16px}
.people{display:flex;align-items:center;justify-content:center;gap:14px}
.people input{width:96px;height:58px;text-align:center;font:inherit;font-size:26px;font-weight:700;border:2px solid var(--line);border-radius:12px;background:var(--soft);color:var(--ink)}
.stepper{width:58px;height:58px;border:0;border-radius:12px;background:var(--soft);color:var(--ink);font-size:28px;font-weight:600;cursor:pointer;box-shadow:inset 0 0 0 2px var(--line)}
textarea{width:100%;font:inherit;padding:12px 14px;border:2px solid var(--line);border-radius:12px;background:var(--soft);color:var(--ink);resize:none}
.count{font-size:13.5px;color:var(--muted);text-align:right;margin-top:4px}
.count.over{color:var(--bad);font-weight:700}
.loc{display:flex;align-items:center;gap:8px;margin-top:16px;padding:10px 12px;border-radius:10px;background:var(--soft);font-size:14px;color:var(--muted)}
.send{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;margin-top:18px;min-height:62px;border:0;border-radius:14px;
  background:var(--accent);color:#fff;font:inherit;font-weight:700;font-size:19px;cursor:pointer;box-shadow:var(--shadow)}
.send.urgent{background:var(--bad)}
.send:disabled{background:var(--line);color:var(--muted);box-shadow:none;cursor:default}
.hint{text-align:center;font-size:14px;color:var(--muted);margin-top:8px}
.hint:empty{display:none}
#out{display:none;margin-top:16px;padding:16px;border-radius:14px}
#out.wait,#out.ok,#out.err{display:block}
#out.wait{background:var(--soft)}
#out.ok{background:var(--ok-bg)}
#out.err{background:var(--bad-bg);color:var(--bad);font-weight:600}
.track{display:flex;gap:6px;margin-bottom:10px}
.track span{flex:1;height:6px;border-radius:3px;background:var(--line)}
.track span.on{background:var(--accent)}
#out.ok .track span{background:var(--ok)}
.msg{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px}
#out.ok .msg{color:var(--ok)}
.advice{margin:12px 0 0;padding:0 0 0 20px;font-size:15px;color:var(--ink)}
.advice li{margin:4px 0}
.foot{margin-top:16px;padding:12px 14px;border-radius:12px;background:var(--card);box-shadow:var(--shadow);font-size:13.5px;color:var(--muted)}
.foot b{color:var(--ink)}
.call{display:flex;align-items:center;gap:10px;margin-bottom:8px;font-size:15px;color:var(--ink)}
.call .ic{color:var(--bad)}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
</style>
</head>
<body>
<header>
  <div class="bar">
    <div class="brand">
      <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M8 22 16 8l8 14Z M16 8v9 M8 22l8-5 8 5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" opacity=".55"/><circle cx="16" cy="8" r="3.2"/><circle cx="8" cy="22" r="3.2"/><circle cx="24" cy="22" r="3.2"/><circle cx="16" cy="17" r="2.4" fill="#fff"/></svg>
      Afet Mesh
    </div>
    <span id="net" role="status" aria-live="polite"><i></i><span id="nettext">Denetleniyor</span></span>
  </div>
</header>
<main>
  <div class="card">
    <h1>Durumunuzu bildirin</h1>
    <p class="sub">Mesajınız telsiz ağıyla kurtarma ekibine iletilir. İnternet gerekmez.</p>
    <div id="netmsg" aria-live="polite"></div>

    <div class="step"><b>1</b>Durumunuz nedir?</div>
    <p class="tip">Birden fazlası geçerliyse <b>en acil olanı</b> seçin, diğerini kısa nota yazın (örn. "yaralı var").</p>
    <div class="grid" id="codes" role="group" aria-label="Durum">
      <button data-code="4" class="urgent" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24"><path d="M4 21V8l8-5 8 5v13"/><path d="M3 21h18M9 21v-6h6v6"/><path d="m14 9-3 3 2 1-2 3"/></svg>Enkaz altındayım</button>
      <button data-code="3" class="urgent" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="4"/><path d="M12 8v8M8 12h8"/></svg>Yaralı var</button>
      <button data-code="2" class="urgent" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="m5.6 5.6 3.6 3.6m5.6 5.6 3.6 3.6m0-12.8-3.6 3.6m-5.6 5.6-3.6 3.6"/></svg>Yardım lazım</button>
      <button data-code="5" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24"><path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11Z"/></svg>Su / yiyecek lazım</button>
      <button data-code="1" class="safe" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/></svg>Güvendeyim</button>
      <button data-code="6" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24"><path d="M4 5h16v11H8l-4 4Z"/></svg>Diğer</button>
    </div>

    <div class="step"><b>2</b><label for="people">Kaç kişisiniz?</label></div>
    <div class="people">
      <button type="button" class="stepper" id="minus" aria-label="Azalt">−</button>
      <input id="people" type="number" inputmode="numeric" min="1" max="255" value="1">
      <button type="button" class="stepper" id="plus" aria-label="Artır">+</button>
    </div>

    <div class="step"><b>3</b><label for="text">Kısa not</label><small>isteğe bağlı</small></div>
    <textarea id="text" rows="2" placeholder="örn. 2. kat, mavi bina"></textarea>
    <div class="count" id="count"></div>

    <div class="loc"><svg class="ic" viewBox="0 0 24 24"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/></svg><span id="loc">Konum: yakındaki ağ düğümünün konumu kullanılır (yaklaşık).</span></div>

    <button class="send" id="send" disabled>Gönder</button>
    <div class="hint" id="hint">Önce durumunuzu seçin.</div>
    <div id="out" role="status" aria-live="polite"></div>
  </div>

  <div class="foot">
    <div class="call"><svg class="ic" viewBox="0 0 24 24"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg><span>Telefon çekiyorsa <b>112</b>'yi de arayın.</span></div>
    Bu Wi-Fi şifresizdir: yazdıklarınızı bu ağdaki başkaları görebilir. Telsiz ağında mesaj şifrelenir.
  </div>
</main>
<script>
const MAX = 24, enc = new TextEncoder(), $ = id => document.getElementById(id);
let code = 0, pos = null, timer = null;
const URGENT = [2, 3, 4];
const STATE = {0: "Mesaj ağa verilmeyi bekliyor...", 1: "Mesaj gönderildi, onay bekleniyor...",
  2: "Mesajınız telsiz ağına iletildi.", 3: "Çok sık mesaj gönderildi veya kuyruk dolu. Biraz bekleyip tekrar deneyin.",
  4: "Mesaj ulaştırılamadı. Tekrar deneyin.", 5: "Düğüm cevap vermiyor. Tekrar deneyin."};
const SEND_TEXT = {1: "Güvende olduğumu bildir", 2: "Yardım çağrısı gönder", 3: "Yardım çağrısı gönder", 4: "Yardım çağrısı gönder",
  5: "İsteğimi gönder", 6: "Gönder"};
// Mesaj ağa iletildikten sonra yapılacaklar (durum koduna göre)
const ADVICE = {
  4: ["Yerinizden kıpırdamayın, enerjinizi koruyun.", "Bağırmak yerine borulara veya duvara vurarak ses çıkarın.", "Ağzınızı ve burnunuzu bir bezle örtün.", "Telefonun ekranını kapatıp pilinizi koruyun."],
  3: ["Kanayan yere temiz bir bezle bastırın.", "Yaralıyı mecbur kalmadıkça hareket ettirmeyin.", "Yerinizi değiştirirseniz yeni bir mesaj gönderin."],
  2: ["Güvenli bir yerdeyseniz orada bekleyin.", "Yerinizi değiştirirseniz yeni bir mesaj gönderin.", "Telefonun pilini koruyun."],
  5: ["Ekip ihtiyacınızı gördü.", "Yerinizi değiştirirseniz yeni bir mesaj gönderin."],
  1: ["Ekip güvende olduğunuzu gördü. Teşekkürler.", "Durumunuz değişirse yeni bir mesaj gönderin."],
  6: ["Yerinizi değiştirirseniz yeni bir mesaj gönderin."]};
document.querySelectorAll("#codes button").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll("#codes button").forEach(x => x.setAttribute("aria-pressed", "false"));
  b.setAttribute("aria-pressed", "true"); code = Number(b.dataset.code); check();
}));
$("minus").onclick = () => { $("people").value = Math.max(1, Number($("people").value) - 1); };
$("plus").onclick = () => { $("people").value = Math.min(255, Number($("people").value) + 1); };
function bytes() { return enc.encode($("text").value).length; }
function check() {
  const n = bytes(), left = MAX - n;
  $("count").textContent = left >= 0 ? "Kalan yer: " + left + " (Türkçe harfler 2 yer kaplar)" : "Not çok uzun, biraz kısaltın";
  $("count").classList.toggle("over", left < 0);
  $("send").disabled = !code || left < 0;
  $("send").classList.toggle("urgent", URGENT.includes(code));
  $("send").textContent = SEND_TEXT[code] || "Gönder";
  $("hint").textContent = code ? "" : "Önce durumunuzu seçin.";
}
$("text").addEventListener("input", check);
check();
// Tarayıcılar konumu yalnızca https'te verir; bu sayfa http olduğu için çoğu telefonda çalışmaz.
// Çalışmazsa düğüm kendi GPS konumunu ekler.
if (navigator.geolocation) {
  navigator.geolocation.getCurrentPosition(p => { pos = {lat: p.coords.latitude, lon: p.coords.longitude}; $("loc").textContent = "Konumunuz telefondan alındı."; }, () => {}, {timeout: 8000, maximumAge: 60000});
}
function setNet(ok, pill, msg) { $("net").className = ok ? "ok" : "warn"; $("nettext").textContent = pill; $("netmsg").textContent = msg; }
async function net() {
  try {
    const j = await (await fetch("/yol")).json();
    if (!j.stm) setNet(false, "Düğüm yok", "Düğümle bağlantı yok. Mesaj gönderilemeyebilir.");
    else if (j.yol) setNet(true, "Ağa bağlı", "");
    else setNet(false, "Ağ aranıyor", "Ağa şu an ulaşılamıyor. Mesajınız sıraya alınır, bağlantı gelince gider.");
  } catch (e) { setNet(false, "Bağlantı yok", "Wi-Fi bağlantısı kopmuş olabilir."); }
}
net(); setInterval(net, 5000);
// İlerleme: 1 gönderildi, 2 ağa verildi, 3 ağa iletildi (ilk röle onayı)
function show(cls, text, stage) {
  const out = $("out");
  out.className = cls;
  if (cls === "err") { out.textContent = text; return; }
  const bars = [1, 2, 3].map(i => '<span class="' + (i <= stage ? "on" : "") + '"></span>').join("");
  let html = '<div class="track">' + bars + '</div><div class="msg">' + (cls === "ok" ? "✓ " : "") + text + "</div>";
  if (cls === "ok") html += '<ul class="advice">' + (ADVICE[code] || []).map(a => "<li>" + a + "</li>").join("") + "</ul>";
  out.innerHTML = html;
}
function poll(seq, until) {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      const j = await (await fetch("/durum?seq=" + seq)).json();
      if (j.durum >= 2) { if (j.durum === 2) { show("ok", STATE[2], 3); $("send").textContent = "Gönderildi ✓"; } else { show("err", STATE[j.durum]); $("send").disabled = false; } return; }
      show("wait", STATE[j.durum] || STATE[0], j.durum === 1 ? 2 : 1);
    } catch (e) { show("wait", "Durum alınamadı, tekrar deneniyor...", 1); }
    if (Date.now() < until) poll(seq, until); else { show("err", "Onay gelmedi. Mesaj yine de yolda olabilir."); $("send").disabled = false; }
  }, 1500);
}
$("send").addEventListener("click", async () => {
  $("send").disabled = true; show("wait", "Gönderiliyor...", 1);
  const body = new URLSearchParams({kod: code, kisi: Number($("people").value) || 1, not: $("text").value});
  if (pos) { body.set("lat", pos.lat); body.set("lon", pos.lon); }
  try {
    const r = await fetch("/gonder", {method: "POST", body});
    const j = await r.json().catch(() => ({}));
    if (r.ok && j.ok) poll(j.seq, Date.now() + 200000);
    else { show("err", j.hata || "Gönderilemedi, tekrar deneyin."); $("send").disabled = false; }
  } catch (e) { show("err", "Düğüme ulaşılamadı. Wi-Fi bağlantısını kontrol edin."); $("send").disabled = false; }
});
</script>
</body>
</html>
)rawliteral";
