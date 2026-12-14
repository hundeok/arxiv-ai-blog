package com.hundeok.arxivdesk.theme

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

enum class AppThemeMode(val prefKey: String, val label: String) {
    SYSTEM("system", "시스템"),
    LIGHT("light", "에디토리얼 라이트"),
    DARK("dark", "OLED 다크");

    companion object {
        fun fromKey(key: String?): AppThemeMode =
            entries.firstOrNull { it.prefKey == key } ?: LIGHT
    }
}

@Immutable
data class DeskPalette(
    val isDark: Boolean,
    val paper: Color,
    val card: Color,
    val elevated: Color,
    val ink: Color,
    val muted: Color,
    val border: Color,
    val strongBorder: Color,
    val subtleBorder: Color,
    val yellow: Color,
    val coral: Color,
    val indigo: Color,
    val mint: Color,
    val blue: Color,
    val onAccent: Color,
    val healthy: Color,
    val dockSurface: Color,
)

val LightDeskPalette = DeskPalette(
    isDark = false,
    paper = Color(0xFFF5F1E8),
    card = Color(0xFFFFFDF8),
    elevated = Color(0xFFF1ECE0),
    ink = Color(0xFF141726),
    muted = Color(0xFF626678),
    border = Color(0x21141726),
    strongBorder = Color(0xFF141726),
    subtleBorder = Color(0x17141726),
    yellow = Color(0xFFFFE949),
    coral = Color(0xFFFF7069),
    indigo = Color(0xFF5646B3),
    mint = Color(0xFFC6EEDB),
    blue = Color(0xFFB9C8FF),
    onAccent = Color(0xFF141726),
    healthy = Color(0xFF22C55E),
    dockSurface = Color(0xEBFAF6EE),
)

val DarkDeskPalette = DeskPalette(
    isDark = true,
    paper = Color(0xFF07090E),
    card = Color(0xFF121520),
    elevated = Color(0xFF1A1E2D),
    ink = Color(0xFFF7F3EA),
    muted = Color(0xFF8F97AC),
    border = Color(0x1CFFFFFF),
    strongBorder = Color(0x2EFFFFFF),
    subtleBorder = Color(0x14FFFFFF),
    yellow = Color(0xFFF6DA52),
    coral = Color(0xFFFF7069),
    indigo = Color(0xFFA89BFF),
    mint = Color(0xFF204839),
    blue = Color(0xFF7E94E6),
    onAccent = Color(0xFF141726),
    healthy = Color(0xFF22C55E),
    dockSurface = Color(0xED171B28),
)

val LocalDeskPalette = staticCompositionLocalOf { LightDeskPalette }

@Composable
fun ArXivDeskTheme(
    darkTheme: Boolean,
    content: @Composable () -> Unit,
) {
    val palette = if (darkTheme) DarkDeskPalette else LightDeskPalette
    val colorScheme = if (darkTheme) {
        darkColorScheme(
            primary = palette.yellow,
            onPrimary = palette.onAccent,
            secondary = palette.indigo,
            background = palette.paper,
            surface = palette.card,
            onBackground = palette.ink,
            onSurface = palette.ink,
        )
    } else {
        lightColorScheme(
            primary = palette.yellow,
            onPrimary = palette.onAccent,
            secondary = palette.indigo,
            background = palette.paper,
            surface = palette.card,
            onBackground = palette.ink,
            onSurface = palette.ink,
        )
    }

    CompositionLocalProvider(LocalDeskPalette provides palette) {
        MaterialTheme(
            colorScheme = colorScheme,
            content = content,
        )
    }
}

@Composable
fun EditorialCard(
    modifier: Modifier = Modifier,
    backgroundColor: Color? = null,
    cornerRadius: Dp = 18.dp,
    contentPadding: Dp = 18.dp,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val palette = LocalDeskPalette.current
    val shape = RoundedCornerShape(cornerRadius)
    val bg = backgroundColor ?: palette.card
    val border = BorderStroke(1.dp, palette.border)
    if (onClick != null) {
        Surface(
            onClick = onClick,
            modifier = modifier,
            shape = shape,
            color = bg,
            border = border,
            shadowElevation = if (palette.isDark) 0.dp else 2.dp,
        ) {
            Column(modifier = Modifier.padding(contentPadding), content = content)
        }
    } else {
        Surface(
            modifier = modifier,
            shape = shape,
            color = bg,
            border = border,
            shadowElevation = if (palette.isDark) 0.dp else 2.dp,
        ) {
            Column(modifier = Modifier.padding(contentPadding), content = content)
        }
    }
}

@Composable
fun BrandSeal(size: Dp = 36.dp) {
    val palette = LocalDeskPalette.current
    Box(
        modifier = Modifier
            .size(size)
            .clip(CircleShape)
            .background(palette.yellow)
            .border(1.8.dp, palette.onAccent, CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = "A",
            fontFamily = FontFamily.Serif,
            fontWeight = FontWeight.Black,
            fontSize = (size.value * 0.54f).sp,
            color = palette.onAccent,
        )
    }
}

@Composable
fun LivePulseDot(color: Color = Color(0xFF22C55E), size: Dp = 8.dp) {
    val transition = rememberInfiniteTransition(label = "live_pulse")
    val pulse by transition.animateFloat(
        initialValue = 1f,
        targetValue = 1.65f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1500, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "pulse_scale",
    )
    Box(modifier = Modifier.size(size * 2), contentAlignment = Alignment.Center) {
        Box(
            modifier = Modifier
                .size(size)
                .scale(pulse)
                .clip(CircleShape)
                .background(color.copy(alpha = (1.7f - pulse).coerceIn(0f, 0.4f)))
        )
        Box(
            modifier = Modifier
                .size(size)
                .clip(CircleShape)
                .background(color)
        )
    }
}
