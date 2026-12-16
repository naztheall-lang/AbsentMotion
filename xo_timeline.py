"""Bound work per timeline redraw, reuse media walks and avoid idle screen readback during playback."""
from xo_studio import shared, android, ui, tests, rep, section, Path, new, debug

p=shared/'model/XmlNode.kt'
rep(p, '        @Volatile var media: List<MediaDeclaration>? = null','''        @Volatile var media: List<MediaDeclaration>? = null
        @Volatile var frameRate: Int = 0
        @Volatile var bookmarks: List<Int>? = null''')
rep(p, '    @Volatile internal var keyCache: List<Keyframe>? = null','''    @Volatile internal var references: EngineSceneWalk? = null
    @Volatile internal var keyCache: List<Keyframe>? = null''')
p=shared/'model/Scene.kt'
rep(p, '    val fps: Int get() = node["fps"]?.toIntOrNull()?.takeIf { it > 0 } ?: 30','''    val fps: Int get() {
        val cache = node.sceneCache()
        val existing = cache.frameRate
        if (existing > 0) return existing
        val rate = node["fps"]?.toIntOrNull()?.takeIf { it > 0 } ?: 30
        cache.frameRate = rate
        return rate
    }''')
rep(p, '    val bookmarks: List<Int> get() = node.children.filter { it.name == "bookmark" }.mapNotNull { it["t"]?.toIntOrNull() }.sorted()', '''    val bookmarks: List<Int> get() {
        val cache = node.sceneCache()
        return cache.bookmarks ?: node.children.mapNotNull { if (it.name == "bookmark") it["t"]?.toIntOrNull() else null }
            .sorted().also { cache.bookmarks = it }
    }''')
p=shared/'model/Media.kt'
rep(p,'internal fun XmlNode.walkForEngine(): EngineSceneWalk {','''private val noReferences = EngineSceneWalk(emptyList(), emptySet(), emptySet(), emptyList())

internal fun XmlNode.walkForEngine(): EngineSceneWalk {
    references?.let { return it }''')
rep(p,'''        if (n.name in MarkNodes) return
        if (n.name == "text") fonts += (n["font"] ?: "")''','''        if (n.name in MarkNodes) return
        if (n !== this@walkForEngine && (n.name in Scene.LAYER_TAGS || n.name == "effect")) {
            val subtree = n.walkForEngine()
            if (subtree !== noReferences) {
                if (subtree.fonts.isNotEmpty()) fonts.addAll(subtree.fonts)
                if (subtree.images.isNotEmpty()) images.addAll(subtree.images)
                if (subtree.models.isNotEmpty()) models.addAll(subtree.models)
            }
            return
        }
        if (n.name == "text") fonts += (n["font"] ?: "")''')
rep(p,'    return EngineSceneWalk(fonts.toList(), images, models, children.filter { it.name == "media" }.map(::MediaDeclaration))','''    val media = children.mapNotNull { if (it.name == "media") MediaDeclaration(it) else null }
    val summary = if (fonts.isEmpty() && images.isEmpty() && models.isEmpty() && media.isEmpty()) noReferences
        else EngineSceneWalk(fonts.toList(), images, models, media)
    if (name != "scene") references = summary
    return summary''')
p=ui/'editor/Timeline.kt'
rep(p, '    fun timecode(frame: Int, fps: Int): String {\n        fun two(n: Int) = n.toString().padStart(2, \'0\')','''    private val digits = Array(100) { it.toString().padStart(2, '0') }
    fun timecode(frame: Int, fps: Int): String {
        fun two(n: Int) = digits.getOrNull(n) ?: n.toString().padStart(2, '0')''')
rep(p, '    val onBookmark = marks.any { state.scene.frameAt(it) == state.frame }', '''    val document = state.scene
    val at = state.frame
    val onBookmark = marks.binarySearch { document.frameAt(it).compareTo(at) } >= 0''')
