from pathlib import Path

def replace(path, before, after, count=1):
    p = Path(path)
    s = p.read_text()
    assert s.count(before) == count, (path, before[:120], s.count(before), count)
    p.write_text(s.replace(before, after))

def between(path, start, end, replacement):
    p = Path(path)
    s = p.read_text()
    assert s.count(start) == 1, (path, start)
    a = s.index(start)
    b = s.index(end, a + len(start))
    p.write_text(s[:a] + replacement + s[b:])

def add(path, content):
    p = Path(path)
    assert not p.exists(), path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)

# Independent installation protects existing projects and versions.
p = 'android/build.gradle.kts'
replace(p, '"app.absentmotion.x7a.v4"', '"app.absentmotion.x7a.v5"')
replace(p, '"AbsentMotion X7a V4"', '"AbsentMotion X7a V5"')
replace(p, '"-x7a-v4"', '"-x7a-v5"')

# Play is never contingent on the entire project's exact-render pass.
# A manual full preview is still available with instant mode switched off.
p = 'shared/kotlin/app/absentmotion/ui/editor/PlaybackControl.kt'
between(p, '    val context = LocalContext.current\n', '    val secondary = if (desktop)', '''    val preparing = !desktop && PreviewCache.phase == PreviewCache.Phase.Rendering
    val active = state.playing || state.countInRemaining > 0 || preparing
''')
between(p, '        ) {\n            when {\n                preparing -> PreviewCache.cancel()', '        if (settings.countIn != 0', '''        ) {
            if (preparing) PreviewCache.cancel() else state.togglePlayback()
        }
''')
# Remove the old unused policy function and imports.
between(p, 'private fun needsSmoothPreview(node: XmlNode): Boolean {', '@Composable\ninternal fun PlaybackControl', '')
for line in [
    'import androidx.compose.runtime.LaunchedEffect',
    'import androidx.compose.runtime.snapshotFlow',
    'import androidx.compose.ui.platform.LocalContext',
    'import androidx.compose.ui.geometry.Offset',
    'import app.absentmotion.editor.EditorPanel',
    'import app.absentmotion.model.XmlNode',
    'import kotlinx.coroutines.flow.first',
]:
    replace(p, line + '\n', '')

add('shared/kotlin/app/absentmotion/editor/QuickPreview.kt', '''package app.absentmotion.editor

// The fast-mode manual cache is a short, bounded window rather than a
// prerequisite for playback. These functions do not affect exports.
internal fun quickPreviewRange(lastFrame: Int, frame: Int, fps: Int): IntRange {
    val last = lastFrame.coerceAtLeast(0)
    val first = frame.coerceIn(0, last)
    val count = (fps.coerceIn(1, 240) / 6).coerceIn(2, 8)
    val end = minOf(last.toLong(), first.toLong() + count - 1).toInt()
    return first..end
}

internal fun quickPreviewBudget(memoryBudget: Long): Long =
    memoryBudget.coerceIn(0L, 24L * 1024 * 1024)

internal const val QUICK_PREVIEW_NS = 750_000_000L
''')

p = 'shared/kotlin/app/absentmotion/editor/PreviewCache.kt'
replace(p, 'val idleMs: Long get() = if (PlatformFeatures.desktop) 1_000L else 2_000L',
    'val idleMs: Long get() = if (PlatformFeatures.desktop) 1_000L else 650L')
replace(p, '            val raw = PlatformFeatures.desktop\n            val budget = if (raw) rawStoreBudget',
    '''            val raw = PlatformFeatures.desktop || (state.settings.lighterPreview && state.settings.smoothPlayback &&
                width.toLong() * height <= 262144L)
            val budget = if (PlatformFeatures.desktop) rawStoreBudget''')
replace(p, '            store = FrameStore(0, budget, raw = raw)',
    '            store = FrameStore(0, if (raw && !PlatformFeatures.desktop) quickPreviewBudget(budget) else budget, raw = raw)')
replace(p, 'val order = previewOrder(next.scene.lastFrame, at, if (built.raw) 30 else 1, if (built.raw) Int.MAX_VALUE else 120)',
    '''val order = if (PlatformFeatures.desktop) previewOrder(next.scene.lastFrame, at, if (built.raw) 30 else 1, if (built.raw) Int.MAX_VALUE else 120)
                else if (state.settings.lighterPreview && state.settings.smoothPlayback)
                    listOf(at) + previewOrder(next.scene.lastFrame, at, run = 4, limit = 12)
                else previewOrder(next.scene.lastFrame, at, limit = 120)''')
