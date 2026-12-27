package org.afetmesh.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Profile.init(this)
        Outbox.init(this)
        Notif.channels(this)
        enableEdgeToEdge(statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
        setContent { AfetTheme { App() } }
    }

    override fun onResume() {
        super.onResume()
        SenderService.start(this)   // bekleyen mesaj varsa aramaya devam et (ya da hemen dene)
    }
}

private enum class Tab(val label: String, val icon: ImageVector) {
    HELP("Yardım", Icons.lifebuoy), PROFILE("Bilgilerim", Icons.user), GUIDE("Rehber", Icons.book)
}

@Composable
private fun App() {
    val p = LocalPal.current
    var tab by rememberSaveable { mutableStateOf(Tab.HELP) }
    val ctx = LocalContext.current
    // Ekran açıkken 10 sn'de bir yakında Afet-Mesh ağı var mı bak
    LaunchedEffect(Unit) {
        while (true) { WifiScan.check(ctx); delay(10_000) }
    }
    Scaffold(
        containerColor = p.bg,
        bottomBar = {
            NavigationBar(containerColor = p.card) {
                Tab.entries.forEach { t ->
                    NavigationBarItem(
                        selected = tab == t, onClick = { tab = t },
                        icon = { Icon(t.icon, contentDescription = null) },
                        label = { Text(t.label, fontWeight = FontWeight.SemiBold) },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = p.accent, selectedTextColor = p.accent,
                            indicatorColor = p.accent.copy(alpha = 0.14f), unselectedIconColor = p.muted, unselectedTextColor = p.muted),
                    )
                }
            }
        },
    ) { pad ->
        Box(Modifier.padding(bottom = pad.calculateBottomPadding())) {
            when (tab) {
                Tab.HELP -> HelpScreen(onProfile = { tab = Tab.PROFILE })
                Tab.PROFILE -> ProfileScreen()
                Tab.GUIDE -> GuideScreen()
            }
        }
    }
}

// ---------- ortak parçalar ----------

@Composable
private fun Header(title: String) {
    val p = LocalPal.current
    val net by AppState.net.collectAsState()
    Box(
        Modifier.fillMaxWidth().background(Brush.linearGradient(listOf(p.top, p.top2)))
            .padding(start = 18.dp, end = 18.dp, top = 14.dp, bottom = 58.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(title, color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
            NetChip(net)
        }
    }
}

@Composable
private fun NetChip(net: NetSeen) {
    val (text, dot) = when (net) {
        NetSeen.NEARBY -> "Ağ yakında" to Color(0xFF4ADE80)
        NetSeen.NOT_NEARBY -> "Ağ görünmüyor" to Color(0xFFF5B14C)
        NetSeen.WIFI_OFF -> "Wi-Fi kapalı" to Color(0xFFFF7C70)
        NetSeen.NO_PERMISSION -> "İzin gerekli" to Color(0xFFF5B14C)
        NetSeen.UNKNOWN -> "Denetleniyor" to Color(0xFF9AA6B2)
    }
    Row(
        Modifier.clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.12f)).padding(horizontal = 11.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(8.dp).clip(CircleShape).background(dot))
        Spacer(Modifier.width(7.dp))
        Text(text, color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
    }
}

/** Başlık bandının üstüne binen kart düzeni. */
@Composable
private fun Page(title: String, content: @Composable () -> Unit) {
    val p = LocalPal.current
    Column(Modifier.fillMaxSize()) {
        // Durum çubuğunun arkası sabit koyu şerit: kaydırılan içerik saat/pil simgelerinin altına girmesin
        Box(Modifier.fillMaxWidth().background(p.top).statusBarsPadding())
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            Header(title)
            Column(Modifier.offset(y = (-44).dp).padding(horizontal = 14.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                content()
            }
        }
    }
}

@Composable
private fun Card(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val p = LocalPal.current
    Column(modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(p.card).padding(18.dp)) { content() }
}

