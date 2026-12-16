"""Extend xoMotion with segment buffering and optional on-device counters."""
from xomotion import shared,android,ui,tests,rep,section,Path

# Resolve the pinned Compose plugin implementation without depending on the marker.
p=Path('settings.gradle.kts')
rep(p,'pluginManagement {','''pluginManagement {
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "org.jetbrains.kotlin.plugin.compose")
                useModule("org.jetbrains.kotlin:compose-compiler-gradle-plugin:2.4.21")
        }
    }''')
rep(p,'        mavenCentral()', '''        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()''',2)

# The lookup runs on both the UI and decode threads. Only metadata needs a lock.
p=shared/"editor/PreviewCache.kt"
section(p,'    @Synchronized operator fun get(frame: Int): ByteArray?', '    @Synchronized override fun close()', '''    operator fun get(frame: Int): ByteArray? {
        val entry = synchronized(this) {
            if (closed) return null
            records[frame] ?: return null
        }
        entry.data?.let { return it }
        return try {
            val file = disk ?: return null
            val out = ByteBuffer.allocate(entry.size)
            while (out.hasRemaining()) {
                if (file.channel.read(out, entry.offset + out.position()) <= 0) return null
            }
            out.array()
        } catch (_: java.io.IOException) { null }
    }

''')
rep(p, '        synchronized(this) {\n            if (closed || version != epoch.get()) {', '''        if (!PlatformFeatures.desktop && ahead) made.bitmap?.prepareToDraw()
        synchronized(this) {
            if (closed || version != epoch.get()) {''')
rep(p, '    fun render(state: EditorState, context: Context, scope: CoroutineScope, onReady: (() -> Unit)? = null)', '    fun render(state: EditorState, context: Context, scope: CoroutineScope, sectionSeconds: Int = 0, onReady: (() -> Unit)? = null)')
rep(p, 'val quick = onReady == null &&', 'val quick = sectionSeconds == 0 && onReady == null &&')
rep(p, 'val range = if (quick) quickPreviewRange(scene.lastFrame, state.frame, scene.fps)', '''val range = if (sectionSeconds > 0) previewSection(scene.lastFrame, state.frame, scene.fps, sectionSeconds)
            else if (quick) quickPreviewRange(scene.lastFrame, state.frame, scene.fps)''')
rep(p, 'val rawPreview = (quick || onReady != null)', 'val rawPreview = (quick || sectionSeconds > 0 || onReady != null)')
rep(p, 'val kept = store?.takeIf { !quick && onReady == null', 'val kept = store?.takeIf { sectionSeconds == 0 && !quick && onReady == null')
rep(p, '        player = FramePlayer(built, width, height)\n        phase = Phase.Ready', '''        player = FramePlayer(built, width, height).also { it.want(built.first, true) }
        phase = Phase.Ready''')
p=shared/"editor/QuickPreview.kt"
p.write_text(p.read_text()+'''
internal fun previewSection(lastFrame: Int, at: Int, fps: Int, seconds: Int): IntRange {
    val last = lastFrame.coerceAtLeast(0)
    val first = at.coerceIn(0, last)
    val count = fps.coerceIn(1, 240).toLong() * seconds.coerceIn(1, 10)
    return first..minOf(last.toLong(), first + count - 1).toInt()
}
''')
p=tests/"editor/QuickPreviewTest.kt"
rep(p, 'class QuickPreviewTest {','''class QuickPreviewTest {
    @Test fun bufferedWindowsStartAtThePlayhead() {
        assertEquals(123..242, previewSection(999, 123, 60, 2))
        assertEquals(915..999, previewSection(999, 915, 30, 5))
        assertEquals(0..0, previewSection(0, -20, 60, 2))
        assertEquals(Int.MAX_VALUE - 20..Int.MAX_VALUE, previewSection(Int.MAX_VALUE, Int.MAX_VALUE - 20, 60, 5))
    }
''')
p=ui/"editor/PlaybackControl.kt"
rep(p, '    val preparing = !desktop && PreviewCache.phase', '''    val cacheContext = androidx.compose.ui.platform.LocalContext.current
    val cacheScope = androidx.compose.runtime.rememberCoroutineScope()
    val preparing = !desktop && PreviewCache.phase''')
rep(p, '                DropdownMenuItem(text = { Text("Preview only', '''                listOf(2, 5).forEach { seconds ->
                    DropdownMenuItem(text = { Text("Buffer next ${seconds}s", color = Am.Accent) }, enabled = !preparing,
                        colors = colors, onClick = {
                            open = false
                            state.playing = false
                            PreviewCache.render(state, cacheContext, cacheScope, sectionSeconds = seconds)
                        })
                }
                DropdownMenuItem(text = { Text("Preview only''')
p=ui/"editor/Preview.kt"
rep(p,'''        snapshotFlow { if (state.playing) -1 else state.frame }.collectLatest { frame ->
            moving = true
            if (frame >= 0) {
                delay(145)
                moving = false
            }
        }''','''        snapshotFlow { if (state.playing) null else state.scene.node to state.frame }.collectLatest { parked ->
            moving = true
            if (parked != null) {
                delay(165)
                moving = false
            }
        }''')
