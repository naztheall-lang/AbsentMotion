"""Full-detail, direct playback on Android. Apply to the pinned source after X7a v5."""
from xo_cadence import shared, android, ui, tests, rep, section, Path, new, debug
cpp = Path('shared/cpp')

# Keep explicit preferences. Fresh installs and unset settings get original media at project rate.
rep('android/build.gradle.kts','versionNameSuffix = "-xo3"','versionNameSuffix = "-xo4"')
p = shared / "library/AppSettings.kt"
rep(p, 'previewQualityState ?: if (lighterPreview) PreviewQuality.Half else PreviewQuality.Full',
    'previewQualityState ?: if (app.absentmotion.platform.PlatformFeatures.desktop && lighterPreview) PreviewQuality.Half else PreviewQuality.Full')
rep(p,'prefs.getBoolean(app.absentmotion.media.VideoProxies.SETTING, true)','prefs.getBoolean(app.absentmotion.media.VideoProxies.SETTING, app.absentmotion.platform.PlatformFeatures.desktop)')
rep(p,'prefs.getBoolean("fullMotionBlur", false)','prefs.getBoolean("fullMotionBlur", !app.absentmotion.platform.PlatformFeatures.desktop)')
rep(p,'get() = backgroundPreviewState ?: !lighterPreview','get() = backgroundPreviewState ?: (app.absentmotion.platform.PlatformFeatures.desktop && !lighterPreview)')
rep(p,'''get() = if (previewRateState == -1) {
            if (lighterPreview && !app.absentmotion.platform.PlatformFeatures.desktop) 30 else 0
        } else previewRateState''','''get() = previewRateState.coerceAtLeast(0)''')
rep(shared/'media/VideoProxies.kt', 'prefs(context).getBoolean(SETTING, true)', 'prefs(context).getBoolean(SETTING, PlatformFeatures.desktop)')
p = ui / "editor/Preview.kt"
rep(p,'        if (mobilePerformance) {\n            playDivisor = chosenDivisor', '        if (mobilePerformance || !app.absentmotion.platform.PlatformFeatures.desktop) {\n            playDivisor = chosenDivisor')
rep(p,'        mobilePerformance && fixedView -> 1','        mobilePerformance && fixedView -> 1\n        !app.absentmotion.platform.PlatformFeatures.desktop && !mobilePerformance -> chosenDivisor')
rep(p,'val blurred = !mobilePerformance && remember(state.scene)', 'val blurred = remember(state.scene)')
rep(p,'accurateBlur = state.settings.fullMotionBlur || (!mobilePerformance && blurSettled)', 'accurateBlur = blurred && (state.settings.fullMotionBlur || (!mobilePerformance && blurSettled))')
rep(p,'if (!mobilePerformance) return@LaunchedEffect\n        snapshotFlow { if (state.playing)', 'if (!mobilePerformance || chosenDivisor == 1) { moving = false; return@LaunchedEffect }\n        snapshotFlow { if (state.playing)')
rep(p,'LaunchedEffect(state, mobilePerformance) {','LaunchedEffect(state, mobilePerformance, chosenDivisor) {')
p=ui/'editor/StudioPlayback.kt'
rep(p,'                ChoiceRow("Live frame rate",', '''                val direct = settings.previewRate == 0 && settings.previewQuality == PreviewQuality.Full &&
                    !settings.previewCopies && !settings.useProxies && !settings.backgroundPreview && settings.fullMotionBlur
                Box(Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(segment).background(if (direct) Am.AccentDeep else Am.FieldHi)
                    .clickable(enabled = !busy, role = Role.Button) {
                        state.playing = false
                        PreviewCache.remove()
                        settings.previewQuality = PreviewQuality.Full
                        settings.previewRate = 0
                        settings.fullMotionBlur = true
                        settings.backgroundPreview = false
                        settings.useProxies = false
                        settings.previewCopies = false
                    }.padding(horizontal = 12.dp, vertical = 6.dp), Alignment.CenterStart) {
                    Column {
                        Text(if (direct) "Original quality  ·  $fps fps" else "Use original quality", fontSize = 14.sp,
                            color = if (direct) Am.AccentLit else Am.OnDark, fontWeight = FontWeight.Bold)
                        Text("Original clips, full preview and project rate", fontSize = 12.sp, lineHeight = 15.sp, color = if (direct) Am.AccentLit else Am.OnDarkDim)
                    }
                }
                ChoiceRow("Live frame rate",''')
