// portal_page.html dosyasından scripts/esp_sayfa.py ile üretilir; elle düzenlemeyin.
#pragma once
#include <pgmspace.h>

static const char PORTAL_PAGE[] PROGMEM = R"rawliteral(<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Afet Mesh - Durum Bildir</title>
<style>
:root{--bg:#f4f5f7;--card:#fff;--ink:#14181f;--muted:#5b6472;--line:#c9cfd9;--accent:#2a78d6;--bad:#c62f2f;--ok:#0e8a4f;--warn:#b36b00}
@media (prefers-color-scheme:dark){:root{--bg:#101318;--card:#181d25;--ink:#e8ebf0;--muted:#9aa4b2;--line:#364050;--accent:#4a98f0;--bad:#ff6b6b;--ok:#3fd08a;--warn:#f0b24a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.4 system-ui,"Segoe UI",sans-serif}
main{max-width:480px;margin:0 auto;padding:16px}
h1{font-size:21px;margin:4px 0}
p.sub{margin:0 0 12px;color:var(--muted);font-size:15px}
#net{padding:8px 12px;border-radius:10px;font-size:14px;margin-bottom:12px;background:var(--card);border:1px solid var(--line)}
#net.ok{color:var(--ok)}#net.warn{color:var(--warn)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.grid button{min-height:64px;border:2px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);font:inherit;font-weight:600}
.grid button[aria-pressed="true"]{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent) inset}
.grid button.urgent[aria-pressed="true"]{border-color:var(--bad);box-shadow:0 0 0 2px var(--bad) inset}
label{display:block;margin:16px 0 6px;font-weight:600}
input,textarea{width:100%;font:inherit;padding:12px;border:2px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink)}
.row{display:flex;gap:10px;align-items:center}
.row input{width:90px;text-align:center}
.step{width:48px;height:48px;border:2px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink);font-size:22px}
.count{font-size:14px;color:var(--muted);text-align:right}
.count.over{color:var(--bad);font-weight:600}
.send{width:100%;margin-top:18px;min-height:58px;border:0;border-radius:12px;background:var(--accent);color:#fff;font:inherit;font-weight:700;font-size:19px}
.send:disabled{opacity:.5}
.loc,.priv{margin-top:10px;font-size:14px;color:var(--muted)}
#out{margin-top:14px;padding:12px;border-radius:10px;display:none}
#out.ok{display:block;background:rgba(14,138,79,.15);color:var(--ok)}
#out.err{display:block;background:rgba(198,47,47,.15);color:var(--bad)}
#out.wait{display:block;background:rgba(42,120,214,.15)}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
</style>
</head>
<body>
<main>
  <h1>Durumunuzu bildirin</h1>
  <p class="sub">Mesajınız telsiz ağıyla kurtarma ekibine ulaşır. İnternet gerekmez. Ulaşması biraz sürebilir.</p>
  <div id="net" role="status" aria-live="polite">Ağ durumu denetleniyor...</div>

  <div class="grid" id="codes" role="group" aria-label="Durum">
    <button data-code="1" aria-pressed="false">Güvendeyim</button>
    <button data-code="2" class="urgent" aria-pressed="false">Yardım lazım</button>
    <button data-code="3" class="urgent" aria-pressed="false">Yaralı var</button>
    <button data-code="4" class="urgent" aria-pressed="false">Enkaz altındayım</button>
    <button data-code="5" aria-pressed="false">Su / yiyecek lazım</button>
    <button data-code="6" aria-pressed="false">Diğer</button>
  </div>

  <label for="people">Kaç kişisiniz?</label>
  <div class="row">
    <button type="button" class="step" id="minus" aria-label="Azalt">−</button>
    <input id="people" type="number" inputmode="numeric" min="1" max="255" value="1">
    <button type="button" class="step" id="plus" aria-label="Artır">+</button>
  </div>

  <label for="text">Kısa not (isteğe bağlı)</label>
  <textarea id="text" rows="2" placeholder="örn. 2. kat, mavi bina"></textarea>
  <div class="count" id="count">0 / 24 bayt</div>

  <div class="loc" id="loc">Konum: yakındaki ağ düğümünün konumu kullanılır (yaklaşık).</div>
  <button class="send" id="send" disabled>Gönder</button>
  <div id="out" role="status" aria-live="polite"></div>
  <p class="priv">Not: Bu Wi-Fi şifresizdir; yazdıklarınızı ve konumunuzu bu ağdaki başkaları görebilir. Telsiz ağı üzerinde mesaj şifrelenir. Acil durumda 112'yi arayın.</p>
</main>
<script>
const MAX = 24, enc = new TextEncoder(), $ = id => document.getElementById(id);
let code = 0, pos = null, timer = null;
const STATE = {0: "Mesaj ağa verilmeyi bekliyor...", 1: "Mesaj gönderildi, onay bekleniyor...",
  2: "Mesajınız kurtarma merkezine ulaştı.", 3: "Çok sık mesaj gönderildi veya kuyruk dolu. Biraz bekleyip tekrar deneyin.",
  4: "Mesaj ulaştırılamadı. Tekrar deneyin.", 5: "Düğüm cevap vermiyor. Tekrar deneyin."};
document.querySelectorAll("#codes button").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll("#codes button").forEach(x => x.setAttribute("aria-pressed", "false"));
  b.setAttribute("aria-pressed", "true"); code = Number(b.dataset.code); check();
}));
$("minus").onclick = () => { $("people").value = Math.max(1, Number($("people").value) - 1); };
$("plus").onclick = () => { $("people").value = Math.min(255, Number($("people").value) + 1); };
function bytes() { return enc.encode($("text").value).length; }
function check() {
  const n = bytes();
  $("count").textContent = n + " / " + MAX + " bayt";
  $("count").classList.toggle("over", n > MAX);
  $("send").disabled = !code || n > MAX;
}
$("text").addEventListener("input", check);
// Tarayıcılar konumu yalnızca https'te verir; bu sayfa http olduğu için çoğu telefonda çalışmaz.
// Çalışmazsa düğüm kendi GPS konumunu ekler.
if (navigator.geolocation) {
  navigator.geolocation.getCurrentPosition(p => { pos = {lat: p.coords.latitude, lon: p.coords.longitude}; $("loc").textContent = "Konum telefondan alındı."; }, () => {}, {timeout: 8000, maximumAge: 60000});
}
async function net() {
  try {
    const j = await (await fetch("/yol")).json();
    if (!j.stm) { $("net").className = "warn"; $("net").textContent = "Düğümle bağlantı yok. Mesaj gönderilemeyebilir."; }
    else if (j.yol) { $("net").className = "ok"; $("net").textContent = "Telsiz ağına bağlı."; }
    else { $("net").className = "warn"; $("net").textContent = "Ağa şu an ulaşılamıyor. Mesajınız kuyruğa alınır, bağlantı gelince gider."; }
  } catch (e) { $("net").className = "warn"; $("net").textContent = "Wi-Fi bağlantısı kopmuş olabilir."; }
}
net(); setInterval(net, 5000);
function show(cls, text) { $("out").className = cls; $("out").textContent = text; }
function poll(seq, until) {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      const j = await (await fetch("/durum?seq=" + seq)).json();
      if (j.durum >= 2) { show(j.durum === 2 ? "ok" : "err", STATE[j.durum]); if (j.durum !== 2) $("send").disabled = false; return; }
      show("wait", STATE[j.durum] || STATE[0]);
    } catch (e) { show("wait", "Durum alınamadı, tekrar deneniyor..."); }
    if (Date.now() < until) poll(seq, until); else { show("err", "Onay gelmedi. Mesaj yine de yolda olabilir."); $("send").disabled = false; }
  }, 1500);
}
$("send").addEventListener("click", async () => {
  $("send").disabled = true; show("wait", "Gönderiliyor...");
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