rep(p, 'for (ms in marks) drawBookmark(time.x(ms.toFloat()), outline)', 'drawVisibleMarks(marks, time, outline)', 2)
rep(p,'private fun DrawScope.drawBookmark(x: Float, outline: Path) {','''internal inline fun List<Int>.firstVisible(minimum: Float, position: (Int) -> Float): Int {
    var from = 0
    var to = size
    while (from < to) {
        val mid = (from + to) ushr 1
        if (position(this[mid]) < minimum) from = mid + 1 else to = mid
    }
    return from
}

private fun DrawScope.drawVisibleMarks(marks: List<Int>, time: TimeScale, outline: Path) {
    if (marks.isEmpty()) return
    val edge = 10.dp.toPx()
    val start = marks.firstVisible(-edge) { time.x(it.toFloat()) }
    for (i in start until marks.size) {
        val x = time.x(marks[i].toFloat())
        if (x > size.width + edge) break
        drawBookmark(x, outline)
    }
}

private fun DrawScope.drawBookmark(x: Float, outline: Path) {''')
for half in ['KeyHere.width.toPx()', 'half.x']:
    rep(p,'''        for (keyFrame in frames) {
            val x = time.x(scene.frameStart(keyFrame).toFloat())
            if (x < -'''+half+''' || x > size.width + '''+half+''') continue''','''        val edge = '''+half+'''
        val first = frames.firstVisible(-edge) { time.x(scene.frameStart(it).toFloat()) }
        for (i in first until frames.size) {
            val keyFrame = frames[i]
            val x = time.x(scene.frameStart(keyFrame).toFloat())
            if (x > size.width + edge) break''')
rep(p, '    val whole = measurer.measure(label, style, TextOverflow.Ellipsis, maxLines = 1)\n    val text = if (whole.size.width <= room) whole else measurer.measure(label, style, TextOverflow.Ellipsis, maxLines = 1, constraints = Constraints(maxWidth = room))','    val text = measurer.measure(label, style, TextOverflow.Ellipsis, maxLines = 1, constraints = Constraints(maxWidth = room))')
p=ui/'editor/AudioTimeline.kt'
rep(p,'    val uris = scene.layers.filter { it.kind == "audio" }.mapNotNull { it.node["src"] }.toSet()', '''    val uris = androidx.compose.runtime.remember(scene.node) {
        buildSet { for (layer in scene.layers) if (layer.kind == "audio") layer.node["src"]?.let { add(it) } }
    }''')
rep(p,'        val room = (bottom - top) / 2 - 3.dp.toPx()\n        var x = left + column * kotlin.math.floor((from - left) / column)\n        while (x < to) {\n            val raw = timing.mediaMs((x - left) / pxPerMs.toDouble())','''        val room = (bottom - top) / 2 - 3.dp.toPx()
        val floorHeight = 0.5.dp.toPx()
        val rate = pxPerMs.toDouble()
        var x = left + column * kotlin.math.floor((from - left) / column)
        var raw = timing.mediaMs((x - left) / rate)
        while (x < to) {
            val following = timing.mediaMs((x + column - left) / rate)''')
rep(p, 'val b = a + timing.mediaMs((x + column - left) / pxPerMs.toDouble()) - raw', 'val b = a + following - raw')
rep(p,'val half = max(0.5.dp.toPx(), peaks.peak(a, max(a, b)) * room)','val half = max(floorHeight, peaks.peak(a, max(a, b)) * room)')
rep(p, '            x += column','''            raw = following
            x += column''')
p=android/'platform/AndroidPlatform.kt'
rep(p,'    val still = engine.still?.takeIf { stillKey != null && it.owner == stillKey }\n    val requested by engine.requested.collectAsState()', '''    if (mine != null && presented === mine) return
    val still = engine.still?.takeIf { stillKey != null && it.owner == stillKey } ?: return
    val requested by engine.requested.collectAsState()''')
rep(p,'    val next = requested.second.takeIf { requested.first > createdAt } ?: still?.view\n    if (still != null && next != null && presented !== mine) {', '''    val next = requested.second.takeIf { requested.first > createdAt } ?: still.view
    if (presented !== mine) {''')
rep(p,'            val shot = engine.shownView ?: return@collectLatest','''            if (!engine.canReadStill) return@collectLatest
            val shot = engine.shownView ?: return@collectLatest''')
rep(p,'            val bitmap = android.graphics.Bitmap.createBitmap(frame.width(), frame.height(), android.graphics.Bitmap.Config.ARGB_8888)', '''            val bitmap = try {
                android.graphics.Bitmap.createBitmap(frame.width(), frame.height(), android.graphics.Bitmap.Config.ARGB_8888)
            } catch (_: OutOfMemoryError) { return@collectLatest }''')
rep(p,'                    if (result == android.view.PixelCopy.SUCCESS) engine.still = app.absentmotion.engine.EngineThread.Still(bitmap, shot, stillKey)','''                    if (result == android.view.PixelCopy.SUCCESS && engine.canReadStill && engine.shownView === shot && engine.presented.value === mine) {
                        engine.still = app.absentmotion.engine.EngineThread.Still(bitmap, shot, stillKey)
                    } else bitmap.recycle()''')
p=android/'engine/EngineThread.kt'
rep(p,'    @Volatile private var coveredByBuffer = false','''    @Volatile private var coveredByBuffer = false
    internal val canReadStill: Boolean get() = !closed && !playing && !capturing && !coveredByBuffer''')