@Composable
private fun Step(n: Int, title: String, extra: String? = null) {
    val p = LocalPal.current
    Row(Modifier.padding(top = 20.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(26.dp).clip(CircleShape).background(p.accent), contentAlignment = Alignment.Center) {
            Text("$n", color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.width(10.dp))
        Text(title, color = p.ink, fontSize = 17.sp, fontWeight = FontWeight.Bold)
        if (extra != null) { Spacer(Modifier.width(8.dp)); Text(extra, color = p.muted, fontSize = 14.sp) }
    }
}

@Composable
private fun Muted(text: String, size: Int = 15) = Text(text, color = LocalPal.current.muted, fontSize = size.sp)

@Composable
private fun PeopleStepper(value: Int, onChange: (Int) -> Unit) {
    val p = LocalPal.current
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
        StepButton("−") { onChange((value - 1).coerceAtLeast(1)) }
        Box(Modifier.padding(horizontal = 14.dp).size(width = 96.dp, height = 58.dp).clip(RoundedCornerShape(12.dp))
            .background(p.soft).border(2.dp, p.line, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
            Text("$value", color = p.ink, fontSize = 26.sp, fontWeight = FontWeight.Bold)
        }
        StepButton("+") { onChange((value + 1).coerceAtMost(255)) }
    }
}

@Composable
private fun StepButton(label: String, onClick: () -> Unit) {
    val p = LocalPal.current
    Box(Modifier.size(58.dp).clip(RoundedCornerShape(12.dp)).background(p.soft).border(2.dp, p.line, RoundedCornerShape(12.dp))
        .clickable(onClick = onClick), contentAlignment = Alignment.Center) {
        Text(label, color = p.ink, fontSize = 28.sp, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun NoteField(value: String, onChange: (String) -> Unit) {
    val p = LocalPal.current
    val left = Protocol.NOTE_MAX_BYTES - Protocol.noteBytes(value)
    OutlinedTextField(
        value = value,
        onValueChange = { v -> if (Protocol.noteBytes(v) <= Protocol.NOTE_MAX_BYTES) onChange(v) },
        placeholder = { Text("örn. 2. kat, mavi bina") },
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
        colors = OutlinedTextFieldDefaults.colors(focusedContainerColor = p.soft, unfocusedContainerColor = p.soft,
            unfocusedBorderColor = p.line, focusedBorderColor = p.accent, focusedTextColor = p.ink, unfocusedTextColor = p.ink),
    )
    Text("Kalan yer: $left (Türkçe harfler 2 yer kaplar)", color = p.muted, fontSize = 13.5.sp,
        modifier = Modifier.fillMaxWidth().padding(top = 4.dp), textAlign = androidx.compose.ui.text.style.TextAlign.End)
}

private fun clock(t: Long) = SimpleDateFormat("HH:mm", Locale("tr")).format(Date(t))

// ---------- yardım ekranı ----------

@Composable
private fun HelpScreen(onProfile: () -> Unit) {
    val p = LocalPal.current
    val ctx = LocalContext.current
    val items by Outbox.items.collectAsState()
    var selected by rememberSaveable { mutableStateOf<HelpCode?>(null) }
    var people by rememberSaveable { mutableIntStateOf(Profile.people) }
    var note by rememberSaveable { mutableStateOf(Profile.note) }
    var permTick by remember { mutableIntStateOf(0) }
    val permLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        permTick++; WifiScan.check(ctx); SenderService.start(ctx)
    }
    val missing = remember(permTick) { Perms.missing(ctx) }

    Page("Afet Mesh") {
        Card {
            Text("Durumunuzu bildirin", color = p.ink, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(4.dp))
            Muted("Mesajınız telsiz ağıyla kurtarma ekibine iletilir. İnternet gerekmez.")

            if (missing.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(p.warnBg).padding(14.dp)) {
                    Text("İzin gerekli", color = p.warn, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                    Text("Uygulamanın yakındaki Afet-Mesh ağını bulması, mesajınıza konumunuzu eklemesi ve sonucu bildirmesi için izin verin.",
                        color = p.ink, fontSize = 14.5.sp, modifier = Modifier.padding(vertical = 6.dp))
                    Button(onClick = { permLauncher.launch(Perms.wanted()) }, colors = ButtonDefaults.buttonColors(containerColor = p.warn)) {
                        Text("İzin ver", fontWeight = FontWeight.Bold)
                    }
                }
            }

            Step(1, "Durumunuz nedir?")
            Muted("Birden fazlası geçerliyse en acil olanı seçin, diğerini kısa nota yazın.", 14)
            Spacer(Modifier.height(12.dp))
            HelpCode.entries.chunked(2).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.padding(bottom = 10.dp)) {
                    row.forEach { c -> CodeButton(c, selected == c, Modifier.weight(1f)) { selected = if (selected == c) null else c } }
                }
            }

            val sel = selected
            if (sel != null) {
                Step(2, "Kaç kişisiniz?")
                PeopleStepper(people) { people = it }
                Step(3, "Kısa not", "isteğe bağlı")
                NoteField(note) { note = it }
                Spacer(Modifier.height(14.dp))
                Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(p.soft).padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.pin, null, tint = p.muted, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Muted(if (Perms.location(ctx)) "Telefonunuzun GPS konumu eklenecek." else "Konum izni yok: düğümün yaklaşık konumu kullanılır.", 14)
                }
                Spacer(Modifier.height(16.dp))
                Button(
                    onClick = {
                        Outbox.add(sel.code, people, note)
                        selected = null
                        SenderService.start(ctx)
                    },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 62.dp),
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = if (sel.urgent) p.bad else p.accent),
                ) { Text(sel.sendLabel, fontSize = 19.sp, fontWeight = FontWeight.Bold) }
                Spacer(Modifier.height(8.dp))
                Muted("Yakında düğüm yoksa mesaj telefonda bekler ve ağ görününce kendiliğinden gider.", 13)
            } else if (Profile.people == 1 && Profile.note.isEmpty()) {
                Spacer(Modifier.height(6.dp))
                TextButton(onClick = onProfile) { Text("Bilgilerinizi önceden doldurun →", color = p.accent, fontWeight = FontWeight.SemiBold) }
            }
        }

        if (items.isNotEmpty()) MessagesCard(items)

        Card {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.phone, null, tint = p.bad, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(10.dp))
                Text("Telefon çekiyorsa 112'yi de arayın.", color = p.ink, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            }
            Spacer(Modifier.height(6.dp))
            Muted("Afet-Mesh Wi-Fi'ı şifresizdir: mesajınızı o ağdaki başkaları görebilir. Telsiz ağında mesaj şifrelenir.", 13)
        }
        Spacer(Modifier.height(4.dp))
    }
}

