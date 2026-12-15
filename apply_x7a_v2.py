from pathlib import Path

def replace(path, before, after):
    p = Path(path)
    s = p.read_text()
    assert s.count(before) == 1, (path, before[:100], s.count(before))
    p.write_text(s.replace(before, after, 1))

# New installation: the previous CI run did not retain its signing key.
p = 'android/build.gradle.kts'
replace(p, '"app.absentmotion.test"', '"app.absentmotion.x7a.v2"')
replace(p, '"AbsentMotion Test"', '"AbsentMotion X7a V2"')
replace(p, 'versionNameSuffix = "-test"', 'versionNameSuffix = "-x7a-v2"')

p = 'shared/kotlin/app/absentmotion/library/AppSettings.kt'
replace(p, 'if (lighterPreview) PreviewQuality.Half else PreviewQuality.Full', 'if (lighterPreview) { if (app.absentmotion.platform.PlatformFeatures.desktop) PreviewQuality.Half else PreviewQuality.Quarter } else PreviewQuality.Full')
replace(p, 'prefs.getInt(app.absentmotion.media.VideoProxies.SIZE, app.absentmotion.media.ProxyRules.SHORT_SIDE)', 'prefs.getInt(app.absentmotion.media.VideoProxies.SIZE, app.absentmotion.media.VideoProxies.defaultShortSide(context))')
replace(p, '    var backgroundPreview: Boolean', '''    private var smoothPlaybackState by mutableStateOf(if (prefs.contains("x7aSmoothPlayback")) prefs.getBoolean("x7aSmoothPlayback", true) else null)

    var smoothPlayback: Boolean
        get() = smoothPlaybackState ?: (!app.absentmotion.platform.PlatformFeatures.desktop && lighterPreview)
        set(value) { smoothPlaybackState = value; prefs.edit().putBoolean("x7aSmoothPlayback", value).apply() }

    var backgroundPreview: Boolean''')

p = 'shared/kotlin/app/absentmotion/media/VideoProxies.kt'
replace(p, '    fun shortSide(context: Context): Int = prefs(context).getInt(SIZE, ProxyRules.SHORT_SIDE).takeIf { it in ProxyRules.SHORT_SIDES } ?: ProxyRules.SHORT_SIDE', '''    fun defaultShortSide(context: Context): Int = if (!PlatformFeatures.desktop && AppSettings.lighterPreview(context)) 360 else ProxyRules.SHORT_SIDE

    fun shortSide(context: Context): Int = prefs(context).getInt(SIZE, defaultShortSide(context)).takeIf { it in ProxyRules.SHORT_SIDES } ?: defaultShortSide(context)''')
replace(p, 'min(info.width, info.height) >= ProxyRules.MAX_SHORT_SIDE && AppSettings.lighterPreview(context)', 'min(info.width, info.height) >= (if (PlatformFeatures.desktop) ProxyRules.MAX_SHORT_SIDE else short + 1) && AppSettings.lighterPreview(context)')

replace('shared/kotlin/app/absentmotion/model/XmlNode.kt', '        @Volatile var tracks: List<LayerTrack>? = null', '        @Volatile var tracks: List<LayerTrack>? = null\n        @Volatile var videoTracks: List<LayerTrack>? = null')
p = 'shared/kotlin/app/absentmotion/media/PreviewVideoStamp.kt'
replace(p, '    val tracks = layerTracks().filter { track -> track.layer.mediaFill?.let { it.video && !isMissing(it.uri) } == true }', '''    val cache = node.sceneCache()
    val tracks = cache.videoTracks ?: layerTracks().filter { track -> track.layer.mediaFill?.let { it.video && !isMissing(it.uri) } == true }.also { cache.videoTracks = it }''')
replace(p, '    val rest = tracks.filter { track -> now.none { it.track === track } && track.endMs > timeMs - WARM_MS && track.startMs <= timeMs + WARM_MS }', '''    val active = now.mapTo(HashSet()) { it.track }
    val rest = tracks.filter { track -> track !in active && track.endMs > timeMs - WARM_MS && track.startMs <= timeMs + WARM_MS }''')
replace(p, '    return now + near.distinctBy { it.layer.id }.filter { sample -> now.none { it.layer.id == sample.layer.id } }', '''    val activeIds = now.mapTo(HashSet()) { it.layer.id }
    return now + near.distinctBy { it.layer.id }.filter { sample -> sample.layer.id !in activeIds }''')

p = 'android/src/main/kotlin/app/absentmotion/media/VideoLibrary.kt'
replace(p, '    fun previewReady(scene: Scene, timeMs: Int, playing: Boolean): Boolean =\n        scene.videoSamples(timeMs, playing, warm = false).all', '''    private data class ActiveSamples(val scene: Scene, val timeMs: Int, val samples: List<VideoSample>)
    @Volatile private var activeSamples: ActiveSamples? = null

    private fun activeAt(scene: Scene, timeMs: Int, playing: Boolean): List<VideoSample> {
        val cached = activeSamples
        if (cached != null && cached.scene.node === scene.node && cached.timeMs == timeMs) return cached.samples
        return scene.videoSamples(timeMs, playing, warm = false).also { activeSamples = ActiveSamples(scene, timeMs, it) }
    }

    fun previewReady(scene: Scene, timeMs: Int, playing: Boolean): Boolean =
        activeAt(scene, timeMs, playing).all''')
