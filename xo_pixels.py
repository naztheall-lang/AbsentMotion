"""Preserve the sample grid and color operations while reducing redundant pixel reads."""
from xo_live import shared, android, ui, cpp, tests, rep, section, Path, new, debug
from hashlib import sha256
for shader,digest in {
    'rgbsplit':'f32702334cbda497ed16d4ba52203ae024b78080487add05a2521d5e99a191dd',
    'circularripple':'e0b22c58071e3ba7d0970d2db8d272041f0f8789f2ccccdca2c87537b084b858',
    'rastertransform':'6becacd617dcd6075e3f1c378034923325d4d48fbc2dd55481c554b2d2384348',
    'rays':'6a7eb3bfce7f9ed98828f77432579b26f5ffe6551f7b9aa0e5504b27523b1b96',
}.items():
    assert sha256(Path('shared/assets/effects',shader+'.json').read_bytes()).hexdigest()==digest,shader
rep('android/build.gradle.kts','versionNameSuffix = "-xo4"', 'versionNameSuffix = "-xo5"')
p=cpp/'effects.h'
rep(p,'class PreviewEffectScope {','''class LiveFilterScope {
public:
    LiveFilterScope();
    ~LiveFilterScope();
    LiveFilterScope(const LiveFilterScope&) = delete;
    LiveFilterScope& operator=(const LiveFilterScope&) = delete;
private:
    bool before;
};

class PreviewEffectScope {''')
p=cpp/'effects.cpp'
rep(p,'thread_local bool tLightweightPreview = false;', '''thread_local bool tLightweightPreview = false;
thread_local bool tLiveFilters = false;''')
rep(p,'PreviewEffectScope::PreviewEffectScope(bool lightweight)', '''LiveFilterScope::LiveFilterScope() : before(tLiveFilters) { tLiveFilters = true; }
LiveFilterScope::~LiveFilterScope() { tLiveFilters = before; }

PreviewEffectScope::PreviewEffectScope(bool lightweight)''')
rep(p,'const char* const kGlowMix =', '''// Search in increasing distance. Once the nearest possible remaining tap is
// no closer, none of those taps can change the distance field.
const char* const kLiveRows = R"(
uniform shader image;
uniform float n;
half4 main(float2 p) {
    float best = n;
    if (image.eval(p).a > 0.5) best = 0.0;
    for (int i = 1; i <= 24; i++) {
        float d = float(i);
        if (d >= best) break;
        float2 stepX = float2(d, 0.0);
        if (image.eval(p - stepX).a > 0.5 || image.eval(p + stepX).a > 0.5) best = d;
    }
    return half4(half(best / n), 0.0, 0.0, 1.0);
}
)";
const char* const kLiveColumns = R"(
uniform shader image;
uniform float n;
half4 main(float2 p) {
    half4 c = image.eval(p);
    float middle = (float(c.r) + 1.0 - float(c.a)) * n;
    float best = min(n, sqrt(middle * middle));
    for (int j = 1; j <= 24; j++) {
        float d = float(j);
        if (d >= best) break;
        float2 stepY = float2(0.0, d);
        half4 a = image.eval(p - stepY);
        float h = (float(a.r) + 1.0 - float(a.a)) * n;
        best = min(best, sqrt(h * h + d * d));
        if (d >= best) break;
        half4 b = image.eval(p + stepY);
        float k = (float(b.r) + 1.0 - float(b.a)) * n;
        best = min(best, sqrt(k * k + d * d));
    }
    return half4(half(best / n), 0.0, 0.0, 1.0);
}
)";

const char* const kGlowMix =''')
rep(p,'''    if (!rows || !columns) return {nullptr, 0, 0, 1};
    const float step = std::max(1.0f, (limit + 1) / kGlowCells)''','''    if (!rows || !columns) return {nullptr, 0, 0, 1};
    static const sk_sp<SkRuntimeEffect> liveRows = Compiled(kLiveRows), liveColumns = Compiled(kLiveColumns);
    const bool nearestFirst = tLiveFilters && liveRows && liveColumns;
    const float step = std::max(1.0f, (limit + 1) / kGlowCells)''')