@Composable
private fun CodeButton(c: HelpCode, pressed: Boolean, modifier: Modifier, onClick: () -> Unit) {
    val p = LocalPal.current
    val (bg, fg) = when {
        pressed && c.urgent -> p.bad to Color.White
        pressed && c.safe -> p.ok to Color.White
        pressed -> p.accent to Color.White
        c.urgent -> p.badBg to p.bad
        c.safe -> p.okBg to p.ok
        else -> p.soft to p.ink
    }
    Column(
        modifier.heightIn(min = 92.dp).clip(RoundedCornerShape(14.dp)).background(bg)
            .then(if (!pressed && !c.urgent && !c.safe) Modifier.border(2.dp, p.line, RoundedCornerShape(14.dp)) else Modifier)
            .clickable(onClick = onClick).padding(10.dp),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
    ) {
        Icon(Icons.of(c), null, tint = fg, modifier = Modifier.size(30.dp))
        Spacer(Modifier.height(6.dp))
        Text((if (pressed) "✓ " else "") + c.label, color = fg, fontSize = 16.sp, fontWeight = FontWeight.SemiBold,
            textAlign = androidx.compose.ui.text.style.TextAlign.Center)
    }
}

@Composable
private fun MessagesCard(items: List<Msg>) {
    val p = LocalPal.current
    Card {
        Text("Mesajlarım", color = p.ink, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(10.dp))
        items.take(10).forEachIndexed { i, m ->
            if (i > 0) Spacer(Modifier.height(10.dp))
            MessageRow(m, latestDelivered = i == items.indexOfFirst { it.state == MsgState.DELIVERED })
        }
    }
}

@Composable
private fun MessageRow(m: Msg, latestDelivered: Boolean) {
    val p = LocalPal.current
    val (chip, chipFg, chipBg) = when (m.state) {
        MsgState.WAITING -> Triple("Bekliyor", p.warn, p.warnBg)
        MsgState.SENDING -> Triple("Gönderiliyor", p.accent, p.accent.copy(alpha = 0.14f))
        MsgState.AT_NODE -> Triple("Düğümde", p.accent, p.accent.copy(alpha = 0.14f))
        MsgState.DELIVERED -> Triple("Ağa iletildi ✓", p.ok, p.okBg)
        MsgState.FAILED -> Triple("Gönderilemedi", p.bad, p.badBg)
    }
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(p.soft).border(1.dp, p.line, RoundedCornerShape(14.dp)).padding(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.of(m.help), null, tint = if (m.help.urgent) p.bad else p.muted, modifier = Modifier.size(22.dp))
            Spacer(Modifier.width(10.dp))
            Text(m.help.label, color = p.ink, fontSize = 17.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
            Text(chip, color = chipFg, fontSize = 13.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.clip(RoundedCornerShape(50)).background(chipBg).padding(horizontal = 10.dp, vertical = 3.dp))
        }
        Spacer(Modifier.height(4.dp))
        Muted(clock(m.createdAt) + " · " + m.people + " kişi" + (if (m.note.isNotEmpty()) " · “" + m.note + "”" else "") +
            (if (m.lat != null) " · GPS konumu var" else ""), 13)
        Text(m.detail, color = p.ink, fontSize = 14.5.sp, modifier = Modifier.padding(top = 4.dp))
        if (m.state == MsgState.DELIVERED && latestDelivered) {
            Spacer(Modifier.height(8.dp))
            Guide.after(m.help).forEach { Text("• $it", color = p.ink, fontSize = 14.5.sp, modifier = Modifier.padding(vertical = 2.dp)) }
        }
        if (m.state == MsgState.WAITING || m.state == MsgState.FAILED || m.state == MsgState.DELIVERED) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                if (m.state == MsgState.FAILED) {
                    val ctx = LocalContext.current
                    TextButton(onClick = {
                        Outbox.update(m.id) { it.copy(state = MsgState.WAITING, tries = 0, detail = "Tekrar denenecek") }
                        SenderService.start(ctx)
                    }) { Text("Tekrar dene", color = p.accent) }
                }
                TextButton(onClick = { Outbox.remove(m.id) }) {
                    Text(if (m.state == MsgState.WAITING) "İptal et" else "Sil", color = p.muted)
                }
            }
        }
    }
}

