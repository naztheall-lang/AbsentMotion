"""xoMotion mobile transport, cache hand-off and interface. Apply after V5."""
from xo_buffer import shared, android, ui, tests, rep, section, Path
from xomotion import new, debug

# A cached frame is opaque. Avoid submitting live draws for the view under it.
p=android/'engine/EngineThread.kt'
rep(p, '    @Volatile private var playing = false', '''    @Volatile private var playing = false
    @Volatile private var coveredByBuffer = false

    fun showBuffer(visible: Boolean) {
        coveredByBuffer = visible
    }''')
rep(p, '    fun setView(view: PreviewView): Long {','''    fun setView(view: PreviewView): Long {
        coveredByBuffer = false''')
rep(p, '        playing = value\n        app.absentmotion.media.VideoProxies.playing = value', '''        playing = value
        if (!value) coveredByBuffer = false
        app.absentmotion.media.VideoProxies.playing = value
        if (value && coveredByBuffer) return''')
rep(p, '    private fun renderNow() {\n        if (closed || capturing) return', '''    private fun renderNow() {
        if (closed || capturing || (playing && coveredByBuffer)) return''')
rep(p, '        if (closed || !renderPosted.compareAndSet(false, true)) return','        if (closed || (playing && coveredByBuffer) || !renderPosted.compareAndSet(false, true)) return')
rep('pc/src/standins/kotlin/app/absentmotion/engine/DeskEngineThread.kt','    fun setPlaying(value: Boolean) {','''    fun showBuffer(visible: Boolean) {}
    fun setPlaying(value: Boolean) {''')
p=ui/'editor/Preview.kt'
rep(p, '    LaunchedEffect(baseView) {', '''    androidx.compose.runtime.DisposableEffect(state.engine) {
        onDispose { state.engine.showBuffer(false) }
    }
    LaunchedEffect(baseView) {''')
rep(p,'                if (cached) live.onCached(frame) else live.onLive', '''                if (cached) {
                    state.engine.showBuffer(true)
                    live.onCached(frame)
                } else live.onLive''')
# Do not resize and reattach the native surface just to hide it under the buffer.
rep(p, '        app.absentmotion.platform.SceneSurface(state.engine, divisor, size,', '''        var surfaceDivisor by remember(state) { mutableIntStateOf(divisor) }
        val holdSurface = cachedPlaying.value
        if (!holdSurface) SideEffect { surfaceDivisor = divisor }
        app.absentmotion.platform.SceneSurface(state.engine, if (holdSurface) surfaceDivisor else divisor, size,''')
p=ui/'editor/EditorScreen.kt'
rep(p, '            val previewClock = app.absentmotion.editor.PreviewClock()', '''            val previewClock = app.absentmotion.editor.PreviewClock()
            val cacheValid = androidx.compose.runtime.derivedStateOf {
                cacheMatches(state, state.engine.mediaRevision.value)
            }
            var revision = state.engine.mediaRevision.value''')
section(p, '                    val limit = if (cap > 0', '                    if (previewClock.due', '''                    val cache = app.absentmotion.editor.PreviewCache
                    val valid = if (cache.player != null && cache.covers(frame)) {
                        if (revision != state.engine.mediaRevision.value) cacheMatches(state, state.engine.mediaRevision.value)
                        else cacheValid.value
                    } else false
                    val limit = if (cap > 0 && fps * speed > cap * 4 && !state.recordingMotion && !valid) cap else 0
''')
rep(p,'                        if (wanted != state.frame) state.frame = wanted','''                        if (wanted != state.frame) {
                            if (valid) cache.player?.want(wanted, true)
                            state.frame = wanted
                        }''')
# The media revision is a StateFlow. Track it via Compose as well for cache invalidation.
rep(p, '    LaunchedEffect(state.countInRemaining) {', '''    val cacheRevision = state.engine.mediaRevision.collectAsState()
    LaunchedEffect(state.countInRemaining) {''')
rep(p, '                cacheMatches(state, state.engine.mediaRevision.value)\n            }\n            var revision = state.engine.mediaRevision.value','''                cacheMatches(state, cacheRevision.value)
            }''')
