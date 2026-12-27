package org.afetmesh.app

import android.content.Context
import android.content.SharedPreferences
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONArray
import org.json.JSONObject

/** Afetten önce doldurulan bilgiler. Yalnızca telefonda durur; yalnızca mesaj gönderilirken düğüme gider. */
object Profile {
    private lateinit var prefs: SharedPreferences

    fun init(ctx: Context) {
        if (!::prefs.isInitialized) prefs = ctx.applicationContext.getSharedPreferences("profil", Context.MODE_PRIVATE)
    }

    var people: Int
        get() = prefs.getInt("kisi", 1)
        set(v) = prefs.edit().putInt("kisi", v.coerceIn(1, 255)).apply()

    var note: String
        get() = prefs.getString("not", "") ?: ""
        set(v) = prefs.edit().putString("not", Protocol.cleanNote(v)).apply()
}

enum class MsgState { WAITING, SENDING, AT_NODE, DELIVERED, FAILED }

data class Msg(
    val id: Long,
    val code: Int,
    val people: Int,
    val note: String,
    val lat: Double? = null,
    val lon: Double? = null,
    val createdAt: Long,
    val state: MsgState = MsgState.WAITING,
    val detail: String = "Afet-Mesh ağı bekleniyor",
    val seq: Int? = null,
    val tries: Int = 0,
    val updatedAt: Long = createdAt,
) {
    val help get() = HelpCode.of(code)

    fun toJson(): JSONObject = JSONObject().apply {
        put("id", id); put("code", code); put("people", people); put("note", note)
        if (lat != null && lon != null) { put("lat", lat); put("lon", lon) }
        put("createdAt", createdAt); put("state", state.name); put("detail", detail)
        if (seq != null) put("seq", seq)
        put("tries", tries); put("updatedAt", updatedAt)
    }

    companion object {
        fun fromJson(o: JSONObject) = Msg(
            id = o.getLong("id"), code = o.getInt("code"), people = o.getInt("people"), note = o.optString("note"),
            lat = if (o.has("lat")) o.getDouble("lat") else null, lon = if (o.has("lon")) o.getDouble("lon") else null,
            createdAt = o.getLong("createdAt"),
            state = runCatching { MsgState.valueOf(o.getString("state")) }.getOrDefault(MsgState.WAITING),
            detail = o.optString("detail"), seq = if (o.has("seq")) o.getInt("seq") else null,
            tries = o.optInt("tries"), updatedAt = o.optLong("updatedAt", o.getLong("createdAt")),
        )
    }
}

/**
 * Gönderilecek ve gönderilmiş mesajlar. Telefon kapanıp açılsa da durur.
 * Düğüm menzilde değilse mesaj WAITING kalır; SenderService ağı görünce gönderir.
 */
object Outbox {
    const val MAX_TRIES = 6
    private lateinit var prefs: SharedPreferences
    private val _items = MutableStateFlow<List<Msg>>(emptyList())
    val items: StateFlow<List<Msg>> = _items

    fun init(ctx: Context) {
        if (::prefs.isInitialized) return
        prefs = ctx.applicationContext.getSharedPreferences("mesajlar", Context.MODE_PRIVATE)
        val arr = runCatching { JSONArray(prefs.getString("liste", "[]")) }.getOrDefault(JSONArray())
        val list = (0 until arr.length()).mapNotNull { runCatching { Msg.fromJson(arr.getJSONObject(it)) }.getOrNull() }
        // Uygulama gönderirken kapandıysa yarım kalan mesaj yeniden sıraya girer
        _items.value = list.map { if (it.state == MsgState.SENDING) it.copy(state = MsgState.WAITING, detail = "Tekrar denenecek") else it }
    }

    @Synchronized
    private fun save(list: List<Msg>) {
        _items.value = list
        val arr = JSONArray()
        list.forEach { arr.put(it.toJson()) }
        prefs.edit().putString("liste", arr.toString()).apply()
    }

    @Synchronized
    fun add(code: Int, people: Int, note: String): Msg {
        val now = System.currentTimeMillis()
        val m = Msg(id = now, code = code, people = people, note = Protocol.cleanNote(note), createdAt = now)
        save(listOf(m) + _items.value)
        return m
    }

    @Synchronized
    fun update(id: Long, f: (Msg) -> Msg) {
        save(_items.value.map { if (it.id == id) f(it).copy(updatedAt = System.currentTimeMillis()) else it })
    }

    fun get(id: Long): Msg? = _items.value.firstOrNull { it.id == id }

    @Synchronized
    fun remove(id: Long) = save(_items.value.filterNot { it.id == id })

    /** En eski bekleyen mesaj önce gider. */
    fun next(): Msg? = _items.value.filter { it.state == MsgState.WAITING }.minByOrNull { it.createdAt }

    fun hasWork(): Boolean = _items.value.any { it.state == MsgState.WAITING || it.state == MsgState.SENDING }
}