replace(p, '    fun previewShown(scene: Scene, timeMs: Int, playing: Boolean): Boolean =\n        scene.videoSamples(timeMs, playing, warm = false).all', '    fun previewShown(scene: Scene, timeMs: Int, playing: Boolean): Boolean =\n        activeAt(scene, timeMs, playing).all')
replace(p, 'val fps: Int = 0, val warm: Boolean = false,', 'val fps: Int = 0, val warm: Boolean = false, val previewCopy: Boolean = false,')
replace(p, 'scene: Scene, timeMs: Int, smoothing: Smoothing = Smoothing(), fps: Int = 0, draw: suspend () -> T,', 'scene: Scene, timeMs: Int, smoothing: Smoothing = Smoothing(), fps: Int = 0, previewCopy: Boolean = false, draw: suspend () -> T,')
replace(p, 'val request = Request(scene, timeMs, false, smoothing, fps)', 'val request = Request(scene, timeMs, false, smoothing, fps, previewCopy = previewCopy)')
replace(p, 'if (!exact && proxyRevision != VideoProxies.revision.value)', 'if ((!exact || request.previewCopy) && proxyRevision != VideoProxies.revision.value)')
replace(p, 'val wanted = if (exact) exactCopy ?: uri else proxy ?: uri', 'val wanted = if (exact) exactCopy ?: (if (request.previewCopy) proxy ?: uri else uri) else proxy ?: uri')
replace(p, '                val copy = VideoProxies.ready(context, uri, version)?.takeIf { exactCopy == null }', '''                if (request.previewCopy) {
                    exactCopy = null
                    proxy = null
                    proxyRevision = VideoProxies.revision.value
                    decode(request.copy(previewCopy = false), sample, exact = true)
                    return
                }
                val copy = VideoProxies.ready(context, uri, version)?.takeIf { exactCopy == null }''')

# Only preview prerender opts into using generated video proxies.
p = 'android/src/main/kotlin/app/absentmotion/engine/EngineThread.kt'
replace(p, 'atFrame(document, timeMs, smoothing, fps) { engine().previewStill(timeMs.toDouble(), width, height, accurateBlur) }', 'atFrame(document, timeMs, smoothing, fps, previewCopy = true) { engine().previewStill(timeMs.toDouble(), width, height, accurateBlur) }')
replace(p, 'fps: Int, draw: () -> T): T {', 'fps: Int, previewCopy: Boolean = false, draw: () -> T): T {')
replace(p, 'videos.withExact(document, timeMs, smoothing, fps) { run() }', 'videos.withExact(document, timeMs, smoothing, fps, previewCopy = previewCopy) { run() }')

p = 'shared/kotlin/app/absentmotion/editor/PreviewDependencies.kt'
replace(p, 'playhead: Int, run: Int = 1): List<Int>', 'playhead: Int, run: Int = 1, limit: Int = Int.MAX_VALUE): List<Int>')
replace(p, 'while (ahead <= end || behind >= 0) {', 'while (size < limit && (ahead <= end || behind >= 0)) {')
replace(p, 'repeat(2 * step) { if (ahead <= end) add(ahead++) }', 'repeat(2 * step) { if (size < limit && ahead <= end) add(ahead++) }')
replace(p, 'for (frame in from..behind) add(frame)', 'for (frame in from..behind) { if (size >= limit) break; add(frame) }')
p = 'shared/kotlin/app/absentmotion/editor/PreviewCache.kt'
replace(p, 'val order = previewOrder(next.scene.lastFrame, at, if (built.raw) 30 else 1)', 'val order = previewOrder(next.scene.lastFrame, at, if (built.raw) 30 else 1, if (built.raw) Int.MAX_VALUE else 120)')
replace(p, 'if (!built.raw || ++refused >= 20) { refused = 0; index++; continue }', '''if (!built.raw) {
                        if (++refused >= 4) return
                        index++
                        continue
                    }
                    if (++refused >= 20) { refused = 0; index++; continue }''')

replace(p, 'fun render(state: EditorState, context: Context, scope: CoroutineScope) {', 'fun render(state: EditorState, context: Context, scope: CoroutineScope, onReady: (() -> Unit)? = null) {')
replace(p, 'val range = expected.first..maxOf(scene.lastFrame, 0)', 'val range = (if (onReady != null) state.frame.coerceIn(0, maxOf(scene.lastFrame, 0)) else expected.first)..maxOf(scene.lastFrame, 0)')
replace(p, '            toast(app, rangeLabel(app, scene.fps))\n            return', '            toast(app, rangeLabel(app, scene.fps))\n            if (covers(state.frame)) onReady?.invoke()\n            return')
replace(p, '                finish(app, next.copy(resources = resources), built, width, height, outcome, scene.lastFrame, scene.fps)', '''                finish(app, next.copy(resources = resources), built, width, height, outcome, scene.lastFrame, scene.fps)
                if ((outcome == Outcome.Done || outcome == Outcome.Full) && phase == Phase.Ready && !paused && key == keyOf(state) && covers(state.frame)) onReady?.invoke()''')