replace(p, '                    if (!built.raw) {\n                        if (++refused >= 4) return',
    '                    if (!PlatformFeatures.desktop || !built.raw) {\n                        if (++refused >= 2) return')
replace(p, '''                    slowUntilNs = System.nanoTime() + 10_000_000_000L
                    if (!built.raw) return''',
    '''                    slowUntilNs = System.nanoTime() + if (PlatformFeatures.desktop) 10_000_000_000L else 2_000_000_000L
                    if (!PlatformFeatures.desktop || !built.raw) return''')
# Keep idle preparation gentle: foreground requests always win.
replace(p, '                delay(maxOf(30L, elapsed / 1_000_000))',
    '                delay(maxOf(if (PlatformFeatures.desktop) 30L else 45L, elapsed / 1_000_000))')

# In performance mode an explicit Pre-render requests a short raw-memory
# window and stops after the soft time budget. Full pre-render remains
# available by disabling Instant playback in the long-press Play menu.
replace(p, '        val divisor = state.performancePreviewDivisor()\n        val (width, height)',
    '''        val quick = onReady == null && !PlatformFeatures.desktop && state.settings.lighterPreview &&
            state.settings.smoothPlayback && !state.settings.fullMotionBlur
        val divisor = state.performancePreviewDivisor()
        val (width, height)''')
replace(p, '        val onDisk = runCatching { diskBudget(folder.usableSpace) }.getOrDefault(0L)',
    '        val onDisk = if (quick) 0L else runCatching { diskBudget(folder.usableSpace) }.getOrDefault(0L)')
replace(p, '        val budget = maxOf(memory, onDisk)',
    '        val budget = if (quick) quickPreviewBudget(memory) else maxOf(memory, onDisk)')
replace(p, '        val range = (if (onReady != null) state.frame.coerceIn(0, maxOf(scene.lastFrame, 0)) else expected.first)..maxOf(scene.lastFrame, 0)',
    '''        val range = if (quick) quickPreviewRange(scene.lastFrame, state.frame, scene.fps)
            else (if (onReady != null) state.frame.coerceIn(0, maxOf(scene.lastFrame, 0)) else expected.first)..maxOf(scene.lastFrame, 0)''')
replace(p, '        val rawPreview = onReady != null && !PlatformFeatures.desktop && state.settings.lighterPreview &&',
    '        val rawPreview = (quick || onReady != null) && !PlatformFeatures.desktop && state.settings.lighterPreview &&')
replace(p, 'val kept = store?.takeIf { onReady == null && paused && !automatic',
    'val kept = store?.takeIf { !quick && onReady == null && paused && !automatic')
replace(p, '} ?: FrameStore(range.first, memory, raw = rawPreview && rawPreviewFits(range.count(), width, height, memory))',
    '} ?: FrameStore(range.first, if (quick) budget else memory, raw = rawPreview && rawPreviewFits(range.count(), width, height, if (quick) budget else memory))')
replace(p, 'width, height, cell, next.accurateBlur, built) { resources = it }',
    'width, height, cell, next.accurateBlur, built, if (quick) started + QUICK_PREVIEW_NS else Long.MAX_VALUE) { resources = it }')
replace(p, '                                     ready: (Long) -> Unit): Outcome =',
    '                                     deadlineNs: Long, ready: (Long) -> Unit): Outcome =')
replace(p, '                        if (stopRequested) return@coroutineScope keep() ?: Outcome.Stopped',
    '''                        if (stopRequested) return@coroutineScope keep() ?: Outcome.Stopped
                        if (System.nanoTime() >= deadlineNs && (built.count > 0 || pending != null))
                            return@coroutineScope keep() ?: Outcome.Full''')

# Fast preview does not repeatedly allocate/resize a SurfaceView.
p = 'android/src/main/kotlin/app/absentmotion/platform/AndroidPlatform.kt'
replace(p, '    val createdAt = androidx.compose.runtime.remember { engine.requested.value.first }',
    '''    val createdAt = androidx.compose.runtime.remember { engine.requested.value.first }
    val bufferRequest = androidx.compose.runtime.remember { intArrayOf(-1, -1) }''')
replace(p, '            android.view.SurfaceView(context).apply {\n                surfaceView = this',
    '            android.view.SurfaceView(context).apply {\n                bufferRequest[0] = -1; bufferRequest[1] = -1\n                surfaceView = this')