# Refill codec input during playback before waiting on output. Keep random seeks and exports exact.
p=shared/'media/VideoDecoder.kt'
rep(p,'''                if (!inputEnded) {
                    val index = decoder.dequeueInputBuffer(0)
                    if (index >= 0) {''','''                val feedLimit = if (exact) 1 else 4
                var fed = 0
                while (!inputEnded && fed < feedLimit && (fed == 0 || !obsolete())) {
                    val index = decoder.dequeueInputBuffer(0)
                    if (index < 0) break
                    fed++
                    run {''')
rep(p, '                val index = decoder.dequeueOutputBuffer(info, 5_000)', '''                val index = decoder.dequeueOutputBuffer(info, if (!exact && fed == feedLimit) 0L else 5_000L)''')
# Frame pacing on sequential playback. Seek back, new clip and pause reset the prediction.
p=android/'media/VideoLibrary.kt'
rep(p, '    @Volatile private var leadMs = 0.0\n','')
rep(p, '        private var aiReader:', '''        private var leadMs = 0.0
        private var lastRequestMs: Int? = null
        private var aiReader:''')
rep(p, '            val plan = layer.moshPlan(sample.timeMs, sample.scene)', '''            val lastTime = lastRequestMs
            if (!request.playing || lastTime == null || request.timeMs !in lastTime..lastTime + 200) leadMs = 0.0
            lastRequestMs = if (request.playing) request.timeMs else null
            val plan = layer.moshPlan(sample.timeMs, sample.scene)''')
rep(p, '                    publishedPts = pts\n                    publishedSharp = full','''                    publishedPts = if (exact) pts else source.resolvedPts ?: pts
                    publishedSharp = full''')
rep(shared/'media/VideoDecoder.kt','    fun wantedPts(timeUs: Long): Long', '''    val resolvedPts: Long? get() = currentPts.takeUnless { it == Long.MIN_VALUE }

    fun wantedPts(timeUs: Long): Long''')
p=android/'engine/EngineThread.kt'
rep(p, 'drawing?.let { if (it != view) NativeEngine.nativeStopPreview() }','drawing?.let { if (!playing && it != view) NativeEngine.nativeStopPreview() }')
# Changes to frame time no longer interrupt full-quality shutter draws. The normal layer
# breaks still cap GPU memory. Avoid a CPU/GPU rendezvous before every shutter sample.
p=cpp/'engine.cpp'
rep(p, 'const std::function<void()> settle = [this] { this->flushPartial(true); };','const std::function<void()> settle = [] {};')
rep(p,'const PreviewEffectScope effectBudget(!fAccurateBlur && std::max(target->width, target->height) <= 720);','const PreviewEffectScope effectBudget(view.pixelDivisor > 1 && !fAccurateBlur && std::max(target->width, target->height) <= 720);')
# Transfer the live GL copy fence to the media worker. The decoder mutex stays
# locked until the frame is safe to return. Unsupported drivers take the original sync path.
rep(cpp/'gl_yuv.h', 'extern FrameDebug gFrameDebug;', '''extern FrameDebug gFrameDebug;
extern thread_local int* gLiveOutputFence;
bool ExportLiveFrameFence();''')
rep(cpp/'gl_yuv.cpp', 'FrameDebug gFrameDebug;', '''FrameDebug gFrameDebug;
thread_local int* gLiveOutputFence = nullptr;

bool ExportLiveFrameFence() {
    if (!gLiveOutputFence) return false;
    const EGLDisplay display = eglGetCurrentDisplay();
    if (display == EGL_NO_DISPLAY) return false;
    const char* extensions = eglQueryString(display, EGL_EXTENSIONS);
    if (!extensions || !strstr(extensions, "EGL_ANDROID_native_fence_sync")) return false;
    static const auto make = reinterpret_cast<PFNEGLCREATESYNCKHRPROC>(eglGetProcAddress("eglCreateSyncKHR"));
    static const auto duplicate = reinterpret_cast<PFNEGLDUPNATIVEFENCEFDANDROIDPROC>(eglGetProcAddress("eglDupNativeFenceFDANDROID"));
    static const auto destroy = reinterpret_cast<PFNEGLDESTROYSYNCKHRPROC>(eglGetProcAddress("eglDestroySyncKHR"));
    if (!make || !duplicate || !destroy) return false;
    const EGLint attributes[] = { EGL_NONE };
    EGLSyncKHR fence = make(display, EGL_SYNC_NATIVE_FENCE_ANDROID, attributes);
    if (fence == EGL_NO_SYNC_KHR) return false;
    glFlush();
    const int fd = duplicate(display, fence);
    destroy(display, fence);
    if (fd < 0) return false;
    *gLiveOutputFence = fd;
    return true;
}''')
p=cpp/'engine.cpp'
rep(p, '''        fGanesh->flushAndSubmit(GrSyncCpu::kYes);
        return imported;''','''        if (!ExportLiveFrameFence()) fGanesh->flushAndSubmit(GrSyncCpu::kYes);
        return imported;''')