replace(p, 'val kept = store?.takeIf { paused && !automatic', 'val kept = store?.takeIf { onReady == null && paused && !automatic')

p = 'shared/kotlin/app/absentmotion/ui/editor/PlaybackControl.kt'
replace(p, 'import androidx.compose.runtime.Composable', '''import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.geometry.Offset
import app.absentmotion.editor.PreviewCache
import app.absentmotion.editor.EditorPanel
import app.absentmotion.model.XmlNode
import kotlinx.coroutines.flow.first''')
replace(p, '@Composable\ninternal fun PlaybackControl', '''private fun needsSmoothPreview(node: XmlNode): Boolean {
    if (node["hidden"] == "true") return false
    return node.name == "effect" || node["fillVideo"] != null || node.children.any(::needsSmoothPreview)
}

@Composable
internal fun PlaybackControl''')
replace(p, '    val active = state.playing || state.countInRemaining > 0', '''    val context = LocalContext.current
    val scope = LocalEditorScope.current
    val preparing = !desktop && PreviewCache.phase == PreviewCache.Phase.Rendering
    val heavy = remember(state.scene.node) { needsSmoothPreview(state.scene.node) }
    var cacheOnly by remember(state) { mutableStateOf(false) }
    val active = state.playing || state.countInRemaining > 0 || preparing
    fun eligible(): Boolean = !desktop && settings.smoothPlayback && heavy && state.scene.lastFrame > 1 && !state.lookOnly &&
        state.tutorialAnimation == null && settings.countIn == 0 && !state.exportOpen && state.soloMode == 0 && !state.pixelMode && !state.gridMode &&
        state.canvasZoom == 1f && state.canvasPan == Offset.Zero && state.drawing == null && state.panel != EditorPanel.EditText &&
        (state.cameraMode || state.scene.layers.none { it.kind == "camera" }) && PreviewCache.fit > 0f
    fun playCached() {
        cacheOnly = true
        state.playing = true
    }
    LaunchedEffect(cacheOnly, state.playing) {
        if (!state.playing) { cacheOnly = false; return@LaunchedEffect }
        if (cacheOnly) {
            snapshotFlow { !cacheMatches(state, state.engine.mediaRevision.value) || !PreviewCache.covers(state.frame) }.first { it }
            state.playing = false
        }
    }''')
replace(p, '        ) { state.togglePlayback() }', '''        ) {
            when {
                preparing -> PreviewCache.cancel()
                active -> state.togglePlayback()
                eligible() -> {
                    if (state.frame >= state.scene.lastFrame) state.frame = 0
                    val start = state.frame
                    val scene = state.scene.node
                    if (PreviewCache.phase == PreviewCache.Phase.Ready && !PreviewCache.automatic && !PreviewCache.paused &&
                        PreviewCache.key == PreviewCache.keyOf(state) && PreviewCache.covers(start)) playCached()
                    else PreviewCache.render(state, context, scope) {
                        if (eligible() && state.scene.node === scene && state.frame == start) playCached()
                    }
                }
                else -> state.togglePlayback()
            }
        }''')
replace(p, '            if (!desktop) DropdownMenuItem(text = { Text(stringResource(R.string.desk_loop)) }', '''            if (!desktop) DropdownMenuItem(text = { Text(stringResource(R.string.x7a_smooth_playback)) }, trailingIcon = { if (settings.smoothPlayback) Text("✓", color = Am.Accent) }, colors = colors, onClick = { settings.smoothPlayback = !settings.smoothPlayback; open = false })
            if (!desktop) DropdownMenuItem(text = { Text(stringResource(R.string.desk_loop)) }''')
replace('shared/res/values/strings.xml', '</resources>', '    <string name="x7a_smooth_playback">Smooth playback (render first)</string>\n</resources>')
p = 'android/src/test/kotlin/app/absentmotion/editor/PreviewDependenciesTest.kt'
replace(p, '    @Test fun sparseFramesAreIndependentAndEvictionIsBounded()', '''    @Test fun mobilePreparationHasABoundedWindowEvenOnLongProjects() {
        val order = previewOrder(1_000_000, 400_000, limit = 120)
        assertEquals(120, order.size)
        assertEquals(120, order.toSet().size)
        assertEquals(listOf(400001, 400002, 399999), order.take(3))
        assertTrue(order.all { kotlin.math.abs(it - 400000) <= 120 })
        assertTrue(previewOrder(100, 50, limit = 0).isEmpty())
    }

    @Test fun sparseFramesAreIndependentAndEvictionIsBounded()''')
print('X7a V2 effect-cache and clip optimisations applied')