rep(p, 'val divisor = when {\n        mobilePerformance && (state.playing', '''val divisor = when {
        mobilePerformance && fixedView -> 1
        mobilePerformance && (state.playing''')
p=android/"engine/EngineThread.kt"
rep(p, '    internal fun videoFrameReady() = requestRender()', '''    internal fun videoFrameReady() {
        if (playing && renderedView.value.serial == viewSerial.get() && renderedView.value.timeMs >= 0) return
        requestRender()
    }''')
p=ui/"editor/EditorScreen.kt"
rep(p,'!app.absentmotion.editor.PreviewCache.covers(frame)', '''!(app.absentmotion.editor.PreviewCache.phase == app.absentmotion.editor.PreviewCache.Phase.Ready &&
                            !app.absentmotion.editor.PreviewCache.paused && app.absentmotion.editor.PreviewCache.covers(frame) &&
                            cacheMatches(state, state.engine.mediaRevision.value))''')
p=Path("shared/cpp/engine.cpp")
rep(p,'!fAccurateBlur && std::max(target->width, target->height) <= 512','!fAccurateBlur && std::max(target->width, target->height) <= 720')
p=Path("tools/perf_bench.py")
rep(p, '"--ei", "bench", seconds, *extras', '"--ei", "bench", seconds, "--ez", "gl", "true", *extras')
p=shared/"library/AppSettings.kt"
rep(p,'    private var previewRateState by', '''    var showFrameRate by mutableStateOf(false)

    private var previewRateState by''')
p=shared/"engine/RenderStats.kt"
rep(p,'object RenderStats {','''object RenderStats {
    @Volatile var monitoring = false
    @Volatile var uniqueFrames = 0L
        private set
    private var previousTime = -1

    @Synchronized fun noteFrame(timeMs: Int) {
        if (monitoring && timeMs != previousTime) {
            previousTime = timeMs
            uniqueFrames++
        }
    }
''')
rep(android/"engine/EngineThread.kt",'                    if (RenderStats.recording) RenderStats.add(lastRenderMs, v.timeMs)', '''                    if (playing && RenderStats.monitoring) RenderStats.noteFrame(v.timeMs)
                    if (RenderStats.recording) RenderStats.add(lastRenderMs, v.timeMs)''')
rep(ui/"editor/RenderPreview.kt", '        if (state.playing && app.absentmotion.engine.RenderStats.recording)', '''        if (state.playing && app.absentmotion.engine.RenderStats.monitoring)
            app.absentmotion.engine.RenderStats.noteFrame(state.scene.frameStart(shown.frame))
        if (state.playing && app.absentmotion.engine.RenderStats.recording)''')
p=ui/"editor/PlaybackControl.kt"
rep(p,'    val cacheScope = androidx.compose.runtime.rememberCoroutineScope()', '    val cacheScope = if (desktop) null else LocalEditorScope.current')
rep(p,'PreviewCache.render(state, cacheContext, cacheScope, sectionSeconds = seconds)','cacheScope?.let { PreviewCache.render(state, cacheContext, it, sectionSeconds = seconds) }')
rep(p,'                listOf(2, 5).forEach { seconds ->', '''                DropdownMenuItem(text = { Text("Show preview FPS") }, colors = colors,
                    trailingIcon = { if (settings.showFrameRate) Text("✓", color = Am.Accent) },
                    onClick = { settings.showFrameRate = !settings.showFrameRate; open = false })
                listOf(2, 5).forEach { seconds ->''')
p.write_text(p.read_text()+'''
@Composable
internal fun PreviewMeter(state: EditorState, modifier: Modifier) {
    if (!state.settings.showFrameRate || !state.playing) return
    val counter = app.absentmotion.engine.RenderStats
    var label by remember(state) { mutableStateOf("Measuring…") }
    androidx.compose.runtime.DisposableEffect(state) {
        counter.monitoring = true
        onDispose { counter.monitoring = false }
    }
    androidx.compose.runtime.LaunchedEffect(state) {
        var first = counter.uniqueFrames
        var start = System.nanoTime()
        while (state.playing) {
            kotlinx.coroutines.delay(1000L)
            val now = System.nanoTime()
            val frames = counter.uniqueFrames
            val rate = ((frames - first) * 1e9 / (now - start).coerceAtLeast(1)).toInt()
            label = "$rate fps"
            first = frames
            start = now
        }
    }
    Text(label, modifier.padding(8.dp).background(androidx.compose.ui.graphics.Color(0xD00A111C),
        androidx.compose.foundation.shape.RoundedCornerShape(5.dp)).padding(horizontal = 7.dp, vertical = 3.dp),
        color = androidx.compose.ui.graphics.Color(0xFFE6F3FF), fontSize = 11.sp,
        fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace)
}
''')
rep(ui/"editor/EditorScreen.kt",'                    HistoryNotes(state, Modifier.align(Alignment.BottomCenter))', '''                    HistoryNotes(state, Modifier.align(Alignment.BottomCenter))
                    PreviewMeter(state, Modifier.align(Alignment.TopStart))''')