rep(p, 'if (revision != state.engine.mediaRevision.value) cacheMatches(state, state.engine.mediaRevision.value)','if (cacheRevision.value != state.engine.mediaRevision.value) cacheMatches(state, state.engine.mediaRevision.value)')
if 'import androidx.compose.runtime.collectAsState' not in p.read_text():
    rep(p, 'import androidx.compose.runtime.Composable\n','import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.collectAsState\n')
p=shared/'editor/PreviewCache.kt'
rep(p, '    @Synchronized override fun close() {', '''    internal fun readRaw(frame: Int, into: ByteBuffer): Boolean {
        val entry = synchronized(this) {
            if (closed || !raw) return false
            records[frame] ?: return false
        }
        if (entry.size != into.capacity()) return false
        into.clear()
        return try {
            val data = entry.data
            if (data != null) into.put(data)
            else {
                val channel = disk?.channel ?: return false
                while (into.hasRemaining()) {
                    if (channel.read(into, entry.offset + into.position()) <= 0) return false
                }
            }
            into.flip()
            true
        } catch (_: java.io.IOException) { false }
    }

    @Synchronized override fun close() {''')
rep(p, '    private val work = Runnable { decodeWanted() }','''    private val queued = java.util.concurrent.atomic.AtomicBoolean(false)
    private val work = Runnable {
        queued.set(false)
        decodeWanted()
    }
    // One staging buffer, owned only by the cache decoder thread.
    private var rawInput: ByteBuffer? = null''')
rep(p, '''        if (ready == null || playing) {
            handler.removeCallbacks(work)
            handler.post(work)
        }''', '''        if ((ready == null || playing) && queued.compareAndSet(false, true)) {
            if (!handler.post(work)) queued.set(false)
        }''')
rep(p, '''        val bytes = store[frame] ?: return null
        if (!current(frame, version)) return null''','''        val rawDisk = store.raw && store.onDisk && !PlatformFeatures.desktop
        val bytes = if (rawDisk) null else store[frame] ?: return null
        val direct = if (rawDisk) {
            val input = rawInput ?: try {
                ByteBuffer.allocateDirect(width * height * 4).also { rawInput = it }
            } catch (_: OutOfMemoryError) { return null }
            if (!store.readRaw(frame, input)) return null
            input
        } else null
        if (!current(frame, version)) return null''')
rep(p,'            if (bytes.size.toLong() != width.toLong() * height * 4L) return null','''            val pixels = direct ?: ByteBuffer.wrap(bytes ?: return null)
            if (pixels.remaining().toLong() != width.toLong() * height * 4L) return null''')
rep(p,'                    copyPixelsFromBuffer(ByteBuffer.wrap(bytes))','                    copyPixelsFromBuffer(pixels)')
rep(p,'rawFrameImage(bytes, width, height)','rawFrameImage(bytes ?: return null, width, height)')
rep(p,'decodeEncoded(bytes, reuse)','decodeEncoded(bytes ?: return null, reuse)')
# Honor the deadline for additional work, but keep a valid first frame if an in-flight
# driver draw returned late. Do not accept a frame after a user edit or stop.
rep(p,'''        fun current(): Boolean = !stopRequested && !state.playing && state.scene.node === next.scene.node &&
            state.engine.mediaRevision.value == next.resources && System.nanoTime() < deadline''','''        fun valid(): Boolean = !stopRequested && !state.playing && state.scene.node === next.scene.node &&
            state.engine.mediaRevision.value == next.resources && state.frame == range.first
        fun current(): Boolean = valid() && System.nanoTime() < deadline''')
rep(p,'''            val pixels = state.engine.capturePreviewFrame(next.scene, next.scene.frameStart(frame), width, height, next.accurateBlur, ::current)
                ?: return if (built.count > 0) Outcome.Full else Outcome.Failed
            stillNs += System.nanoTime() - began
            if (!current()) return if (stopRequested) Outcome.Stopped else Outcome.Full''','''            suspend fun capture() = state.engine.capturePreviewFrame(next.scene, next.scene.frameStart(frame), width, height, next.accurateBlur, ::current)
            var attempt = capture()
            while (attempt == null && built.count == 0 && current() && System.nanoTime() - began < 320_000_000L) {
                delay(16L)
                if (current()) attempt = capture()
            }
            val pixels = attempt ?: return if (built.count > 0) Outcome.Full else Outcome.Failed
            stillNs += System.nanoTime() - began
            if (!valid()) return if (stopRequested) Outcome.Stopped else Outcome.Full''')
