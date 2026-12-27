package org.afetmesh.app

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.dp

/** Panel ve portal ile aynı renkler (gateway/dashboard/static/style.css). */
data class Palette(
    val bg: Color, val card: Color, val ink: Color, val muted: Color, val line: Color, val soft: Color,
    val accent: Color, val bad: Color, val badBg: Color, val ok: Color, val okBg: Color, val warn: Color, val warnBg: Color,
    val top: Color, val top2: Color,
)

val LightPal = Palette(
    bg = Color(0xFFEEF1F4), card = Color.White, ink = Color(0xFF18212B), muted = Color(0xFF647080), line = Color(0xFFDFE4EA),
    soft = Color(0xFFF5F7F9), accent = Color(0xFF2563A8), bad = Color(0xFFC0352B), badBg = Color(0xFFFCE8E6),
    ok = Color(0xFF17824F), okBg = Color(0xFFE3F4EB), warn = Color(0xFFA46300), warnBg = Color(0xFFFCF1DC),
    top = Color(0xFF16232F), top2 = Color(0xFF1F3346),
)
val DarkPal = Palette(
    bg = Color(0xFF0F1418), card = Color(0xFF171E24), ink = Color(0xFFE7EBEF), muted = Color(0xFF9AA6B2), line = Color(0xFF2A343E),
    soft = Color(0xFF1D252D), accent = Color(0xFF6EA8E8), bad = Color(0xFFFF7C70), badBg = Color(0xFF3A1C1A),
    ok = Color(0xFF56C48A), okBg = Color(0xFF15301F), warn = Color(0xFFE6B35C), warnBg = Color(0xFF33281A),
    top = Color(0xFF0B1116), top2 = Color(0xFF131C24),
)

val LocalPal = staticCompositionLocalOf { LightPal }

@Composable
fun AfetTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val p = if (dark) DarkPal else LightPal
    val scheme = if (dark)
        darkColorScheme(primary = p.accent, background = p.bg, surface = p.card, onSurface = p.ink, onBackground = p.ink, error = p.bad)
    else
        lightColorScheme(primary = p.accent, background = p.bg, surface = p.card, onSurface = p.ink, onBackground = p.ink, error = p.bad)
    CompositionLocalProvider(LocalPal provides p) { MaterialTheme(colorScheme = scheme, content = content) }
}

/** Portal ve paneldeki çizgi simgeler (24x24, SVG yol verisi). */
object Icons {
    private fun icon(name: String, vararg paths: String): ImageVector {
        val b = ImageVector.Builder(name = name, defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
        for (d in paths) {
            b.addPath(
                pathData = PathParser().parsePathString(d).toNodes(),
                fill = null, stroke = SolidColor(Color.Black), strokeLineWidth = 2f,
                strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round,
            )
        }
        return b.build()
    }

    val building = icon("enkaz", "M4 21V8l8-5 8 5v13", "M3 21h18M9 21v-6h6v6", "m14 9-3 3 2 1-2 3")
    val medical = icon("yarali", "M7 3h10a4 4 0 0 1 4 4v10a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V7a4 4 0 0 1 4-4z", "M12 8v8M8 12h8")
    val lifebuoy = icon("yardim", "M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0", "M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0",
        "M5.6 5.6l3.6 3.6M14.8 14.8l3.6 3.6M18.4 5.6l-3.6 3.6M9.2 14.8l-3.6 3.6")
    val droplet = icon("su", "M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z")
    val safe = icon("guvende", "M12 3L4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z", "M8.5 12l2.5 2.5 4.5-5")
    val message = icon("diger", "M4 5h16v11H8l-4 4z")
    val user = icon("bilgilerim", "M8 8a4 4 0 1 0 8 0a4 4 0 1 0-8 0", "M4 21a8 8 0 0 1 16 0")
    val book = icon("rehber", "M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4z", "M20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z")
    val pin = icon("konum", "M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z", "M9.5 9.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0")
    val wifi = icon("wifi", "M2 8.5a15 15 0 0 1 20 0", "M5 12a10 10 0 0 1 14 0", "M8.5 15.5a5 5 0 0 1 7 0", "M12 19h.01")
    val phone = icon("telefon", "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2")

    fun of(c: HelpCode) = when (c) {
        HelpCode.ENKAZ -> building
        HelpCode.YARALI -> medical
        HelpCode.YARDIM -> lifebuoy
        HelpCode.SU -> droplet
        HelpCode.GUVENDE -> safe
        HelpCode.DIGER -> message
    }
}
