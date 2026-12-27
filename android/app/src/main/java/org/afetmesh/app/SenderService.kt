package org.afetmesh.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.Manifest
import android.content.pm.PackageManager
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.Network
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import java.io.IOException

/**
 * Bekleyen mesaj varken çalışır: Afet-Mesh ağını arar, görünce bağlanır, mesajı düğüme verir,
 * "telsiz ağına iletildi" onayını bekler (bu onay ilk röle düğümünden gelir, ekipten değil). Bekleyen mesaj kalmayınca kendini kapatır.
 */
class SenderService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private var job: Job? = null
    private val poke = Channel<Unit>(Channel.CONFLATED)
    private var lastSendAt = 0L

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        Profile.init(this)
        Outbox.init(this)
        Notif.channels(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        // Android 14+: ekran kapalıyken konum alabilmek için servis "location" türünü de taşımalı.
        // Konum izni yoksa bu tür istenemez (SecurityException); o zaman yalnız connectedDevice ile çalışır.
        val locOk = ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED ||
            ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val base = ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
        val note = Notif.ongoing(this, "Afet-Mesh ağı aranıyor")
        val ok = (locOk && runCatching {
            ServiceCompat.startForeground(this, Notif.ID_ONGOING, note, base or ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        }.isSuccess) || runCatching {
            ServiceCompat.startForeground(this, Notif.ID_ONGOING, note, base)
        }.isSuccess
        if (!ok) { stopSelf(); return START_NOT_STICKY }
        if (job?.isActive == true) poke.trySend(Unit)
        else job = scope.launch {
            runCatching { loop() }
            ServiceCompat.stopForeground(this@SenderService, ServiceCompat.STOP_FOREGROUND_REMOVE)
            stopSelf()
        }
        return START_STICKY
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    /** Bekleme: süre dolana ya da uygulama "şimdi dene" diyene kadar. */
    private suspend fun nap(ms: Long) { withTimeoutOrNull(ms) { poke.receive() } }

    private suspend fun loop() {
        val link = MeshLink(this)
        while (Outbox.hasWork()) {
            val msg = Outbox.next() ?: break
            when (WifiScan.check(this)) {
                NetSeen.WIFI_OFF -> { status(msg, "Wi-Fi kapalı: mesajın gitmesi için Wi-Fi'ı açın"); nap(15_000); continue }
                NetSeen.NOT_NEARBY -> { status(msg, "Afet-Mesh ağı bekleniyor (yakında düğüm yok)"); nap(15_000); continue }
                else -> {}   // görünüyor ya da izin yok (tarama yapılamıyor): bağlanmayı yine de dene
            }
            val wait = lastSendAt + Protocol.CLIENT_GAP_MS - System.currentTimeMillis()
            if (wait > 0) nap(wait)

            // Konumu mesaj oluşturulduğunda değil, gönderirken alıyoruz: kişi yer değiştirmiş olabilir
            Outbox.update(msg.id) { it.copy(state = MsgState.SENDING, detail = "Konum alınıyor") }
            Locator.current(this)?.let { loc -> Outbox.update(msg.id) { it.copy(lat = loc.latitude, lon = loc.longitude) } }

            Outbox.update(msg.id) { it.copy(detail = "Afet-Mesh ağına bağlanılıyor", tries = it.tries + 1) }
            Notif.show(this, Notif.ID_FOUND, "Afet-Mesh ağı bulundu", "Mesajınız gönderiliyor. Bağlantı onayı sorulursa \"Bağlan\"a basın.", high = true)
            val net = link.connect()
            if (net == null) {
                retry(msg.id, "Ağa bağlanılamadı, tekrar denenecek")
                nap(20_000)
                continue
            }
            try {
                deliver(link, net, msg.id)
            } finally {
                link.release()
                lastSendAt = System.currentTimeMillis()
                Notif.cancel(this, Notif.ID_FOUND)
            }
        }
    }

    private fun status(msg: Msg, text: String) {
        if (msg.detail != text) Outbox.update(msg.id) { it.copy(detail = text) }
        Notif.show(this, Notif.ID_ONGOING, "Mesajınız bekliyor", text, ongoing = true)
    }

    /** Deneme hakkı bittiyse HATA, yoksa tekrar sıraya. */
    private fun retry(id: Long, text: String) {
        Outbox.update(id) {
            if (it.tries >= Outbox.MAX_TRIES) it.copy(state = MsgState.FAILED, detail = "Gönderilemedi: $text")
            else it.copy(state = MsgState.WAITING, detail = text)
        }
    }

    private suspend fun deliver(link: MeshLink, net: Network, id: Long) {
        delay(700)  // ağ yeni açıldı; ilk paket kaybolmasın
        repeat(4) {
            val m = Outbox.get(id) ?: return
            val (code, body) = try {
                link.http(net, "POST", "/gonder", Protocol.formBody(m.code, m.people, m.note, m.lat, m.lon))
            } catch (e: IOException) {
                retry(id, "Bağlantı koptu, tekrar denenecek"); return
            }
            val r = Protocol.parseSend(code, body)
            if (r.ok && r.seq != null) { follow(link, net, id, r.seq); return }
            when (code) {
                429 -> { Outbox.update(id) { it.copy(detail = "Düğüm 30 sn bekletiyor") }; delay(Protocol.CLIENT_GAP_MS) }
                503 -> { Outbox.update(id) { it.copy(detail = "Düğüm meşgul, tekrar deneniyor") }; delay(5_000) }
                422 -> { Outbox.update(id) { it.copy(state = MsgState.FAILED, detail = r.error ?: "Düğüm mesajı kabul etmedi") }; return }
                else -> { retry(id, r.error ?: "Düğüm beklenmeyen cevap verdi ($code)"); return }
            }
        }
        retry(id, "Düğüm şu an mesaj almıyor, tekrar denenecek")
    }

    /** Düğüm mesajı aldı; ağ üzerinden gateway'e ulaşmasını izle. */
    private suspend fun follow(link: MeshLink, net: Network, id: Long, seq: Int) {
        Outbox.update(id) { it.copy(state = MsgState.AT_NODE, seq = seq, detail = "Düğüme verildi, ağa iletiliyor") }
        val until = System.currentTimeMillis() + 180_000
        while (System.currentTimeMillis() < until) {
            delay(1_500)
            val st = try { Protocol.parseStatus(link.http(net, "GET", "/durum?seq=$seq").second) } catch (e: IOException) { null }
            when (st) {
                Protocol.ST_DELIVERED -> {
                    Outbox.update(id) { it.copy(state = MsgState.DELIVERED, detail = "Telsiz ağına iletildi; düğümler mesajı ekibe doğru aktarıyor") }
                    Notif.show(this, Notif.ID_RESULT, "Mesajınız ağa iletildi ✓", "Telsiz ağı mesajınızı aldı ve ekibe doğru aktarıyor.", high = true)
                    return
                }
                Protocol.ST_SENT -> Outbox.update(id) { it.copy(detail = "Ağa gönderildi, onay bekleniyor") }
                Protocol.ST_REJECTED -> { retry(id, "Düğümün sırası dolu, tekrar denenecek"); return }
                Protocol.ST_FAILED -> { retry(id, "Ulaştırılamadı, tekrar denenecek"); return }
                Protocol.ST_NO_LINK -> { retry(id, "Düğüm cevap vermiyor, tekrar denenecek"); return }
            }
        }
        // Mesaj düğümde; düğüm göndermeye devam eder. Telefonu bekletmeye gerek yok.
        Outbox.update(id) { it.copy(detail = "Düğüme verildi; ağ onayı henüz gelmedi, düğüm göndermeye devam ediyor") }
    }

    companion object {
        fun start(ctx: Context) {
            if (Outbox.hasWork()) runCatching { ContextCompat.startForegroundService(ctx, Intent(ctx, SenderService::class.java)) }
        }
    }
}

object Notif {
    const val ID_ONGOING = 1
    const val ID_FOUND = 2
    const val ID_RESULT = 3
    private const val CH_LOW = "durum"
    private const val CH_HIGH = "sonuc"

    fun channels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CH_LOW, "Gönderim durumu", NotificationManager.IMPORTANCE_LOW))
        nm.createNotificationChannel(NotificationChannel(CH_HIGH, "Ağ bulundu ve mesaj iletildi", NotificationManager.IMPORTANCE_HIGH))
    }

    private fun open(ctx: Context) = PendingIntent.getActivity(
        ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    fun ongoing(ctx: Context, text: String): Notification =
        NotificationCompat.Builder(ctx, CH_LOW).setSmallIcon(R.drawable.ic_stat)
            .setContentTitle("Mesajınız bekliyor").setContentText(text)
            .setOngoing(true).setContentIntent(open(ctx)).build()

    fun show(ctx: Context, id: Int, title: String, text: String, high: Boolean = false, ongoing: Boolean = false) {
        if (!Perms.notifications(ctx)) return
        val n = NotificationCompat.Builder(ctx, if (high) CH_HIGH else CH_LOW).setSmallIcon(R.drawable.ic_stat)
            .setContentTitle(title).setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setOngoing(ongoing).setAutoCancel(!ongoing).setContentIntent(open(ctx))
            .setPriority(if (high) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_LOW).build()
        runCatching { ctx.getSystemService(NotificationManager::class.java).notify(id, n) }
    }

    fun cancel(ctx: Context, id: Int) = ctx.getSystemService(NotificationManager::class.java).cancel(id)
}