# Raw fallback for full-size frames that fit the quick-cache memory allowance.
rep(p, '        val rawPreview = (quick || sectionSeconds > 0 || onReady != null) && !PlatformFeatures.desktop && state.settings.lighterPreview &&\n            rawPreviewFits(range.count(), width, height, budget)', '''        val quickFits = quick && width.toLong() * height * 4L <= budget
        val rawPreview = quickFits || ((sectionSeconds > 0 || onReady != null) && !PlatformFeatures.desktop &&
            state.settings.lighterPreview && rawPreviewFits(range.count(), width, height, budget))''')
rep(p, 'raw = rawPreview && rawPreviewFits(range.count(), width, height, if (quick) budget else memory)', 'raw = quickFits || (rawPreview && rawPreviewFits(range.count(), width, height, memory))')
rep(p, '            if (!heapRoom(width.toLong() * height * 12)) return Outcome.Full','            if (built.budget - built.bytes < width.toLong() * height * 4L || !heapRoom(width.toLong() * height * 12)) return Outcome.Full')
p=tests/'editor/PreviewCacheTest.kt'
rep(p, '    private val mib = 1L shl 20','''    private val mib = 1L shl 20

    @Test fun rawReaderReusesTheSameDirectStorageAcrossRandomSeeks() {
        for (file in listOf(null, java.io.File.createTempFile("xo-test", ".bin"))) {
            val store = FrameStore(19, 4096L * 10, file, raw = true)
            val input = java.nio.ByteBuffer.allocateDirect(4096)
            val frames = List(10) { index -> ByteArray(4096) { (it * 31 + index).toByte() } }
            try {
                frames.forEach { assertTrue(store.add(it)) }
                assertFalse(store.readRaw(18, input))
                assertFalse(store.readRaw(19, java.nio.ByteBuffer.allocateDirect(16)))
                repeat(200) { n ->
                    val i = n * 7 % frames.size
                    assertTrue(store.readRaw(i + 19, input))
                    assertEquals(4096, input.remaining())
                    val copy = ByteArray(4096)
                    input.get(copy)
                    assertArrayEquals(frames[i], copy)
                }
            } finally { store.close() }
            assertFalse(store.readRaw(19, input))
            if (file != null) assertFalse(file.exists())
        }
    }''')
# Keep upstream notes on demand. Do not open the upstream release modal on launch.
p=android/'MainActivity.kt'
rep(p, '        whatsNew = app.absentmotion.ui.home.WhatsNewNotes.pending(this, settings)\n','')
rep(p, '                        if (whatsNew == null) whatsNew = app.absentmotion.ui.home.WhatsNewNotes.pending(this, settings)\n','')
# Keep the same app identity on subsequent installs.
rep('android/build.gradle.kts', 'versionNameSuffix = "-xo1"', 'versionNameSuffix = "-xo2"')
p=ui/'editor/PlaybackControl.kt'
rep(p,'    val cacheContext = androidx.compose.ui.platform.LocalContext.current\n    val cacheScope = if (desktop) null else LocalEditorScope.current\n','')
rep(p,'        val colors = MenuDefaults.itemColors(textColor = Am.OnDark)','''        if (!desktop && open) StudioPlayback(state) { open = false }
        val colors = MenuDefaults.itemColors(textColor = Am.OnDark)''')