replace(p, '''            if (divisor > 1 && size.width > 0) view.holder.setFixedSize((size.width / divisor).coerceAtLeast(1), (size.height / divisor).coerceAtLeast(1))
            else view.holder.setSizeFromLayout()''',
    '''            val fixed = divisor > 1 && size.width > 0 && size.height > 0
            val w = if (fixed) (size.width / divisor).coerceAtLeast(1) else 0
            val h = if (fixed) (size.height / divisor).coerceAtLeast(1) else 0
            if (bufferRequest[0] != w || bufferRequest[1] != h) {
                if (fixed) view.holder.setFixedSize(w, h) else view.holder.setSizeFromLayout()
                bufferRequest[0] = w; bufferRequest[1] = h
            }''')

# Coalesce expensive layer-handle queries during rapid scrubbing. Direct
# manipulation retains the immediate path.
p = 'shared/kotlin/app/absentmotion/ui/editor/Preview.kt'
replace(p, '''            if (timeMs == null) return@collectLatest
            quad = state.selectedId?.let''',
    '''            if (timeMs == null) return@collectLatest
            if (mobilePerformance && gesture == IDLE) delay(16)
            quad = state.selectedId?.let''')
replace(p, '''            if (timeMs == null) return@collectLatest
            val boxes = multiIds.mapNotNull''',
    '''            if (timeMs == null) return@collectLatest
            if (mobilePerformance && gesture == IDLE) delay(16)
            val boxes = multiIds.mapNotNull''')
# Do not repeat audio frame notifications between displayed timeline ticks.
p = 'shared/kotlin/app/absentmotion/ui/editor/EditorScreen.kt'
replace(p, '                shown = state.frame\n                audio?.frameShown(shown, state.scene.frameStart(shown))',
    '''                val nextShown = state.frame
                if (shown != nextShown) audio?.frameShown(nextShown, state.scene.frameStart(nextShown))
                shown = nextShown''')

# Reduce secondary decoder churn: the original implementation opened a
# second, full-resolution decoder 200ms after pausing. Keep proxy frames
# in lightweight mode; normal quality mode and original-media exports
# retain their existing behaviour.
p = 'android/src/main/kotlin/app/absentmotion/media/VideoLibrary.kt'
replace(p, '    private val context = context.applicationContext\n    private val scope =',
    '''    private val context = context.applicationContext
    private fun lightPreview(): Boolean = app.absentmotion.library.AppSettings.lighterPreview(context)
    private val scope =''')
replace(p, 'if (spareDecoders.size > MAX_SPARE_DECODERS)',
    'if (spareDecoders.size > if (lightPreview()) 2 else MAX_SPARE_DECODERS)')
replace(p, '                        if (latest !== request) { latest?.let { requests.trySend(it) }; continue }',
    '''                        if (lightPreview()) {
                            decoderLock.withLock { sharp?.close(); sharp = null }
                            continue
                        }
                        if (latest !== request) { latest?.let { requests.trySend(it) }; continue }''')
replace(p, 'if (!request.playing && proxy != null && !publishedSharp) {',
    'if (!lightPreview() && !request.playing && proxy != null && !publishedSharp) {')
replace(p, 'if (latest === request && !stopped) queue.trySend(Triple(request, layer, true))',
    'if (!lightPreview() && latest === request && !stopped) queue.trySend(Triple(request, layer, true))')
replace(p, 'request.scene.videoSamples(request.timeMs, request.playing, request.warm).also',
    'request.scene.videoSamples(request.timeMs, request.playing, request.warm, if (lightPreview()) 250 else 1000, if (lightPreview()) 2 else Int.MAX_VALUE).also')
p = 'shared/kotlin/app/absentmotion/media/PreviewVideoStamp.kt'
replace(p, 'internal fun Scene.videoSamples(timeMs: Int, playing: Boolean, warm: Boolean): List<VideoSample> {',
    'internal fun Scene.videoSamples(timeMs: Int, playing: Boolean, warm: Boolean, warmMs: Int = WARM_MS, maxWarm: Int = Int.MAX_VALUE): List<VideoSample> {')
replace(p, 'track.endMs > timeMs - WARM_MS && track.startMs <= timeMs + WARM_MS',
    'track.endMs > timeMs.toLong() - warmMs && track.startMs <= timeMs.toLong() + warmMs')
replace(p, '(1..fps * WARM_MS / 1000).asSequence()',
    '(1..fps * warmMs.coerceIn(0, WARM_MS) / 1000).asSequence()')
