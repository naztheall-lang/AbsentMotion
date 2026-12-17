"""Render only the needed timestamps for rate-matched preview sections."""
from xo_timeline import shared, android, ui, tests, rep, section, Path, new, debug

p=shared/'editor/QuickPreview.kt'
p.write_text(p.read_text()+'''
internal fun sectionStride(fps: Int, rate: Int): Int =
    if (rate in 24..30 && fps in 1..240 && fps % rate == 0) fps / rate else 1
''')
p=shared/'editor/PreviewCache.kt'
rep(p,'private val file: java.io.File? = null, val raw: Boolean = false) : java.io.Closeable {','''private val file: java.io.File? = null, val raw: Boolean = false,
                 val stride: Int = 1, private val through: Int = Int.MAX_VALUE) : java.io.Closeable {
    init { require(stride in 1..10) }

    fun sample(frame: Int): Int =
        if (stride == 1 || frame < first || frame > through) frame else frame - (frame - first) % stride

    private fun endOfSample(frame: Int): Int =
        minOf(through.toLong(), frame.toLong() + stride - 1L).toInt()
''')
rep(p, 'records.lastKeyOrNull() ?: first - 1','records.lastKeyOrNull()?.let(::endOfSample) ?: first - 1')
rep(p, '    @Synchronized fun add(frame: ByteArray): Boolean = put(first + count, frame)','''    @Synchronized fun add(frame: ByteArray): Boolean {
        val index = first.toLong() + count.toLong() * stride
        return index <= through.toLong() && put(index.toInt(), frame)
    }''')
rep(p,'        if (closed || index < first || bytes -', '        if (closed || index < first || index > through || sample(index) != index || bytes -')
rep(p,'            end = k\n        }\n        if (start >= 0) out += start..end','            end = endOfSample(k)\n        }\n        if (start >= 0) out += start..end')
rep(p,'!closed && records.containsKey(frame)','!closed && frame in first..through && records.containsKey(sample(frame))')
rep(p,'    fun want(frame: Int, playing: Boolean) {\n        if (closed) return','''    val stride: Int get() = store.stride
    fun sample(frame: Int): Int = store.sample(frame)

    fun want(requested: Int, playing: Boolean) {
        if (closed) return
        val frame = store.sample(requested)
        if (!playing && frame != requested) return''')
rep(p, '        for (k in 1..lookahead) {','        for (k in stride..(lookahead * stride) step stride) {')
rep(p, 'frame in now..now + lookahead)', 'frame in now..now + lookahead * stride)')
rep(p, 'it !in target..target + lookahead }', 'it !in target..target + lookahead * stride }')
rep(p, '        val quickFits = quick && width.toLong()', '''        val stride = if (sectionSeconds > 0) sectionStride(scene.fps, state.settings.previewRate) else 1
        val samples = (range.last - range.first) / stride + 1
        val quickFits = quick && width.toLong()''')
rep(p, 'state.settings.lighterPreview && rawPreviewFits(range.count(), width, height, budget))','state.settings.lighterPreview && rawPreviewFits(samples, width, height, budget))')
rep(p, 'val kept = store?.takeIf { sectionSeconds == 0 &&', 'val kept = store?.takeIf { it.stride == 1 && sectionSeconds == 0 &&')
rep(p, 'System.nanoTime() + ".bin"), raw = rawPreview)', 'System.nanoTime() + ".bin"), raw = rawPreview, stride = stride, through = if (stride == 1) Int.MAX_VALUE else range.last)')
rep(p, 'raw = quickFits || (rawPreview && rawPreviewFits(range.count(), width, height, memory)))','raw = quickFits || (rawPreview && rawPreviewFits(samples, width, height, memory)), stride = stride, through = if (stride == 1) Int.MAX_VALUE else range.last)')
rep(p, '                            (range.last - built.first + 1).coerceAtLeast(1), width, height, cell, next.accurateBlur, built, Long.MAX_VALUE)', '                            ((range.last - built.first) / stride + 1).coerceAtLeast(1), width, height, cell, next.accurateBlur, built, Long.MAX_VALUE)')
rep(p, '                    for ((index, frame) in range.withIndex()) {','                    for ((index, frame) in (range step built.stride).withIndex()) {')
rep(p,'outcome, built.count, range.count(), width, height, built.bytes','outcome, built.count, samples, width, height, built.bytes')
p=ui/'editor/EditorScreen.kt'
rep(p, '                        val wanted = maxOf(frame, startFrame)','''                        val wanted = if (valid && !state.recordingMotion)
                            maxOf(startFrame, cache.player?.sample(frame) ?: frame)
                        else maxOf(frame, startFrame)''')
p=ui/'editor/StudioPlayback.kt'
rep(p, '    val rates = listOf(24, 30, 0)','''    val rates = listOf(24, 30, 0)
    val fps = state.scene.fps
    val stride = app.absentmotion.editor.sectionStride(fps, settings.previewRate)''')