s=p.read_text()
a=s.index("DistanceField DistanceTo(")
b=s.index("const int kOutlineCells",a)
part=s[a:b].replace('across(rows);','across(nearestFirst ? liveRows : rows);').replace('down(columns);','down(nearestFirst ? liveColumns : columns);')
assert part.count('nearestFirst ?') == 2
p.write_text(s[:a]+part+s[b:])
# Conservative input padding for known shader equations. The original output crop
# and the SkSL source are unchanged. Projected/custom/unknown stages use old bounds.
rep(p,'''            flushColor();
            fill(b, 1);
            SkRect box''','''            flushColor();
            fill(b, 1);
            const bool boundSamples = tLiveFilters && !layer.projected && (int)k > lastWrap && !d->pointwise &&
                !backdropTiles && backdropWindow.isEmpty() && tPixel > 0 && std::isfinite(tPixel) &&
                (e.id == "absent.rgbsplit" || e.id == "absent.circularripple" ||
                 e.id == "absent.rastertransform" || e.id == "absent.rays");
            const SkRect sampleWindow = boundSamples ? kept(k) : SkRect::MakeEmpty();
            SkRect box''')
rep(p,'''            const float radius = d->pointwise ? 0.0f : (int)k <= lastWrap ? wrapReach : stepRadius;''','''            float radius = d->pointwise ? 0.0f : (int)k <= lastWrap ? wrapReach : stepRadius;
            if (boundSamples && sampleWindow.isFinite() && !sampleWindow.isEmpty() && area.isFinite() &&
                area.width() > 0 && area.height() > 0 && scene.width > 0 && scene.height > 0) {
                const auto param = [&](const char* name, float def = 0.0f, int axis = 0) {
                    return Value(e, defaults, name, axis, t, def);
                };
                const float pad = 4 + 4 / tPixel;
                const SkRect w = sampleWindow.makeOutset(pad, pad);
                const float sx = area.width(), sy = area.height();
                const float style = param("style");
                const float over = std::max({0.0f, -area.left() + 0.5f - w.left(), -area.top() + 0.5f - w.top(),
                    w.right() + area.left() - scene.width + 0.5f, w.bottom() + area.top() - scene.height + 0.5f});
                float delta = radius;
                if (e.id == "absent.rgbsplit") {
                    delta = std::abs(param("strength")) * std::max(sx, sy) / 8.0f;
                } else if (e.id == "absent.circularripple") {
                    const float m = param("reach") > 0.5f ? (float)std::min(scene.width, scene.height) : std::min(sx, sy);
                    delta = std::abs(param("strength")) * m * 0.5f;
                } else if (e.id == "absent.rastertransform" && param("angle") == 0.0f) {
                    const float inv = 1 / std::max(0.01f, param("scale"));
                    const float ex = std::max(std::abs(w.left() - sx/2), std::abs(w.right() - sx/2));
                    const float ey = std::max(std::abs(w.top() - sy/2), std::abs(w.bottom() - sy/2));
                    delta = std::max(ex * std::abs(1 - inv) + std::abs(param("offset")) * inv,
                                     ey * std::abs(1 - inv) + std::abs(param("offset", 0, 1)) * inv) + 1;
                } else if (e.id == "absent.rays") {
                    const float len = std::max(0.0f, param("reach"));
                    const float ratio = len / (len + (style < 0.5f ? 1.0f : 0.1f));
                    const auto center = [&](int axis) {
                        const float v = param("center", 0.0f, axis);
                        return style < 0.5f ? v : std::clamp(v, -8.0f, 9.0f);
                    };
                    const float cx = center(0) * sx, cy = center(1) * sy;
                    delta = ratio * std::max({std::abs(w.left() - cx), std::abs(w.right() - cx),
                                              std::abs(w.top() - cy), std::abs(w.bottom() - cy)});
                }
                if (e.id != "absent.rays" && style > 0.5f) delta = std::max(delta, over);
                if (std::isfinite(delta)) radius = std::min(radius, std::ceil(delta * 1.002f + pad));
            }''')