replace(p, 'return now + near.distinctBy { it.layer.id }.filter { sample -> sample.layer.id !in activeIds }',
    'return now + near.distinctBy { it.layer.id }.filter { sample -> sample.layer.id !in activeIds }.take(maxWarm.coerceAtLeast(0))')

p = 'shared/kotlin/app/absentmotion/library/AppSettings.kt'
replace(p, 'get() = backgroundPreviewState ?: !lighterPreview',
    'get() = backgroundPreviewState ?: (!lighterPreview || smoothPlayback)')
replace(p, 'prefs.getBoolean("checkUpdates", true)', 'prefs.getBoolean("checkUpdates", false)')
replace(p, 'prefs.getBoolean("updatesAsked", false)', 'prefs.getBoolean("updatesAsked", true)')
# Keep source distribution and community functionality, but disable
# unrelated upstream application binary checks for this independent fork.
replace(p, 'val autoUpdateCheck: Boolean get() = updatesAskedState && checkUpdatesState',
    'val autoUpdateCheck: Boolean get() = false')

# Remove in-app repository navigation, app-update prompts and background
# README queries. The license text, notices, attribution and user-requested
# community asset downloads remain intact.
replace('shared/kotlin/app/absentmotion/ui/home/AboutScreen.kt',
    '            Link(stringResource(R.string.project_home_page), HOME_PAGE)\n            Spacer(Modifier.height(16.dp))\n', '')
p = 'shared/kotlin/app/absentmotion/ui/home/ReportSheet.kt'
replace(p, 'ReportLinkButton(stringResource(R.string.report_github)) { runCatching { opener.openUri(found.issues) } }\n', '', count=2)
replace(p, '''    var found by remember { mutableStateOf(ReportLinks.stored(context)) }
    LaunchedEffect(Unit) { found = withContext(Dispatchers.IO) { ReportLinks.refresh(context) } }
    return found''',
    '    return remember(context) { ReportLinks.stored(context) }')
p = 'shared/kotlin/app/absentmotion/ui/home/ToolsTab.kt'
replace(p, '    val github = stringResource(R.string.tools_github)\n', '')
replace(p, 'val message = stringResource(R.string.tools_suggestions, github, form, discord)',
    'val message = stringResource(R.string.x7a_tool_suggestions, form, discord)')
replace(p, 'listOf(github to "$HOME_PAGE/issues/new/choose", form to found.feature, discord to found.discord)',
    'listOf(form to found.feature, discord to found.discord)')
p = 'shared/kotlin/app/absentmotion/ui/home/SettingsPage.kt'
replace(p, '            CardButton(stringResource(R.string.update_check_now), Modifier.weight(1f), primary = true, busy = Updates.checking) { Updates.check(context, settings, manual = true) }\n', '')
replace(p, '''                    Appear(1) {
                        SettingsBubble {
                            Column(Modifier.padding(vertical = 4.dp)) {
                                SwitchRow(stringResource(R.string.update_check_on_open), settings.autoUpdateCheck, enabled = true) { settings.chooseUpdates(it) }
                            }
                        }
                    }
''', '')
p = 'shared/kotlin/app/absentmotion/ui/home/SettingsDrawer.kt'
replace(p, '            Pill(stringResource(R.string.update_check_now), Am.Navy, Am.OnNavy, Modifier.weight(1f, fill = false), pad = 12.dp, busy = Updates.checking) { Updates.check(context, settings, manual = true) }\n', '')
replace(p, '''            val on = settings.autoUpdateCheck
            Pill(
                stringResource(if (on) R.string.settings_auto_check_on else R.string.settings_auto_check_off), Am.Card, Am.HomeInk,
                Modifier.toggleable(value = on, role = androidx.compose.ui.semantics.Role.Switch) { settings.chooseUpdates(it) },
            )
''', '')
replace(p, '''    SwitchRow(stringResource(R.string.update_check_on_open), settings.autoUpdateCheck, enabled = true) { settings.chooseUpdates(it) }
    Divider(10.dp)
    ActionRow(stringResource(R.string.update_check_now), busy = Updates.checking) { Updates.check(context, settings, manual = true) }
''', '')
p = 'shared/kotlin/app/absentmotion/ui/onboarding/Onboarding.kt'
replace(p, '                        settings.chooseUpdates(settings.checkUpdates)', '                        settings.chooseUpdates(false)')
replace(p, '            UpdateChoice(settings)\n            Spacer(Modifier.height(10.dp))\n', '')
replace('shared/kotlin/app/absentmotion/desk/DeskMenu.kt',
    '            DeskMenuItem(t(R.string.update_check_now)) { host.checkForUpdate() },\n', '')
