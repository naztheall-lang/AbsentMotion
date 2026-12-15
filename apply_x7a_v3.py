from pathlib import Path

def replace(path, before, after):
    p = Path(path)
    s = p.read_text()
    assert s.count(before) == 1, (path, before[:100], s.count(before))
    p.write_text(s.replace(before, after, 1))

# Keep the previous APK and its projects intact; temporary CI signing keys cannot update it.
p = 'android/build.gradle.kts'
replace(p, '"app.absentmotion.x7a.v2"', '"app.absentmotion.x7a.v3"')
replace(p, '"AbsentMotion X7a V2"', '"AbsentMotion X7a V3"')
replace(p, '"-x7a-v2"', '"-x7a-v3"')

# First declaration wins, exactly like the previous firstOrNull implementation.
replace('shared/kotlin/app/absentmotion/model/XmlNode.kt', '        @Volatile var media: List<MediaDeclaration>? = null', '        @Volatile var media: List<MediaDeclaration>? = null\n        @Volatile var mediaByUri: Map<String, MediaDeclaration>? = null')
replace('shared/kotlin/app/absentmotion/model/Scene.kt', '    fun media(uri: String): MediaDeclaration? = media.firstOrNull { it.uri == uri }', '''    fun media(uri: String): MediaDeclaration? {
        val cache = node.sceneCache()
        val index = cache.mediaByUri ?: buildMap {
            for (item in media) if (!containsKey(item.uri)) put(item.uri, item)
        }.also { cache.mediaByUri = it }
        return index[uri]
    }''')

p = 'shared/kotlin/app/absentmotion/editor/PreviewCache.kt'
replace(p, 'fun diskBudget(free: Long): Long =', '''internal fun rawPreviewFits(frames: Int, width: Int, height: Int, budget: Long): Boolean {
    if (frames <= 0 || width <= 0 || height <= 0 || budget <= 0) return false
    val pixels = width.toLong() * height
    return pixels <= 262144L && frames.toLong() <= budget / (pixels * 4L)
}

fun diskBudget(free: Long): Long =''')
replace(p, '        val next = keyOf(state)\n        val cell = checkerCell\n        val kept', '''        val rawPreview = onReady != null && !PlatformFeatures.desktop && state.settings.lighterPreview &&
            rawPreviewFits(range.count(), width, height, budget)
        val next = keyOf(state)
        val cell = checkerCell
        val kept''')
replace(p, 'FrameStore(range.first, budget, java.io.File(folder, CACHE_PREFIX + System.nanoTime() + ".bin"))', 'FrameStore(range.first, budget, java.io.File(folder, CACHE_PREFIX + System.nanoTime() + ".bin"), raw = rawPreview)')
replace(p, '} ?: FrameStore(range.first, memory)\n                made = built', '} ?: FrameStore(range.first, memory, raw = rawPreview && rawPreviewFits(range.count(), width, height, memory))\n                made = built')
replace(p, 'val encoders = arrayOf(Encoder(width, height), Encoder(width, height))', 'val encoders = if (built.raw) emptyArray() else arrayOf(Encoder(width, height), Encoder(width, height))')
replace(p, '                        val encoder = encoders[index and 1]\n                        pending = async(Dispatchers.Default) {\n                            val began = System.nanoTime()\n                            encoder.encode(pixels, cell).also { encodeNs += System.nanoTime() - began }\n                        }', '''                        pending = async(Dispatchers.Default) {
                            val began = System.nanoTime()
                            val bytes = if (built.raw) pixels.also { flattenOnChecker(it, width, height, cell) }
                                else encoders[index and 1].encode(pixels, cell)
                            bytes.also { encodeNs += System.nanoTime() - began }
                        }''')
replace(p, '''        val made = if (store.raw) {
            Decoded(null, (try { rawFrameImage(bytes, width, height) } catch (_: OutOfMemoryError) { null }) ?: return null)
        } else {''', '''        val made = if (store.raw && !PlatformFeatures.desktop) {
            // Smooth-preview frames have already been flattened to opaque RGBA.
            // Use the same bounded bitmap pool as compressed previews.
            if (bytes.size.toLong() != width.toLong() * height * 4L) return null
            val bitmap = try {
                (reuse ?: Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)).apply {
                    copyPixelsFromBuffer(ByteBuffer.wrap(bytes))
                }
            } catch (_: OutOfMemoryError) { return null }
            Decoded(bitmap, bitmap.asImageBitmap())
        } else if (store.raw) {
            Decoded(null, (try { rawFrameImage(bytes, width, height) } catch (_: OutOfMemoryError) { null }) ?: return null)
        } else {''')