rep(cpp/'engine.cpp','        const PreviewEffectScope effectBudget(view.pixelDivisor','        const LiveFilterScope liveFilters;\n        const PreviewEffectScope effectBudget(view.pixelDivisor')
# Compare against the unchanged shader path on the same scene, time, decoder
# images and thread. Only debug tests call this function.
rep(cpp/'jni.cpp', '#include "gl_yuv.h"','#include "gl_yuv.h"\n#include "effects.h"')
rep(cpp/'jni.cpp','JNIEXPORT jbyteArray JNICALL JNI_FN(nativeShapeIcon)(','''JNIEXPORT jbyteArray JNICALL JNI_FN(nativePixelCheck)(JNIEnv* env, jclass cls, jlong engine, jdouble timeMs, jint width, jint height) {
    const am::LiveFilterScope filters;
    return JNI_FN(nativePreviewStill)(env, cls, engine, timeMs, width, height, JNI_TRUE);
}

JNIEXPORT jbyteArray JNICALL JNI_FN(nativeShapeIcon)(''')
p=android/'engine/NativeEngine.kt'
rep(p,'    fun previewStill(timeMs: Double,', '''    internal fun livePixels(timeMs: Double, size: Int): ByteArray? = nativePixelCheck(handle, timeMs, size, size)

    fun previewStill(timeMs: Double,''')
rep(p,'        @JvmStatic private external fun nativePreviewStill(', '''        @JvmStatic private external fun nativePixelCheck(engine: Long, timeMs: Double, width: Int, height: Int): ByteArray?
        @JvmStatic private external fun nativePreviewStill(''')
p=android/'engine/EngineThread.kt'
rep(p,'    internal suspend fun previewForTest(','''    internal suspend fun livePixelCheck(ms: Int, size: Int): String = captureLock.withLock {
        withContext(dispatcher) {
            check(app.absentmotion.BuildConfig.DEBUG && size in 1..1080)
            applyPending()
            prepareTextTime(ms)
            try {
                val device = engine()
                val started = System.nanoTime()
                val ref = checkNotNull(device.previewStill(ms.toDouble(), size, size, true))
                val middle = System.nanoTime()
                val result = checkNotNull(device.livePixels(ms.toDouble(), size))
                val ended = System.nanoTime()
                check(ref.size == size * size * 4 && result.size == ref.size)
                var maxDelta = 0
                var changed = 0
                var nonFlat = 0
                for (i in ref.indices) {
                    if (ref[i] != ref[i % 4]) nonFlat++
                    val delta = kotlin.math.abs((ref[i].toInt() and 255) - (result[i].toInt() and 255))
                    if (delta > 0) changed++
                    if (delta > maxDelta) maxDelta = delta
                }
                "size=$size time=$ms nonFlat=$nonFlat changed=$changed maxDelta=$maxDelta referenceMs=${(middle-started)/1e6} liveMs=${(ended-middle)/1e6}"
            } finally {
                prepareTextTime(requestedView?.timeMs ?: 0)
            }
        }
    }

    internal suspend fun previewForTest(''')
p=debug/'Bench.kt'
rep(p,'''        delay(1000)
        phase("scrub")''','''        if (activity.intent.getBooleanExtra("pixelCheck", false)) {
            state.frame = 0
            state.engine.awaitEffects()
            state.engine.awaitMedia()
            delay(500)
            state.engine.awaitVideoFrames(state.scene, 0)
            for (ms in listOf(117, 513)) {
                val result = state.engine.livePixelCheck(ms, 720)
                Log.i("AMBench", "pixels $result")
            }
        }
        delay(1000)
        phase("scrub")''')