rep(p, '''        fGanesh->flushAndSubmit(surface.get(), GrSyncCpu::kYes);
    }
    return image;''','''        if (gLiveOutputFence && image && this->gl()) {
            fGanesh->flushAndSubmit(surface.get(), GrSyncCpu::kNo);
            if (!ExportLiveFrameFence()) fGanesh->flushAndSubmit(GrSyncCpu::kYes);
        } else fGanesh->flushAndSubmit(surface.get(), GrSyncCpu::kYes);
    }
    return image;''')
p=cpp/'jni.cpp'
rep(p,'#include <jni.h>', '''#include <jni.h>
#include <cerrno>
#include <poll.h>
#include <unistd.h>''')
rep(p,'JNIEXPORT jboolean JNICALL JNI_FN(nativeSetPicture)(','''static void WaitLiveCopy(int fd) {
    if (fd < 0) return;
    pollfd fence{fd, POLLIN, 0};
    while (poll(&fence, 1, -1) < 0 && (errno == EINTR || errno == EAGAIN)) {}
    close(fd);
}

JNIEXPORT void JNICALL JNI_FN(nativeAwaitCopy)(JNIEnv*, jclass, jint fd) { WaitLiveCopy(fd); }

JNIEXPORT jint JNICALL JNI_FN(nativeLiveCopy)(JNIEnv* env, jclass, jlong engine, jbyteArray uri,
                                              jlong layerId, jobject hardwareBuffer, jint standard, jint range,
                                              jint left, jint top, jint right, jint bottom) {
    std::string text((size_t)env->GetArrayLength(uri), '\\0');
    env->GetByteArrayRegion(uri, 0, (jsize)text.size(), reinterpret_cast<jbyte*>(text.data()));
    if (env->ExceptionCheck()) return -2;
    auto* buffer = AHardwareBuffer_fromHardwareBuffer(env, hardwareBuffer);
    if (!buffer) return -2;
    int fd = -1;
    gLiveOutputFence = &fd;
    const bool ok = engineOf(engine)->setPicture(text, layerId, buffer, nullptr, 0, 0, 0, true, standard, range, {left, top, right, bottom});
    gLiveOutputFence = nullptr;
    if (!ok) { WaitLiveCopy(fd); return -2; }
    return fd;
}

JNIEXPORT jboolean JNICALL JNI_FN(nativeSetPicture)(''')
p=android/'engine/NativeEngine.kt'
rep(p,'    fun setVideoFrame(uri: String,', '''    fun liveCopy(uri: String, layerId: Long, buffer: HardwareBuffer, standard: Int, range: Int, crop: Rect): Int =
        nativeLiveCopy(handle, uri.toByteArray(), layerId, buffer, standard, range, crop.left, crop.top, crop.right, crop.bottom)

    fun setVideoFrame(uri: String,''')