section(p,'        DropdownMenu(expanded = open, onDismissRequest = { open = false }, containerColor = Am.Field) {','            DropdownMenuItem(text = { Text(stringResource(R.string.play_count_in)', '''        if (desktop) DropdownMenu(expanded = open, onDismissRequest = { open = false }, containerColor = Am.Field) {
''')
section(p,'            if (!desktop) DropdownMenuItem(text = { Text(stringResource(R.string.x7a_smooth_playback))','            if (desktop && app.absentmotion.ui.adaptive.deskLayout)', '')
p=ui/'editor/StudioPlayback.kt'
new(p,'''package app.absentmotion.ui.editor

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import app.absentmotion.R
import app.absentmotion.editor.EditorState
import app.absentmotion.editor.PreviewCache
import app.absentmotion.library.PreviewQuality
import app.absentmotion.ui.theme.Am

private val segment = RoundedCornerShape(7.dp)

@Composable
private fun ChoiceRow(label: String, names: List<String>, chosen: Int, select: (Int) -> Unit) {
    Text(label, Modifier.padding(top = 12.dp, bottom = 6.dp), color = Am.Caption,
        fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.SemiBold)
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(9.dp)).background(Am.Well).padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        names.forEachIndexed { index, name ->
            val active = chosen == index
            Box(Modifier.weight(1f).heightIn(min = 42.dp).clip(segment)
                .background(if (active) Am.Accent else Am.Field)
                .semantics { selected = active }
                .clickable(role = Role.RadioButton) { select(index) }.padding(3.dp), Alignment.Center) {
                Text(name, color = if (active) Am.OnAccent else Am.OnDark, fontWeight = FontWeight.SemiBold,
                    fontSize = 13.sp, lineHeight = 16.sp, textAlign = TextAlign.Center)
            }
        }
    }
}

@Composable
private fun StudioToggle(name: String, enabled: Boolean, change: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 44.dp).clip(segment)
        .semantics { selected = enabled }.clickable(role = Role.Switch) { change(!enabled) },
        verticalAlignment = Alignment.CenterVertically) {
        Text(name, Modifier.weight(1f), color = Am.OnDark, fontSize = 14.sp, lineHeight = 18.sp)
        Box(Modifier.size(38.dp, 22.dp).clip(RoundedCornerShape(12.dp))
            .background(if (enabled) Am.Accent else Am.FieldHi).padding(3.dp),
            if (enabled) Alignment.CenterEnd else Alignment.CenterStart) {
            Box(Modifier.size(16.dp).background(if (enabled) Am.OnAccent else Am.OnDarkDim, RoundedCornerShape(9.dp)))
        }
    }
}

@Composable
internal fun StudioPlayback(state: EditorState, close: () -> Unit) {
    val settings = state.settings
    val context = LocalContext.current
    val scope = LocalEditorScope.current
    val busy = PreviewCache.phase == PreviewCache.Phase.Rendering
    val rates = listOf(24, 30, 0)
    Dialog(onDismissRequest = close) {
        Column(Modifier.widthIn(max = 460.dp).fillMaxWidth().clip(RoundedCornerShape(17.dp))
            .background(Am.Panel).padding(horizontal = 16.dp, vertical = 8.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("Playback", Modifier.weight(1f), fontSize = 21.sp, fontWeight = FontWeight.Bold, color = Am.OnDark)
                Box(Modifier.height(46.dp).clip(segment).clickable(role = Role.Button) { close() }
                    .padding(horizontal = 8.dp), Alignment.Center) {
                    Text("Done", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = Am.Accent)
                }
            }
            Text("Project  ${state.scene.fps} fps   ·   Export is unchanged", color = Am.OnDarkDim, fontSize = 12.sp, lineHeight = 16.sp)
            Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(bottom = 6.dp)) {
                ChoiceRow("Live frame rate", listOf("24 fps", "30 fps", "Project"), rates.indexOf(settings.previewRate)) { settings.previewRate = rates[it] }
                ChoiceRow("Preview resolution", PreviewQuality.entries.map { stringResource(it.label) }, settings.previewQuality.ordinal) {
                    settings.previewQuality = PreviewQuality.entries[it]
                }
                Text("Buffer from playhead", Modifier.padding(top = 12.dp), fontWeight = FontWeight.SemiBold, color = Am.Caption, fontSize = 12.sp)
                Text("Saves rendered frames for replay at the project rate.", Modifier.padding(top = 2.dp, bottom = 7.dp),
                    fontSize = 12.sp, lineHeight = 16.sp, color = Am.OnDarkDim)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(2, 5).forEach { seconds ->
                        Box(Modifier.weight(1f).heightIn(min = 44.dp).clip(segment).background(Am.AccentDeep)
                            .clickable(enabled = !busy, role = Role.Button) {
                                close()
                                state.playing = false
                                PreviewCache.render(state, context, scope, sectionSeconds = seconds)
                            }.padding(5.dp), Alignment.Center) {
                            Text("Buffer next ${seconds}s", fontSize = 13.sp, lineHeight = 16.sp, textAlign = TextAlign.Center,
                                color = if (busy) Am.OnDarkDim else Am.AccentLit, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
                ChoiceRow(stringResource(R.string.a11y_speed), listOf("0.25×", "0.5×", "1×"), listOf(1, 2, 4).indexOf(settings.playbackSpeed)) {
                    settings.playbackSpeed = listOf(1, 2, 4)[it]
                }
                ChoiceRow(stringResource(R.string.play_count_in), listOf(stringResource(R.string.play_count_off), "1", "2", "3"), settings.countIn) {
                    settings.countIn = it
                }
                Spacer(Modifier.height(6.dp))
                StudioToggle("Show preview FPS", settings.showFrameRate) { settings.showFrameRate = it }
                StudioToggle(stringResource(R.string.desk_loop), settings.loopingPlay) { settings.loopingPlay = it }
                StudioToggle(stringResource(R.string.x7a_smooth_playback), settings.smoothPlayback) { settings.smoothPlayback = it }
            }
        }
    }
}
''')
p=ui/'editor/PreviewMode.kt'
rep(p,'    val selected = state.selectedId != null || MultiSelect.ids.isNotEmpty()', '''    var playback by androidx.compose.runtime.remember { androidx.compose.runtime.mutableStateOf(false) }
    if (playback) StudioPlayback(state) { playback = false }
    val selected = state.selectedId != null || MultiSelect.ids.isNotEmpty()''')