p = 'android/src/main/kotlin/app/absentmotion/MainActivity.kt'
replace(p, '        Updater.atLaunch(applicationContext, open = intent.action == UpdateService.OpenUpdate)\n', '')
replace(p, '                    LaunchedEffect(settings.autoUpdateCheck) { if (settings.autoUpdateCheck) Updates.atStart(applicationContext, settings) }\n', '')
replace(p, '                if (Updater.fromNotification && !Updater.hidden && Updater.busy) UpdateDialog()\n                else if (problemShown) Unit',
    '                if (problemShown) Unit')
replace(p, '                    } else if (settings.updatesAsked) { UpdateDialog(); app.absentmotion.ui.home.PackUpdateAlert(settings) { engine } } else UpdateAskDialog(settings)',
    '                    }')
replace(p, '        if (intent.action == UpdateService.OpenUpdate) Updater.atLaunch(applicationContext, open = true)\n', '')
replace(p, 'override fun checkForUpdate() = app.absentmotion.ui.home.Updates.check(this@MainActivity, settings, manual = true)',
    'override fun checkForUpdate() = Unit')
p = 'shared/kotlin/app/absentmotion/ui/editor/effects/EffectBrowser.kt'
replace(p, '''        Text(stringResource(R.string.added_effect_guide), Modifier.handCursor().clickable {
            runCatching { links.openUri("https://github.com/Comett1225/AbsentMotion-Community/blob/main/effects/README.md") }
        }.padding(vertical = 8.dp), color = Am.Accent, fontSize = 14.sp)
''', '')
p = 'shared/res/values/strings.xml'
replace(p, '<string name="x7a_smooth_playback">Smooth playback (render first)</string>',
    '''<string name="x7a_smooth_playback">Instant playback + quick cache</string>
    <string name="x7a_tool_suggestions">Got any tool suggestions? Leave them on %1$s or %2$s.</string>
    <string name="x7a_quick_preview">Quick preview</string>''')
p = 'shared/kotlin/app/absentmotion/ui/editor/RenderPreview.kt'
replace(p, '    val label = stringResource(if (status == PreviewCache.PreRender.Rendering) R.string.preview_cache_cancel_render else R.string.prerender)',
    '''    val quick = !app.absentmotion.platform.PlatformFeatures.desktop && state.settings.lighterPreview &&
        state.settings.smoothPlayback && !state.settings.fullMotionBlur
    val previewLabel = if (quick) R.string.x7a_quick_preview else R.string.prerender
    val label = stringResource(if (status == PreviewCache.PreRender.Rendering) R.string.preview_cache_cancel_render else previewLabel)''')
replace(p, 'else stringResource(R.string.prerender),\n            color = when (status)',
    'else stringResource(previewLabel),\n            color = when (status)')

# Add focused tests, including limits on large projects and integer safety.
add('android/src/test/kotlin/app/absentmotion/editor/QuickPreviewTest.kt', '''package app.absentmotion.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class QuickPreviewTest {
    @Test fun smallWindowsDoNotDependOnProjectDuration() {
        for (fps in listOf(1, 24, 30, 60, 120, 240)) {
            for (last in listOf(0, 5, 100, 10_000, Int.MAX_VALUE)) {
                for (frame in listOf(-10, 0, 1, last / 2, last - 1, last, Int.MAX_VALUE)) {
                    val range = quickPreviewRange(last, frame, fps)
                    assertEquals(frame.coerceIn(0, last), range.first)
                    assertTrue(range.last <= last)
                    assertTrue(range.count() in 1..8)
                }
            }
        }
    }
    @Test fun respectsMemoryLimits() {
        assertEquals(0L, quickPreviewBudget(-1L))
        assertEquals(1024L, quickPreviewBudget(1024L))
        assertEquals(24L * 1024 * 1024, quickPreviewBudget(Long.MAX_VALUE))
    }
}
''')

# Every adb subprocess must terminate; the prior CI runner got stuck
# collecting logcat after an unavailable emulator.
p = 'tools/perf_bench.py'
replace(p, 'return subprocess.run(ADB + [str(a) for a in args], capture_output=True, text=True).stdout',
    '''result = subprocess.run(ADB + [str(a) for a in args], capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError("adb " + " ".join(str(a) for a in args) + ": " + result.stderr.strip())
    return result.stdout''')