rep(p,'        @JvmStatic private external fun nativeSetPicture(','''        @JvmStatic external fun nativeAwaitCopy(fd: Int)
        @JvmStatic private external fun nativeLiveCopy(engine: Long, uri: ByteArray, layerId: Long, buffer: HardwareBuffer, standard: Int, range: Int, left: Int, top: Int, right: Int, bottom: Int): Int
        @JvmStatic private external fun nativeSetPicture(''')
p=android/'engine/EngineThread.kt'
section(p,'                                         exact: Boolean, standard: Int, range: Int, crop: Rect, accept: () -> Boolean): Boolean = withContext(dispatcher)', '    internal suspend fun setVideoFrame(','''                                         exact: Boolean, standard: Int, range: Int, crop: Rect, accept: () -> Boolean): Boolean {
        if (!exact && playing) {
            return withContext(NonCancellable) {
                val fd = withContext(dispatcher) {
                    if (closed || capturing || !accept()) -2
                    else engine().liveCopy(uri, layerId, buffer, standard, range, crop)
                }
                // This coroutine belongs to the video decoder, never the graphics thread.
                if (fd >= 0) NativeEngine.nativeAwaitCopy(fd)
                fd != -2
            }
        }
        return withContext(dispatcher) {
            if (closed || (!exact && capturing) || !accept()) return@withContext false
            engine().setPicture(uri, buffer, layerId, standard = standard, range = range, crop = crop).also { if (it && !exact && !playing) engine().forgetHeld() }
        }
    }

''')
# Validate decoded media too. Distinct composition timestamps alone can hide an old video frame.
p=shared/'media/PreviewVideoStamp.kt'
rep(p,'import app.absentmotion.model.Scene','import app.absentmotion.model.Scene\nimport app.absentmotion.model.videoTimeUs')
rep(p, 'internal data class VideoSample(', '''internal class DecodedStamp(val uri: String, val sourceTimes: LongArray, val pts: Long) {
    fun covers(sample: VideoSample): Boolean =
        sourceTimes.isNotEmpty() && uri == sample.layer.mediaFill?.uri &&
            sourceTimes.ptsAt(sample.layer.videoTimeUs(sample.timeMs.toInt(), sample.scene)) == pts
}

internal data class VideoSample(''')
p=android/'media/VideoLibrary.kt'
rep(p,'    private val installed =', '''    private val decoded = java.util.concurrent.ConcurrentHashMap<Long, DecodedStamp>()

    fun framesMatch(scene: Scene, timeMs: Int): Boolean =
        activeAt(scene, timeMs, true).all { decoded[it.layer.id]?.covers(it) == true }

    private val installed =''')
rep(p,'''                val accepted = engine.setVideoPicture(uri, buffer, id, exact, source.colorStandard, source.colorRange, image.cropRect) { !obsolete() }''','''                val stamp = if (exact) null else DecodedStamp(uri, source.timestamps, source.resolvedPts ?: pts)
                val accepted = engine.setVideoPicture(uri, buffer, id, exact, source.colorStandard, source.colorRange, image.cropRect, {
                    if (stamp == null) decoded.remove(id) else decoded[id] = stamp
                }) { !obsolete() }''')
rep(p,'            installed.remove(id)\n', '            installed.remove(id)\n            decoded.remove(id)\n')
p=android/'engine/EngineThread.kt'
rep(p,'''                                         exact: Boolean, standard: Int, range: Int, crop: Rect, accept: () -> Boolean): Boolean {''','''                                         exact: Boolean, standard: Int, range: Int, crop: Rect, submitted: () -> Unit, accept: () -> Boolean): Boolean {''')
rep(p,'''                    else engine().liveCopy(uri, layerId, buffer, standard, range, crop)''', '''                    else engine().liveCopy(uri, layerId, buffer, standard, range, crop).also { if (it != -2) submitted() }''')
rep(p,'''crop = crop).also { if (it && !exact && !playing) engine().forgetHeld() }''','''crop = crop).also {
                if (it) submitted()
                if (it && !exact && !playing) engine().forgetHeld()
            }''')
