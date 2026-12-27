package org.afetmesh.app

import java.net.URLEncoder

/**
 * Düğümdeki NodeMCU portalıyla konuşma biçimi (firmware/esp8266/portal/portal.ino, docs/mesaj-arayuzu.md).
 *   POST /gonder  kod, kisi, not, [lat, lon]  ->  {"ok":true,"seq":N}  ya da  {"ok":false,"hata":"..."}
 *   GET  /durum?seq=N                         ->  {"durum":0..5}
 *   GET  /yol                                 ->  {"stm":0/1,"yol":0/1,"bekleyen":N}
 * Saf Kotlin: Android'e bağlı değil, birim testiyle denetlenir.
 */
object Protocol {
    const val SSID = "Afet-Mesh"
    const val BASE = "http://192.168.4.1"
    const val NOTE_MAX_BYTES = 24          // ağ yükünün sınırı (ESP de aynı sınırla keser)
    const val CLIENT_GAP_MS = 31_000L      // ESP aynı telefondan 30 sn'de bir mesaj kabul eder

    // /durum cevabındaki durumlar
    const val ST_QUEUED = 0
    const val ST_SENT = 1
    const val ST_DELIVERED = 2
    const val ST_REJECTED = 3
    const val ST_FAILED = 4
    const val ST_NO_LINK = 5

    fun noteBytes(s: String): Int = s.toByteArray(Charsets.UTF_8).size

    /** ESP'nin yaptığı temizliğin aynısı: ayırıcı ve kontrol karakterleri boşluk olur, 24 bayta karakter bölmeden kısaltılır. */
    fun cleanNote(s: String): String {
        val sb = StringBuilder()
        for (ch in s) sb.append(if (ch < ' ' || ch == '\u007f' || ch == ',' || ch == '*' || ch == '$') ' ' else ch)
        var t = sb.toString().trim()
        while (noteBytes(t) > NOTE_MAX_BYTES) {
            t = if (t.length >= 2 && Character.isLowSurrogate(t.last())) t.dropLast(2) else t.dropLast(1)
        }
        return t.trimEnd()
    }

    fun formBody(code: Int, people: Int, note: String, lat: Double?, lon: Double?): String {
        fun enc(s: String) = URLEncoder.encode(s, "UTF-8")
        val parts = mutableListOf("kod=$code", "kisi=${people.coerceIn(1, 255)}", "not=" + enc(cleanNote(note)))
        if (lat != null && lon != null) {
            parts += "lat=" + String.format(java.util.Locale.ROOT, "%.6f", lat)
            parts += "lon=" + String.format(java.util.Locale.ROOT, "%.6f", lon)
        }
        return parts.joinToString("&")
    }

    data class SendResult(val ok: Boolean, val seq: Int?, val error: String?)

    fun parseSend(httpCode: Int, body: String): SendResult {
        val ok = Regex("\"ok\"\\s*:\\s*true").containsMatchIn(body)
        val seq = Regex("\"seq\"\\s*:\\s*(\\d+)").find(body)?.groupValues?.get(1)?.toIntOrNull()
        val err = Regex("\"hata\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"").find(body)?.groupValues?.get(1)
        return SendResult(httpCode == 200 && ok && seq != null, seq, err)
    }

    fun parseStatus(body: String): Int? =
        Regex("\"durum\"\\s*:\\s*(\\d+)").find(body)?.groupValues?.get(1)?.toIntOrNull()

    /** (STM32 düğümü canlı mı, gateway'e yol var mı) */
    fun parseRoute(body: String): Pair<Boolean, Boolean>? {
        val stm = Regex("\"stm\"\\s*:\\s*(\\d)").find(body)?.groupValues?.get(1) ?: return null
        val yol = Regex("\"yol\"\\s*:\\s*(\\d)").find(body)?.groupValues?.get(1) ?: return null
        return (stm == "1") to (yol == "1")
    }
}

/** Durum kodları portalla aynı; ekranda acil olanlar önce gelir. */
enum class HelpCode(val code: Int, val label: String, val sendLabel: String, val urgent: Boolean, val safe: Boolean = false) {
    ENKAZ(4, "Enkaz altındayım", "Yardım çağrısı gönder", true),
    YARALI(3, "Yaralı var", "Yardım çağrısı gönder", true),
    YARDIM(2, "Yardım lazım", "Yardım çağrısı gönder", true),
    SU(5, "Su / yiyecek lazım", "İsteğimi gönder", false),
    GUVENDE(1, "Güvendeyim", "Güvende olduğumu bildir", false, safe = true),
    DIGER(6, "Diğer", "Gönder", false);

    companion object {
        fun of(code: Int) = entries.firstOrNull { it.code == code } ?: DIGER
    }
}