rep(p, 'rates.indexOf(settings.previewRate)) { settings.previewRate = rates[it] }', '''rates.indexOf(settings.previewRate)) {
                    if (!busy) {
                        if (settings.previewRate != rates[it] && (PreviewCache.player?.stride ?: 1) > 1) PreviewCache.remove()
                        settings.previewRate = rates[it]
                    }
                }''')
rep(p, '                Text("Saves rendered frames for replay at the project rate.",', '''                Text(if (stride > 1) "Buffers at ${fps / stride} fps. Choose Project for ${fps} fps."
                    else "Saves rendered frames for replay at ${fps} fps.",''')
p=tests/'editor/PreviewCacheTest.kt'
rep(p,'class PreviewCacheTest {','''class PreviewCacheTest {
    @Test fun sampledSectionsCoverOddStartsAndClipAtExactEnds() {
        for ((fps, rate, step) in listOf(Triple(60,30,2), Triple(60,0,1), Triple(60,24,1),
            Triple(24,30,1), Triple(48,24,2), Triple(120,30,4), Triple(30,30,1), Triple(240,24,10))) {
            assertEquals(step, sectionStride(fps, rate))
            for (last in listOf(13, 14, 63, 132)) {
                val store = FrameStore(13, 4096L, raw = true, stride = step, through = last)
                try {
                    for (i in 13..last step step) assertTrue(store.add(byteArrayOf(i.toByte())))
                    assertFalse(store.add(byteArrayOf(0)))
                    assertEquals((last - 13) / step + 1, store.count)
                    assertEquals(last, store.last)
                    assertEquals(listOf(13..last), store.runs())
                    assertFalse(12 in store)
                    assertFalse(last + 1 in store)
                    for (frame in 13..last) {
                        val source = 13 + ((frame - 13) / step) * step
                        assertTrue(frame in store)
                        assertEquals(source, store.sample(frame))
                        assertArrayEquals(byteArrayOf(source.toByte()), store[store.sample(frame)])
                    }
                } finally { store.close() }
            }
        }
    }

    @Test fun exactProjectAndSampledPlaybackHaveSeparateCosts() {
        val range = previewSection(1000, 127, 60, 2)
        assertEquals(60, (range step sectionStride(60, 30)).count())
        assertEquals(120, (range step sectionStride(60, 0)).count())
        assertEquals(150, (previewSection(1000, 127, 60, 5) step sectionStride(60, 30)).count())
    }
''')
rep('android/build.gradle.kts', 'versionNameSuffix = "-xo2"', 'versionNameSuffix = "-xo3"')
# Validate stepped sections independently of the existing full-rate test.
p=debug/'Bench.kt'
rep(p,'        val distinct = if (name == "cached") drawn.size else nativeDistinct','''        val cachedPhase = name == "cached" || name == "section30"
        val distinct = if (cachedPhase) drawn.size else nativeDistinct''')
rep(p,'''        val expected = if (name in listOf("play", "balanced", "cached") && lastFrame > initialFrame)
            (initialFrame + 1 until lastFrame) else IntRange.EMPTY''','''        val expected = if (name == "section30") (initialFrame + 2 until lastFrame step 2)
            else if (name in listOf("play", "balanced", "cached") && lastFrame > initialFrame)
                (initialFrame + 1 until lastFrame) else IntRange.EMPTY''')
rep(p,'if (name == "cached") it !in drawn','if (cachedPhase) it !in drawn')
rep(p,'if (name == "balanced") 30 else 0','if (name == "balanced" || name == "section30") 30 else 0')
rep(p, '            val ready = CompletableDeferred<Unit>()', '''            if (activity.intent.getBooleanExtra("benchSection", false)) {
                check(state.scene.fps == 60 && state.scene.lastFrame >= 120)
                state.settings.previewRate = 30
                val segmentAt = System.nanoTime()
                PreviewCache.render(state, activity, CoroutineScope(currentCoroutineContext()), sectionSeconds = 2)
                withTimeout(480_000L) { while (PreviewCache.phase == PreviewCache.Phase.Rendering) delay(20) }
                check(PreviewCache.player?.stride == 2 && PreviewCache.covers(0) && PreviewCache.covers(119) && !PreviewCache.covers(120))
                Log.i("AMBench", "two seconds buffered ms=${(System.nanoTime() - segmentAt) / 1_000_000}")
                phase("section30") {
                    val at = state.frame
                    state.playing = true
                    delay(1800L)
                    state.playing = false
                    state.frame - at
                }
                PreviewCache.remove()
                state.frame = 0
                state.settings.previewRate = 0
                delay(500)
            }
            val ready = CompletableDeferred<Unit>()''')