for item in ['getValue','setValue']:
    if ('import androidx.compose.runtime.' + item) not in p.read_text():
        rep(p,'import androidx.compose.runtime.Composable','import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.'+item)
rep(p,'modifier.width(55.dp).fillMaxHeight().background(Am.TopBar)','modifier.width(64.dp).fillMaxHeight().background(Am.Panel)')
rep(p, 'val tight = maxHeight < 127.dp + 36.dp * 8','val tight = maxHeight < 127.dp + 40.dp * 9')
rep(p, 'val cell = if (tight) Modifier.height(36.dp) else Modifier.weight(1f)', '''val cell = if (tight) Modifier.height(40.dp) else Modifier.weight(1f)
        ModeCell(cell, true, { playback = true }, "Playback options") {
            Text("${state.settings.previewRate.takeIf { it > 0 } ?: state.scene.fps} fps", color = Am.Accent,
                fontSize = 12.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.Bold)
        }''')
p=ui/'editor/EditorTopBar.kt'
rep(p, '                if (splitBar) {','                if (splitBar || !app.absentmotion.platform.PlatformFeatures.desktop) {')
rep(p, 'Modifier.size(40.dp, 28.dp).pressScale(press)', 'Modifier.size(42.dp, 32.dp).pressScale(press)')
p=ui/'editor/PlayBar.kt'
rep(p,'PlaybackControl(state, cell.tutorialTarget("play"))','PlaybackControl(state, Modifier.weight(1.25f).fillMaxHeight().tutorialTarget("play"))')
p=ui/'home/HomeScreen.kt'
rep(p, 'Spacer(Modifier.height(if (wide) 8.dp else 24.dp))','Spacer(Modifier.height(if (wide) 8.dp else 12.dp))')
rep(p, 'itemModifier.enterOnce(seen, info.id, i)', 'if (settings.lighterPreview) itemModifier else itemModifier.enterOnce(seen, info.id, i)')
rep(p, 'itemsIndexed(rows, key = { _, r ->', 'itemsIndexed(rows, contentType = { _, r -> r is ListRow.Date }, key = { _, r ->')
rep(p, 'Modifier.animateItem(fadeInSpec = Motion.fast(), placementSpec = Motion.enter(), fadeOutSpec = Motion.exit())','if (settings.lighterPreview) Modifier else Modifier.animateItem(fadeInSpec = Motion.fast(), placementSpec = Motion.enter(), fadeOutSpec = Motion.exit())',2)
rep(p, '        Box(Modifier.fillMaxSize().enterFade().padding(top = 190.dp, bottom = 16.dp)', '        Box(Modifier.fillMaxSize().padding(top = 150.dp, bottom = 16.dp)')
rep(p, '                EmptyProjectsArt()', '''                val base = Am.HomePanel
                val accent = Am.HomeAccent
                val line = Am.HomeDim
                val ink = Am.HomeInk
                androidx.compose.foundation.Canvas(Modifier.size(208.dp, 97.dp)) {
                    val u = size.width / 208f
                    fun point(x: Int, y: Int) = Offset(x * u, y * u)
                    fun clip(x: Int, y: Int, w: Int, shade: androidx.compose.ui.graphics.Color) {
                        drawRoundRect(shade, point(x, y), androidx.compose.ui.geometry.Size(w * u, 17 * u), CornerRadius(4 * u))
                    }
                    repeat(21) { i ->
                        drawLine(line.copy(alpha = if (i % 5 == 0) .85f else .46f), point(4 + 10*i, 14),
                            point(4 + 10*i, if (i % 5 == 0) 23 else 19), u)
                    }
                    clip(12, 29, 64, base)
                    clip(80, 29, 92, accent)
                    clip(176, 29, 21, base)
                    clip(32, 50, 91, accent.copy(alpha = .5f))
                    clip(127, 50, 60, base)
                    clip(55, 71, 109, base)
                    repeat(25) { i ->
                        val amp = intArrayOf(2, 5, 3, 6, 4, 1, 4, 4, 2)[i % 9]
                        drawLine(accent, point(61 + i*4,79 - amp), point(61 + i*4,79 + amp), 1.6f * u)
                    }
                    drawLine(ink, point(104, 9), point(104, 96), 2 * u)
                    drawRoundRect(ink, point(99, 4), androidx.compose.ui.geometry.Size(10 * u, 8 * u), CornerRadius(2 * u))
                }''')