p = 'android/src/test/kotlin/app/absentmotion/editor/PreviewCacheTest.kt'
replace(p, '    @Test fun theBudgetIsAShareOfTheMemoryClassWithAHardCap()', '''    @Test fun rawPreviewsOnlyFitWithEnoughSpaceAndBoundedDimensions() {
        val frameBytes = 135L * 240 * 4
        assertTrue(rawPreviewFits(360, 135, 240, frameBytes * 360))
        assertFalse(rawPreviewFits(360, 135, 240, frameBytes * 360 - 1))
        assertTrue(rawPreviewFits(1, 512, 512, 1048576))
        assertFalse(rawPreviewFits(1, 513, 512, Long.MAX_VALUE))
        assertFalse(rawPreviewFits(Int.MAX_VALUE, Int.MAX_VALUE, Int.MAX_VALUE, Long.MAX_VALUE))
        assertFalse(rawPreviewFits(0, 135, 240, Long.MAX_VALUE))
        assertFalse(rawPreviewFits(1, 0, 240, Long.MAX_VALUE))
    }

    @Test fun theBudgetIsAShareOfTheMemoryClassWithAHardCap()''')

# Debug-only test hooks; never included in the signed release.
p = 'android/src/debug/kotlin/app/absentmotion/TestHooks.kt'
replace(p, '        if (intent.hasExtra("previewCopies")) activity.settings.previewCopies = intent.getBooleanExtra("previewCopies", true)', '''        if (intent.getBooleanExtra("x7aBench", false)) {
            activity.settings.lighterPreview = true
            activity.settings.previewQuality = app.absentmotion.library.PreviewQuality.Quarter
            activity.settings.backgroundPreview = false
            activity.settings.previewCopies = true
            activity.settings.useProxies = true
        }
        if (intent.hasExtra("previewCopies")) activity.settings.previewCopies = intent.getBooleanExtra("previewCopies", true)''')
p = 'android/src/debug/kotlin/app/absentmotion/Bench.kt'
replace(p, 'import app.absentmotion.editor.EditorState', '''import app.absentmotion.editor.EditorState
import app.absentmotion.editor.PreviewCache
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.withTimeout''')
replace(p, '        val started = System.nanoTime()\n        val advanced = run()', '''        val cachePlayer = if (name == "cached") PreviewCache.player else null
        val cacheStart = cachePlayer?.shows ?: 0L
        val started = System.nanoTime()
        val advanced = run()''')
replace(p, '        val (renders, distinct) = RenderStats.take()', '''        val (renders, nativeDistinct) = RenderStats.take()
        val distinct = if (cachePlayer != null) (cachePlayer.shows - cacheStart).toInt() else nativeDistinct''')
replace(p, '        delay(1000)\n        phase("scrub")', '''        if (activity.intent.getBooleanExtra("x7aBench", false)) {
            state.frame = 0
            state.selectedId = null
            delay(1000)
            val ready = CompletableDeferred<Unit>()
            val preparedAt = System.nanoTime()
            PreviewCache.render(state, activity, CoroutineScope(currentCoroutineContext())) { ready.complete(Unit) }
            try { withTimeout(600_000L) { ready.await() } } finally {
                if (!ready.isCompleted) PreviewCache.cancel()
            }
            check(PreviewCache.covers(0) && PreviewCache.player != null) { "No cached preview" }
            Log.i("AMBench", "cache prepared ms=${(System.nanoTime() - preparedAt) / 1_000_000} last=${PreviewCache.last}")
            phase("cached") {
                val start = state.frame
                state.playing = true
                delay(seconds * 1000L)
                state.playing = false
                state.frame - start
            }
            PreviewCache.remove()
        }
        delay(1000)
        phase("scrub")''')
replace('tools/perf_bench.py', '    extras = (["--ez", "previewCopies",', '    extras = (["--ez", "x7aBench", "true"] if os.environ.get("AM_X7A_BENCH") == "1" else []) + (["--ez", "previewCopies",')
print('X7a V3 raw-cache, media-index and debug performance checks applied')