rep(p,'                val started = System.nanoTime()\n                val fix = previewScaleFix', '''                val validSample = !RenderStats.recording || mediaScene?.let { videos?.framesMatch(it, v.timeMs) } != false
                val started = System.nanoTime()
                val fix = previewScaleFix''')
rep(p, 'RenderStats.add(lastRenderMs, v.timeMs)', 'RenderStats.add(lastRenderMs, v.timeMs, validSample && v.divisor == 1)')
p=shared/'engine/RenderStats.kt'
rep(p,'    private val drawn =', '''    private val sourceAccurate = HashSet<Int>()
    @Synchronized fun accurateTimes(): Set<Int> = sourceAccurate.toSet()
    private val drawn =''')
rep(p, 'fun add(ms: Double, timeMs: Int) {','fun add(ms: Double, timeMs: Int, accurate: Boolean = false) {')
rep(p,'        shown += timeMs','        if (accurate) sourceAccurate += timeMs\n        shown += timeMs')
rep(p,'times.clear(); shown.clear()', 'times.clear(); shown.clear(); sourceAccurate.clear()')
p=debug/'Bench.kt'
rep(p,'        val liveTimes = RenderStats.renderedTimes()', '''        val liveTimes = RenderStats.renderedTimes()
        val accurateTimes = RenderStats.accurateTimes()''')
rep(p,'            .put("renders", renders.size)', '''            .put("accurateFrames", accurateTimes.size)
            .put("wrongOrMissing", expected.count { state.scene.frameStart(it) !in accurateTimes })
            .put("renders", renders.size)''')
rep(p,'        if (activity.intent.getBooleanExtra("x7aBench", false)) {','        if (activity.intent.getBooleanExtra("x7aBench", false) && !activity.intent.getBooleanExtra("directPreview", false)) {',2)
rep(p,'        phase("play") {','''        if (activity.intent.getBooleanExtra("directPreview", false)) {
            check(!state.settings.backgroundPreview && !state.settings.useProxies && !state.settings.previewCopies)
            check(state.settings.previewQuality.divisor == 1 && state.settings.previewRate == 0 && state.settings.fullMotionBlur)
            check(PreviewCache.player == null && PreviewCache.phase != PreviewCache.Phase.Rendering)
            Log.i("AMBench", "full live preview, no cache or proxies")
        }
        phase("play") {''')
p=debug/'TestHooks.kt'
rep(p, '        if (intent.hasExtra("mediaFfamp"))', '''        if (intent.getBooleanExtra("directPreview", false)) {
            activity.settings.previewRate = 0
            activity.settings.previewQuality = app.absentmotion.library.PreviewQuality.Full
            activity.settings.previewCopies = false
            activity.settings.useProxies = false
            activity.settings.backgroundPreview = false
            activity.settings.fullMotionBlur = true
        }
        if (intent.hasExtra("mediaFfamp"))''')
p=tests/'media/VideoSamplesTest.kt'
rep(p, '    @Test fun playbackOpensTheNextClipBeforeItIsReached()', '''    @Test fun sourceChecksRejectStaleAndWrongClipsEvenDuringPlayback() {
        val sample = whole.videoSamples(4000, true, false).single()
        val times = LongArray(251) { it * 40_000L }
        val actual = times.ptsAt(sample.layer.videoTimeUs(sample.timeMs.toInt(), sample.scene))
        assertEquals(true, DecodedStamp("v.mp4", times, actual).covers(sample))
        assertEquals(false, DecodedStamp("v.mp4", times, actual - 40000L).covers(sample))
        assertEquals(false, DecodedStamp("wrong.mp4", times, actual).covers(sample))
        assertEquals(false, DecodedStamp("v.mp4", longArrayOf(), actual).covers(sample))
    }

    @Test fun playbackOpensTheNextClipBeforeItIsReached()''')
rep(p,'import app.absentmotion.model.splitAt','import app.absentmotion.model.splitAt\nimport app.absentmotion.model.videoTimeUs')
