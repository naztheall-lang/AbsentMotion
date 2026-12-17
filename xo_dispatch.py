"""Submit queued decoder work before spending a render on an old source frame."""
from xo_watch import shared, android, ui, cpp, tests, rep, section, Path, new, debug
rep('android/build.gradle.kts','versionNameSuffix = "-xo5"', 'versionNameSuffix = "-xo6"')
p = shared / 'media/VideoDecoder.kt'
# MediaCodec can return an adjacent timestamp at a seek or the last frame.
# The seek key is still useful for reuse, but never use it to verify content.
rep(p, '    val resolvedPts: Long? get() = currentPts.takeUnless { it == Long.MIN_VALUE }', '''    var resolvedPts: Long? = null
        private set''')
rep(p, '        currentPts = if (pts > wanted', '        resolvedPts = pts\n        currentPts = if (pts > wanted')
rep(p, '        currentPts = wanted\n', '        resolvedPts = wanted\n        currentPts = wanted\n')
p = android / 'media/VideoLibrary.kt'
rep(p, 'val stamp = if (exact) null else DecodedStamp(uri, source.timestamps, source.resolvedPts ?: pts)',
    'val stamp = if (exact) null else source.resolvedPts?.let { DecodedStamp(wanted, source.timestamps, it) }')
# Warm upcoming clips but don't notify a second draw of the current scene just
# because a not-yet-visible video decoded. The next setView will use it directly.
rep(p, '                if (!obsolete() && (!request.playing || latest === request)) engine.videoFrameReady()', '''                if (!obsolete() && (!request.playing || latest === request) &&
                    activeAt(request.scene, request.timeMs, request.playing).any { it.layer.id == id }) engine.videoFrameReady()''')
p = android / 'engine/EngineThread.kt'
rep(p, '    private val renderPosted = AtomicBoolean(false)', '''    private val renderPosted = AtomicBoolean(false)
    private val queuedCopies = java.util.concurrent.atomic.AtomicInteger()
    private val drawLatest = Runnable {
        renderPosted.set(false)
        renderNow()
    }
    private val submitLatest = Runnable {
        // Yield at most once to copies that are already on their way to this
        // looper. No sleep, lookahead buffer or waiting on a decoder.
        if (!playing || queuedCopies.get() == 0 || !handler.post(drawLatest)) drawLatest.run()
    }''')
rep(p, '''                val fd = withContext(dispatcher) {
                    if (closed || capturing || !accept()) -2
                    else engine().liveCopy(uri, layerId, buffer, standard, range, crop).also { if (it != -2) submitted() }
                }''','''                queuedCopies.incrementAndGet()
                val fd = try {
                    withContext(dispatcher) {
                        if (closed || capturing || !accept()) -2
                        else engine().liveCopy(uri, layerId, buffer, standard, range, crop).also { if (it != -2) submitted() }
                    }
                } finally {
                    queuedCopies.decrementAndGet()
                }''')
rep(p, '''        if (!handler.post {
            renderPosted.set(false)
            renderNow()
        }) renderPosted.set(false)''', '''        if (!handler.post(submitLatest)) renderPosted.set(false)''')
# Playing stamps allow the timeline to progress. The decode callback must still
# correct a held picture if its actual source time did not match at submission.
rep(p, '    internal fun videoFrameReady() {', '''    @Volatile private var correctVideoSerial = -1L

    internal fun videoFrameReady() {''')
rep(p,'if (playing && renderedView.value.serial == viewSerial.get() && renderedView.value.timeMs >= 0) return',
       'if (playing && correctVideoSerial == viewSerial.get() && renderedView.value.timeMs >= 0) return')
rep(p,'val validSample = !RenderStats.recording || mediaScene?.let { videos?.framesMatch(it, v.timeMs) } != false',
    '''val verifyVideo = playing || RenderStats.recording
                val validSample = verifyVideo && mediaScene?.let { videos?.framesMatch(it, v.timeMs) } != false''')
rep(p, '                    lastRenderMs = (System.nanoTime() - started) / 1e6', '''                    correctVideoSerial = if (validSample) shownSerial else -1L
                    lastRenderMs = (System.nanoTime() - started) / 1e6''')
# A custom tool enumerating the current project previously made up to 64
# synchronous graphics-thread round trips. Use the engine's batched API.
p = ui / 'editor/MediaTab.kt'
rep(p, '''        var measured = 0
        return s.layers.take(500).map { layer ->
            val at = layer.at(now, s.fps)
            val bounds = if (layer.activeAt(now) && measured++ < 64) runCatching { kotlinx.coroutines.runBlocking { engine.layerBounds(layer.id, now) } }.getOrNull() else null''', '''        val layers = s.layers.take(500)
        val measured = layers.asSequence().filter { it.activeAt(now) }.take(64).map { it.id }.toList()
        val boxes = if (measured.isEmpty()) emptyMap() else runCatching {
            val values = kotlinx.coroutines.runBlocking { engine.layerBounds(measured.toLongArray(), now) }
            measured.zip(values).toMap()
        }.getOrDefault(emptyMap())
        return layers.map { layer ->
            val at = layer.at(now, s.fps)
            val bounds = boxes[layer.id]''')
p = debug / 'Bench.kt'
rep(p, '''            for (i in 1..steps) {
                state.frame = (i * 2) % last
                delay(16)
            }
            steps''', '''            val deadline = System.nanoTime() + seconds * 2_000_000_000L
            var sent = 0
            for (i in 1..steps) {
                if (System.nanoTime() >= deadline) break
                state.frame = (i * 2) % last
                sent++
                delay(16)
            }
            sent''')