print('X7a V5 instant playback, bounded preview, decoder and fork UI changes applied')

# Quick cache must not enter the export session, wait for every shader,
# reload media, or seek the source video across the whole project.
p = 'shared/kotlin/app/absentmotion/editor/PreviewCache.kt'
replace(p, '                    folder.listFiles { f -> f.name.startsWith(CACHE_PREFIX) }?.forEach { it.delete() }',
    '                    if (!quick) folder.listFiles { f -> f.name.startsWith(CACHE_PREFIX) }?.forEach { it.delete() }')
replace(p, '                    withContext(Dispatchers.Default) { renderFrames(state.engine, scene, if (kept == null) range else kept.last + 1..range.last, expected.count(), (range.last - built.first + 1).coerceAtLeast(1), width, height, cell, next.accurateBlur, built, if (quick) started + QUICK_PREVIEW_NS else Long.MAX_VALUE) { resources = it } }',
    '''                    withContext(Dispatchers.Default) {
                        if (quick) renderQuickFrames(state, next, range, width, height, cell, built, started + QUICK_PREVIEW_NS)
                        else renderFrames(state.engine, scene, if (kept == null) range else kept.last + 1..range.last, expected.count(),
                            (range.last - built.first + 1).coerceAtLeast(1), width, height, cell, next.accurateBlur, built, Long.MAX_VALUE) { resources = it }
                    }''')
replace(p, '    private class Encoder(private val width: Int, private val height: Int) {',
    '''    private suspend fun renderQuickFrames(state: EditorState, next: CacheKey, range: IntRange, width: Int, height: Int,
                                          cell: Float, built: FrameStore, deadline: Long): Outcome {
        if (!built.raw) return Outcome.Full
        stillNs = 0L
        encodeNs = 0L
        fun current(): Boolean = !stopRequested && !state.playing && state.scene.node === next.scene.node &&
            state.engine.mediaRevision.value == next.resources && System.nanoTime() < deadline
        for (frame in range) {
            currentCoroutineContext().ensureActive()
            if (!current()) return if (stopRequested) Outcome.Stopped else Outcome.Full
            if (!heapRoom(width.toLong() * height * 12)) return Outcome.Full
            val began = System.nanoTime()
            val pixels = state.engine.capturePreviewFrame(next.scene, next.scene.frameStart(frame), width, height, next.accurateBlur, ::current)
                ?: return if (built.count > 0) Outcome.Full else Outcome.Failed
            stillNs += System.nanoTime() - began
            if (!current()) return if (stopRequested) Outcome.Stopped else Outcome.Full
            val encodeStart = System.nanoTime()
            flattenOnChecker(pixels, width, height, cell)
            encodeNs += System.nanoTime() - encodeStart
            if (!built.add(pixels)) return Outcome.Full
            progress = (built.count.toFloat() / range.count()).coerceAtMost(0.99f)
        }
        return Outcome.Done
    }

    private class Encoder(private val width: Int, private val height: Int) {''')
p = 'shared/kotlin/app/absentmotion/ui/editor/PlaybackControl.kt'
replace(p, '            if (preparing) PreviewCache.cancel() else state.togglePlayback()',
    '''            if (preparing) {
                if (!desktop && settings.lighterPreview && settings.smoothPlayback && !settings.fullMotionBlur) {
                    PreviewCache.clear()
                    state.togglePlayback()
                } else PreviewCache.cancel()
            } else state.togglePlayback()''')

# Validate the actual quick-cache path independently from the full-cache
# benchmark. A timeout or a missing first frame is not a pass.
p = 'android/src/debug/kotlin/app/absentmotion/Bench.kt'
replace(p, '            val ready = CompletableDeferred<Unit>()\n            val preparedAt = System.nanoTime()',
    '''            phase("quick") {
                PreviewCache.render(state, activity, CoroutineScope(currentCoroutineContext()))
                val settled = withTimeoutOrNull(2500L) {
                    while (PreviewCache.phase == PreviewCache.Phase.Rendering) delay(8)
                    true
                } == true
                val readyFrame = settled && PreviewCache.covers(state.frame)
                if (!settled) PreviewCache.clear()
                if (readyFrame) 1 else 0
            }
            PreviewCache.remove()
            delay(250)
            val ready = CompletableDeferred<Unit>()
            val preparedAt = System.nanoTime()''')
print('V5 quick preparation now uses nonblocking preview capture, with honest quick-cache benchmark')