rep(p,'                Spacer(Modifier.height(18.dp))\n                Text(stringResource(R.string.home_empty_projects), color = Am.Navy, fontSize = 24.sp', '''                Spacer(Modifier.height(18.dp))
                Text(stringResource(R.string.home_empty_projects), color = Am.HomeInk, fontSize = 24.sp''')
rep(p, '                    repeat(25) { i ->\n                        val amp = intArrayOf(2, 5, 3, 6, 4, 1, 4, 4, 2)[i % 9]', '''                    val peaks = intArrayOf(2, 5, 3, 6, 4, 1, 4, 4, 2)
                    repeat(25) { i ->
                        val amp = peaks[i % peaks.size]''')
p=ui/'home/HomeImport.kt'
rep(p, 'modifier.fillMaxHeight().heightIn(min = 48.dp).clip(RoundedCornerShape(12.dp)).background(Am.Card)', 'modifier.fillMaxHeight().heightIn(min = 48.dp).clip(RoundedCornerShape(8.dp)).background(Am.HomePanel)')
rep(p, 'Icon(icon, null, Modifier.size(22.dp), tint = Am.Navy)', 'Icon(icon, null, Modifier.size(21.dp), tint = Am.HomeAccent)')
p=Path('shared/res/values/strings.xml')
rep(p,'>Import project (XML, .absproj)</string>','>Import project</string>')
rep(p,'>Import link or QR code</string>','>Link or QR</string>')
rep(p,'>Tap + to create a project or import an existing edit.</string>','>Start a new timeline or import an XML or .absproj file.</string>')
# Partial runs still record honest interior-frame counts, including the 30 fps pass.
p=debug/'Bench.kt'
rep(p,'''        val expected = if (name in listOf("play", "cached") && lastFrame > initialFrame)
            (initialFrame + 1 until lastFrame) else IntRange.EMPTY''','''        val expected = if (name in listOf("play", "balanced", "cached") && lastFrame > initialFrame)
            (initialFrame + 1 until lastFrame) else IntRange.EMPTY''')
rep(p,'''            .put("targetFps", state.scene.fps)''','''            .put("previewCap", if (name == "balanced") 30 else 0)
            .put("targetFps", state.scene.fps)''')
rep(p,'''            try { withTimeout(600_000L) { ready.await() } } finally {
                if (!ready.isCompleted) PreviewCache.cancel()
            }''','''            try {
                withTimeout(900_000L) {
                    while (!ready.isCompleted && PreviewCache.phase == PreviewCache.Phase.Rendering) delay(25)
                    check(ready.isCompleted) { "Cache ended before a usable frame was ready" }
                }
            } finally {
                if (!ready.isCompleted) PreviewCache.cancel()
            }''')
p=Path('tools/perf_bench.py')
rep(p, '"--ez", "gl", "true", *extras', '"--ez", "gl", "false", *extras')