# Regression tests for the same position predicate used while drawing the phone timeline.
p=tests/'ui/editor/TimelineRowsTest.kt'
rep(p,'class TimelineRowsTest {','''class TimelineRowsTest {
    @Test fun seekMatchesFullTraversalAndOnlyChecksVisibleKeys() {
        val keys = List(100_000) { it * 3 }
        val random = kotlin.random.Random(117)
        repeat(100) {
            val start = random.nextFloat() * 300_000f
            val scale = .01f + random.nextFloat() * 3f
            fun x(key: Int) = 360f + (key - start) * scale
            val expected = keys.filter { x(it) in -9f..729f }
            var checks = 0
            val first = keys.firstVisible(-9f) { checks++; x(it) }
            val actual = ArrayList<Int>()
            for (i in first until keys.size) {
                if (x(keys[i]) > 729f) break
                actual.add(keys[i])
            }
            assertEquals(expected, actual)
            assertTrue(checks <= 17)
        }
        assertEquals(0, emptyList<Int>().firstVisible(0f) { it.toFloat() })
        assertEquals(1, listOf(2,5,5,5,7).firstVisible(5f) { it.toFloat() })
        assertEquals(3, listOf(1,2,3).firstVisible(4f) { it.toFloat() })
    }
''')
p=tests/'EngineWalkTest.kt'
rep(p,'    @Test fun theSingleScanMatchesTheIndividualWalks()', '''    @Test fun editingOneLayerReusesOnlyUnchangedBranches() {
        val original = scene.node.walkForEngine()
        val shape = scene.node.children.first { it["id"] == "3" }
        val old = shape.walkForEngine()
        val changed = shape.with("fillImage", "next")
        val next = scene.node.copy(children = scene.node.children.map { if (it === shape) changed else it })
        val current = next.walkForEngine()
        assertEquals(scene.node.imageUris(), original.images)
        assertEquals(next.imageUris(), current.images)
        assertEquals(scene.fontNames(), current.fonts)
        assertEquals(true, old === shape.walkForEngine())
        assertEquals(false, original.images == current.images)
        assertEquals(scene.node.imageUris(), scene.node.walkForEngine().images)
    }

    @Test fun markerEditsInvalidateOnlyTheEditedScene() {
        val marked = scene.withBookmarks(listOf(400, 70, 60, 30))
        assertEquals(listOf(30, 60, 70, 400), marked.bookmarks)
        assertEquals(true, marked.bookmarks === marked.bookmarks)
        assertEquals(emptyList<Int>(), scene.bookmarks)
        assertEquals(emptyList<Int>(), marked.withoutBookmarks().bookmarks)
        assertEquals(30, marked.fps)
        assertEquals(60, Scene(marked.node.with("fps", "60")).fps)
        assertEquals(30, marked.fps)
    }

    @Test fun theSingleScanMatchesTheIndividualWalks()''')
# Reuse the editor's last successful, already captured still for a quick preview
# only when the scene, viewport, effect mode and original render are unchanged.
p=shared/'engine/PreviewView.kt'
p.write_text(p.read_text()+'''
internal fun PreviewView.canReuseForPreview(atMs: Int, projectWidth: Int, projectHeight: Int,
    surfaceW: Int, surfaceH: Int, outW: Int, outH: Int, blur: Boolean): Boolean {
    if (timeMs != atMs || accurateBlur != blur || divisor != 1 || surfaceWidth != surfaceW ||
        selectedId != 0L || solo != 0 || pixels || gridSpacing != 0f || guides.isNotEmpty()) return false
    if (!scale.isFinite() || scale <= 0f || !dx.isFinite() || !dy.isFinite() || outW < 1 || outH < 1) return false
    val w = projectWidth * scale
    val h = projectHeight * scale
    return dx >= -.01f && dy >= -.01f && dx + w <= surfaceW + .01f && dy + h <= surfaceH + .01f &&
        w + .5f >= outW && h + .5f >= outH
}
''')
p=android/'engine/EngineThread.kt'
rep(p,'    private var capturing = false','    @Volatile private var capturing = false')
rep(p,'    private var view: PreviewView? = null','    @Volatile private var view: PreviewView? = null')
rep(p, '    class Still(val bitmap: android.graphics.Bitmap, val view: PreviewView, val owner: Any?)', '''    internal class Presented(val node: app.absentmotion.model.XmlNode, val view: PreviewView, val revision: Long)
    @Volatile internal var exactPreview: Presented? = null
        private set
    class Still internal constructor(val bitmap: android.graphics.Bitmap, val view: PreviewView, val owner: Any?, internal val stamp: Presented?)''')
