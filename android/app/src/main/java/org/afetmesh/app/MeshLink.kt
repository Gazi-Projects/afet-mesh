package org.afetmesh.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.wifi.WifiManager
import android.net.wifi.WifiNetworkSpecifier
import android.os.Build
import android.os.CancellationSignal
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.net.HttpURLConnection
import java.net.URL
import kotlin.coroutines.resume

/** Yakında Afet-Mesh ağı var mı (ekrandaki gösterge için). */
enum class NetSeen { UNKNOWN, NEARBY, NOT_NEARBY, WIFI_OFF, NO_PERMISSION }

object AppState {
    val net = MutableStateFlow(NetSeen.UNKNOWN)
}

object WifiScan {
    /** Son tarama sonuçlarında Afet-Mesh görünüyor mu. Tarama Android tarafından sınırlanır; sistem taramaları da sonucu tazeler. */
    @SuppressLint("MissingPermission")
    fun check(ctx: Context, requestScan: Boolean = true): NetSeen {
        val wm = ctx.applicationContext.getSystemService(WifiManager::class.java) ?: return NetSeen.UNKNOWN
        if (!wm.isWifiEnabled) return NetSeen.WIFI_OFF.also { AppState.net.value = it }
        if (!Perms.canScan(ctx)) return NetSeen.NO_PERMISSION.also { AppState.net.value = it }
        @Suppress("DEPRECATION")
        if (requestScan) runCatching { wm.startScan() }
        val seen = try {
            @Suppress("DEPRECATION")
            wm.scanResults.any { it.SSID == Protocol.SSID }
        } catch (e: SecurityException) {
            return NetSeen.NO_PERMISSION.also { AppState.net.value = it }
        }
        return (if (seen) NetSeen.NEARBY else NetSeen.NOT_NEARBY).also { AppState.net.value = it }
    }
}

object Perms {
    fun has(ctx: Context, p: String) = ContextCompat.checkSelfPermission(ctx, p) == PackageManager.PERMISSION_GRANTED
    fun location(ctx: Context) = has(ctx, Manifest.permission.ACCESS_FINE_LOCATION)
    fun canScan(ctx: Context) =
        if (Build.VERSION.SDK_INT >= 33) has(ctx, Manifest.permission.NEARBY_WIFI_DEVICES) else location(ctx)
    fun notifications(ctx: Context) =
        Build.VERSION.SDK_INT < 33 || has(ctx, Manifest.permission.POST_NOTIFICATIONS)

    /** Uygulamanın istediği izinler (sürüme göre). */
    fun wanted(): Array<String> = buildList {
        add(Manifest.permission.ACCESS_FINE_LOCATION)
        add(Manifest.permission.ACCESS_COARSE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) {
            add(Manifest.permission.NEARBY_WIFI_DEVICES)
            add(Manifest.permission.POST_NOTIFICATIONS)
        }
    }.toTypedArray()

    fun missing(ctx: Context) = wanted().filterNot { has(ctx, it) || it == Manifest.permission.ACCESS_COARSE_LOCATION }
}

/**
 * Afet-Mesh ağına uygulama içinden bağlanır (Android 10+: WifiNetworkSpecifier).
 * Bağlantı yalnızca bu uygulamanın isteklerine açılır; telefonun interneti (varsa) bozulmaz.
 * Android ilk bağlantıda kullanıcıdan bir kez onay ister ("Bağlan").
 */
class MeshLink(ctx: Context) {
    private val cm = ctx.applicationContext.getSystemService(ConnectivityManager::class.java)
    private var callback: ConnectivityManager.NetworkCallback? = null

    suspend fun connect(timeoutMs: Int = 45_000): Network? = suspendCancellableCoroutine { cont ->
        val spec = WifiNetworkSpecifier.Builder().setSsid(Protocol.SSID).build()
        val req = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .setNetworkSpecifier(spec)
            .build()
        val cb = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) { if (cont.isActive) cont.resume(network) }
            override fun onUnavailable() { if (cont.isActive) cont.resume(null) }
        }
        callback = cb
        try {
            cm.requestNetwork(req, cb, timeoutMs)
        } catch (e: Exception) {
            callback = null
            if (cont.isActive) cont.resume(null)
        }
        cont.invokeOnCancellation { release() }
    }

    fun release() {
        callback?.let { runCatching { cm.unregisterNetworkCallback(it) } }
        callback = null
    }

    /** Ağa bağlı bir HTTP isteği. Dönüş: (HTTP kodu, gövde). Bağlantı hatasında istisna fırlatır. */
    suspend fun http(network: Network, method: String, path: String, body: String? = null): Pair<Int, String> =
        withContext(Dispatchers.IO) {
            val c = network.openConnection(URL(Protocol.BASE + path)) as HttpURLConnection
            try {
                c.connectTimeout = 6_000
                c.readTimeout = 8_000
                c.requestMethod = method
                c.instanceFollowRedirects = false
                c.useCaches = false
                if (body != null) {
                    c.doOutput = true
                    c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=utf-8")
                    c.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
                }
                val code = c.responseCode
                val stream = if (code >= 400) c.errorStream else c.inputStream
                code to (stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: "")
            } finally {
                c.disconnect()
            }
        }
}

/** Telefonun GPS'inden konum. İnternet gerekmez; ilk konum açık havada 1-2 dk sürebilir. */
object Locator {
    private const val FRESH_MS = 2 * 60_000L
    private const val USABLE_MS = 30 * 60_000L

    @SuppressLint("MissingPermission")
    suspend fun current(ctx: Context, timeoutMs: Long = 20_000): Location? {
        if (!Perms.location(ctx)) return null
        val lm = ctx.getSystemService(LocationManager::class.java) ?: return null
        val last = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER, LocationManager.FUSED_PROVIDER)
            .mapNotNull { p -> runCatching { lm.getLastKnownLocation(p) }.getOrNull() }
            .maxByOrNull { it.time }
        val age = { l: Location -> System.currentTimeMillis() - l.time }
        if (last != null && age(last) < FRESH_MS) return last
        if (!runCatching { lm.isProviderEnabled(LocationManager.GPS_PROVIDER) }.getOrDefault(false)) {
            return last?.takeIf { age(it) < USABLE_MS }
        }
        val fresh = withTimeoutOrNull(timeoutMs) {
            suspendCancellableCoroutine<Location?> { cont ->
                val cs = CancellationSignal()
                LocationManagerCompat.getCurrentLocation(lm, LocationManager.GPS_PROVIDER, cs, ContextCompat.getMainExecutor(ctx)) {
                    if (cont.isActive) cont.resume(it)
                }
                cont.invokeOnCancellation { cs.cancel() }
            }
        }
        return fresh ?: last?.takeIf { age(it) < USABLE_MS }
    }
}
