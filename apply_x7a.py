from pathlib import Path

def replace(path, old, new):
    p = Path(path)
    s = p.read_text()
    assert s.count(old) == 1, f"Unexpected source: {path}: {old[:80]}"
    p.write_text(s.replace(old, new, 1))

def add(path, text):
    p = Path(path)
    assert not p.exists()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)

replace("shared/kotlin/app/absentmotion/library/AppSettings.kt",
    "previewQualityState ?: if (lighterPreview && app.absentmotion.platform.PlatformFeatures.desktop) PreviewQuality.Half",
    "previewQualityState ?: if (lighterPreview) PreviewQuality.Half")
p = Path("shared/kotlin/app/absentmotion/ui/editor/Preview.kt")
s = p.read_text()
start = s.index("    var playDivisor by remember { mutableIntStateOf(1) }")
end = s.index("    val quality = 1f / divisor", start)
assert "slow >= 4" in s[start:end] and "PreviewQuality.Quarter" in s[start:end]
s = s[:start] + """    val mobilePerformance = !app.absentmotion.platform.PlatformFeatures.desktop && state.settings.lighterPreview
    val chosenDivisor = state.settings.previewQuality.divisor
    var playDivisor by remember { mutableIntStateOf(1) }
    LaunchedEffect(state.playing, mobilePerformance, chosenDivisor, state.scene.fps) {
        if (mobilePerformance) {
            val adaptive = app.absentmotion.engine.AdaptivePreview(chosenDivisor, state.scene.fps)
            playDivisor = if (state.playing) adaptive.divisor else 1
            var seen = state.engine.renders
            while (state.playing) {
                kotlinx.coroutines.delay(120)
                val now = state.engine.renders
                if (now == seen) continue
                seen = now
                playDivisor = adaptive.sample(state.engine.lastRenderMs)
            }
        } else {
            playDivisor = 1
            var slow = 0
            var seen = state.engine.renders
            while (state.playing) {
                kotlinx.coroutines.delay(250)
                val now = state.engine.renders
                if (now == seen) continue
                seen = now
                val budget = 2000.0 / state.scene.fps.coerceAtLeast(1)
                val last = state.engine.lastRenderMs
                slow = if (last > budget) slow + 1 else 0
                if (slow >= 4 && playDivisor < PreviewQuality.Quarter.divisor) { playDivisor *= 2; slow = 0 }
            }
        }
    }
    val divisor = when {
        mobilePerformance && state.playing -> maxOf(chosenDivisor, 2, playDivisor)
        mobilePerformance && gesture != IDLE && !fixedView && state.drawing == null -> maxOf(chosenDivisor, 4)
        state.settings.quickerWhileMoving && (state.playing || gesture != IDLE) -> PreviewQuality.Quarter.divisor
        state.playing -> maxOf(chosenDivisor, playDivisor)
        else -> chosenDivisor
    }
""" + s[end:]
p.write_text(s)
add("shared/kotlin/app/absentmotion/engine/AdaptivePreview.kt", """package app.absentmotion.engine

internal class AdaptivePreview(preferredDivisor: Int, fps: Int) {
    private val frameMs = 1000.0 / fps.coerceAtLeast(1)
    var divisor: Int = maxOf(2, preferredDivisor).coerceAtMost(8)
        private set
    private var slow = 0
    private var settle = 0

    fun sample(renderMs: Double): Int {
        if (!renderMs.isFinite() || renderMs <= 0.0 || divisor >= 8) return divisor
        if (settle > 0) {
            settle--
            return divisor
        }
        slow = if (renderMs > frameMs * 0.9) slow + 1 else 0
        if (renderMs > frameMs * 2.5 || slow >= 2) {
            divisor = (divisor * 2).coerceAtMost(8)
            slow = 0
            settle = 2
        }
        return divisor
    }
}
""")
replace("shared/kotlin/app/absentmotion/editor/PreviewCache.kt",
    "val size = cell.coerceAtLeast(1f)\n    var translucent",
    "val size = cell.coerceAtLeast(1f)\n    var columns: IntArray? = null\n    var translucent")
replace("shared/kotlin/app/absentmotion/editor/PreviewCache.kt",
    """                val base = if ((((x + 0.5f) / size).toInt() + row) and 1 == 1) 0xcc else 0xe5
                for (c in 1..3) rgba[i - c] = (((rgba[i - c].toInt() and 0xff) * a + base * (255 - a) + 127) / 255).toByte()""",
    """                val parity = columns ?: IntArray(width) { ((it + 0.5f) / size).toInt() and 1 }.also { columns = it }
                val base = if ((parity[x] + row) and 1 == 1) 0xcc else 0xe5
                if (a == 0) {
                    val shade = base.toByte()
                    rgba[i - 3] = shade
                    rgba[i - 2] = shade
                    rgba[i - 1] = shade
                } else {
                    val matte = base * (255 - a) + 127
                    rgba[i - 3] = (((rgba[i - 3].toInt() and 0xff) * a + matte) / 255).toByte()
                    rgba[i - 2] = (((rgba[i - 2].toInt() and 0xff) * a + matte) / 255).toByte()
                    rgba[i - 1] = (((rgba[i - 1].toInt() and 0xff) * a + matte) / 255).toByte()
                }""")
replace("android/src/main/kotlin/app/absentmotion/platform/AndroidPlatform.kt",
    "fun weakComputer(): Boolean = weakMemory || weakPhone(0, Long.MAX_VALUE, app.absentmotion.library.CrashLogs.gpu)",
    """private val honorX7a: Boolean = android.os.Build.MODEL.orEmpty().let { model ->
    model.startsWith("RKY-", ignoreCase = true) || model.equals("HONOR X7a", ignoreCase = true)
}

fun weakComputer(): Boolean = honorX7a || weakMemory || weakPhone(0, Long.MAX_VALUE, app.absentmotion.library.CrashLogs.gpu)""")
replace("shared/cpp/preview.cpp", "const float cell = 25.0f * px;", "const float cell = std::max(1.0f, 25.0f * px);")
add("android/src/test/kotlin/app/absentmotion/engine/AdaptivePreviewTest.kt", """package app.absentmotion.engine
import org.junit.Assert.assertEquals
import org.junit.Test
class AdaptivePreviewTest {
    @Test fun respondsQuicklyToSlowFrames() {
        val policy = AdaptivePreview(1, 60)
        assertEquals(2, policy.divisor)
        assertEquals(2, policy.sample(18.0))
        assertEquals(4, policy.sample(18.0))
        repeat(2) { assertEquals(4, policy.sample(100.0)) }
        assertEquals(8, policy.sample(100.0))
        repeat(30) { assertEquals(8, policy.sample(1.0)) }
    }
    @Test fun fastFramesAndInvalidSamplesDoNotReduceQuality() {
        val policy = AdaptivePreview(4, 30)
        repeat(40) { assertEquals(4, policy.sample(12.0)) }
        assertEquals(4, policy.sample(Double.NaN))
        assertEquals(4, policy.sample(-1.0))
    }
    @Test fun aNewPlaybackStartsAtTheChosenQuality() {
        val policy = AdaptivePreview(2, 30)
        assertEquals(4, policy.sample(100.0))
        assertEquals(2, AdaptivePreview(2, 30).divisor)
    }
}
""")
print("X7a rendering changes applied")