rep(p, '                drawing = v.takeIf { it.accurateBlur }', '''                exactPreview = null
                val revision = pictureRevision.value
                drawing = v.takeIf { it.accurateBlur }''')
rep(p, '                    if (exact) renderedView.value = RenderedView(shownSerial, v.timeMs)', '''                    if (exact) {
                        if (canReadStill && v === renderView && revision == pictureRevision.value) {
                            scene?.let { exactPreview = Presented(it.node, v, revision) }
                        }
                        renderedView.value = RenderedView(shownSerial, v.timeMs)
                    }''')
rep(p, '    suspend fun capturePreviewFrame(document: Scene, timeMs: Int, width: Int, height: Int, accurateBlur: Boolean,', '''    fun reuseShownFrame(document: Scene, at: Int, width: Int, height: Int, blur: Boolean, owner: Any): ByteArray? {
        val image = still ?: return null
        val stamp = image.stamp ?: return null
        if (image.owner !== owner || !canReadStill || stamp !== exactPreview || stamp.node !== document.node ||
            stamp.revision != pictureRevision.value || stamp.view !== image.view || image.view !== requestedView) return null
        val v = image.view
        if (!v.camera && document.layers.any { it.kind == "camera" }) return null
        val src = image.bitmap
        if (!v.canReuseForPreview(at, document.width, document.height, src.width, src.height, width, height, blur)) return null
        return try {
            val scaled = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
            try {
                val canvas = android.graphics.Canvas(scaled)
                canvas.scale(width / (document.width * v.scale), height / (document.height * v.scale))
                canvas.drawBitmap(src, -v.dx, -v.dy, android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG))
                val buffer = ByteBuffer.allocate(scaled.byteCount)
                scaled.copyPixelsToBuffer(buffer)
                buffer.array().takeIf { stamp === exactPreview && canReadStill && stamp.revision == pictureRevision.value }
            } finally { scaled.recycle() }
        } catch (_: OutOfMemoryError) { null }
        catch (_: RuntimeException) { null }
    }

    suspend fun capturePreviewFrame(document: Scene, timeMs: Int, width: Int, height: Int, accurateBlur: Boolean,''')
rep(p, '    fun setScene(next: Scene) {', '''    fun setScene(next: Scene) {
        if (next.node !== exactPreview?.node) exactPreview = null''')
p=android/'platform/AndroidPlatform.kt'
rep(p, '            val shot = engine.shownView ?: return@collectLatest', '''            val stamp = engine.exactPreview
            val shot = engine.shownView ?: return@collectLatest''')
rep(p, 'app.absentmotion.engine.EngineThread.Still(bitmap, shot, stillKey)', 'app.absentmotion.engine.EngineThread.Still(bitmap, shot, stillKey, stamp?.takeIf { it === engine.exactPreview })')
rep('pc/src/standins/kotlin/app/absentmotion/engine/DeskEngineThread.kt', '    fun showBuffer(visible: Boolean) {}', '''    fun reuseShownFrame(document: Scene, at: Int, width: Int, height: Int, blur: Boolean, owner: Any): ByteArray? = null
    fun showBuffer(visible: Boolean) {}''')
p=shared/'editor/PreviewCache.kt'
rep(p, '            var attempt = capture()', '''            val snapshot = if (frame == range.first) state.engine.reuseShownFrame(next.scene,
                next.scene.frameStart(frame), width, height, next.accurateBlur, state) else null
            var attempt = snapshot ?: capture()''')
p=tests/'engine/AdaptivePreviewTest.kt'
rep(p, 'class AdaptivePreviewTest {','''class AdaptivePreviewTest {
    @Test fun onlyCleanUnclippedStillsCanSeedThePreview() {
        val original = PreviewView(75, .5f, 0f, 40f, surfaceWidth = 720)
        fun permitted(view: PreviewView) = view.canReuseForPreview(75, 1440, 1440, 720, 800, 360, 360, false)
        assertEquals(true, permitted(original))
        for (view in listOf(original.copy(selectedId = 2L), original.copy(gridSpacing = 1f), original.copy(dx = -4f),
            original.copy(dy = 95f), original.copy(timeMs = 0), original.copy(scale = .1f),
            original.copy(guides = listOf(SnapGuide(true, 1f, false))), original.copy(divisor = 2),
            original.copy(scale = Float.NaN), original.copy(solo = 1), original.copy(accurateBlur = true),
            original.copy(pixels = true))) assertEquals(false, permitted(view))
    }
''')