// ---------- bilgilerim ----------

@Composable
private fun ProfileScreen() {
    val p = LocalPal.current
    val ctx = LocalContext.current
    var people by remember { mutableIntStateOf(Profile.people) }
    var note by remember { mutableStateOf(Profile.note) }
    Page("Bilgilerim") {
        Card {
            Text("Afetten önce doldurun", color = p.ink, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(4.dp))
            Muted("Afet anında her mesaja kendiliğinden eklenir; yazmakla vakit kaybetmezsiniz. Bilgiler yalnızca bu telefonda durur ve yalnızca siz mesaj gönderdiğinizde düğüme gider.")
            Step(1, "Evde kaç kişisiniz?")
            PeopleStepper(people) { people = it; Profile.people = it }
            Step(2, "Kısa not", "adres, kat, sağlık durumu")
            NoteField(note) { note = it; Profile.note = it }
            Spacer(Modifier.height(6.dp))
            Muted("Örnek: \"3. kat, kalp hastası\" ya da \"Gül Sk. 12, kat 2\". Ağ çok küçük paketler taşıdığı için not 24 harfle sınırlı.", 13)
        }
        Card {
            Text("Hazırlık kontrolü", color = p.ink, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(8.dp))
            Check(Perms.location(ctx), "Konum izni (mesaja GPS konumu eklenir)")
            Check(Perms.canScan(ctx), "Yakındaki Wi-Fi ağlarını görme izni")
            Check(Perms.notifications(ctx), "Bildirim izni (mesaj ağa iletilince haber verir)")
            Spacer(Modifier.height(8.dp))
            TextButton(onClick = {
                ctx.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", ctx.packageName, null)))
            }) { Text("Uygulama izinlerini aç", color = p.accent, fontWeight = FontWeight.SemiBold) }
        }
        Spacer(Modifier.height(4.dp))
    }
}

@Composable
private fun Check(ok: Boolean, text: String) {
    val p = LocalPal.current
    Row(Modifier.padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(if (ok) "✓" else "!", color = if (ok) p.ok else p.warn, fontWeight = FontWeight.Bold, fontSize = 17.sp, modifier = Modifier.width(22.dp))
        Text(text, color = p.ink, fontSize = 15.sp)
    }
}

// ---------- rehber ----------

@Composable
private fun GuideScreen() {
    val p = LocalPal.current
    var open by rememberSaveable { mutableIntStateOf(0) }
    Page("Rehber") {
        Card {
            Text("İnternetsiz afet rehberi", color = p.ink, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(4.dp))
            Muted("Bu bilgiler telefonda kayıtlı; şebeke ve internet olmadan da açılır.")
        }
        Guide.sections.forEachIndexed { i, s ->
            Card(Modifier.clickable { open = if (open == i) -1 else i }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(s.title, color = p.ink, fontSize = 17.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    Text(if (open == i) "−" else "+", color = p.muted, fontSize = 22.sp)
                }
                if (open == i) {
                    Spacer(Modifier.height(8.dp))
                    s.items.forEach { Text("• $it", color = p.ink, fontSize = 15.5.sp, modifier = Modifier.padding(vertical = 4.dp)) }
                }
            }
        }
        Spacer(Modifier.height(4.dp))
    }
}
