from pathlib import Path
import json

def replace(path, before, after):
    p = Path(path)
    text = p.read_text()
    if text.count(before) != 1:
        raise RuntimeError((path, before[:100], text.count(before)))
    p.write_text(text.replace(before, after, 1))

def add(path, text):
    p = Path(path)
    assert not p.exists(), path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)

p = 'android/build.gradle.kts'
replace(p, '"app.absentmotion.x7a.v3"', '"app.absentmotion.x7a.v4"')
replace(p, '"AbsentMotion X7a V3"', '"AbsentMotion X7a V4"')
replace(p, '"-x7a-v3"', '"-x7a-v4"')

add('shared/kotlin/app/absentmotion/editor/PreviewWorkload.kt', '''package app.absentmotion.editor

internal fun effectPreviewWeight(id: String): Int = when (id.substringAfterLast('.').lowercase()) {
    "motionblur", "motionblur4", "shutterblur", "rays", "radialrays", "zoomblur", "glow", "gaussianblur", "directionalblur", "pixelsort", "volumetricclouds", "datamosh", "echo", "videofeedback", "fracture3d", "scatter3d" -> 8
    "tile", "tiles", "circularripple", "circularripple2", "wavewarp", "wavewarp2", "ripple", "warp", "puppet", "mirror", "kaleidoscope" -> 4
    "oscillate", "oscillate3", "swing", "swing2", "scaleassist", "spin", "autoshake", "randomdisplace", "randomjitter" -> 1
    else -> 3
}

internal fun workloadDivisor(preferred: Int, fps: Int, load: Int): Int = maxOf(preferred, when {
    load >= 96 || (fps >= 50 && load >= 48) -> 8
    load >= 16 -> 4
    else -> 1
})

internal fun EditorState.performancePreviewDivisor(): Int {
    val preferred = settings.previewQuality.divisor
    return if (!app.absentmotion.platform.PlatformFeatures.desktop && settings.lighterPreview && settings.smoothPlayback && !settings.fullMotionBlur)
        workloadDivisor(preferred, scene.fps, scene.node.previewEffectLoad()) else preferred
}
''')
p = 'shared/kotlin/app/absentmotion/model/XmlNode.kt'
replace(p, '    @Volatile private var editFlagsCache: Int = -1', '''    @Volatile private var editFlagsCache: Int = -1
    @Volatile private var previewLoadCache: Int = -1

    internal fun previewEffectLoad(): Int {
        val cached = previewLoadCache
        if (cached >= 0) return cached
        var score = 0
        if (this["hidden"] != "true") {
            score = when {
                name == "effect" -> app.absentmotion.editor.effectPreviewWeight(this["id"].orEmpty())
                this["fillVideo"] != null -> 4
                else -> 0
            }
            for (child in children) {
                score += child.previewEffectLoad()
                if (score >= 256) { score = 256; break }
            }
        }
        previewLoadCache = score
        return score
    }''')
p = 'shared/kotlin/app/absentmotion/ui/editor/Preview.kt'
replace(p, 'import app.absentmotion.editor.PreviewCache', 'import app.absentmotion.editor.PreviewCache\nimport app.absentmotion.editor.performancePreviewDivisor')
replace(p, '    val chosenDivisor = state.settings.previewQuality.divisor', '    val chosenDivisor = state.performancePreviewDivisor()')
replace(p, '    LaunchedEffect(state.scene, blurred) {', '    LaunchedEffect(state.scene, blurred, mobilePerformance) {')
replace(p, 'if (!playing && blurred) { kotlinx.coroutines.delay(300); blurSettled = true }', 'if (!playing && blurred && !mobilePerformance) { kotlinx.coroutines.delay(300); blurSettled = true }')
replace(p, 'accurateBlur = state.settings.fullMotionBlur || blurSettled,', 'accurateBlur = state.settings.fullMotionBlur || (!mobilePerformance && blurSettled),')
p = 'shared/kotlin/app/absentmotion/editor/PreviewCache.kt'
replace(p, 'CacheKey(state.projectId, state.scene, state.settings.previewQuality.divisor,', 'CacheKey(state.projectId, state.scene, state.performancePreviewDivisor(),')
replace(p, 'val divisor = state.settings.previewQuality.divisor', 'val divisor = state.performancePreviewDivisor()')
replace(p, 'private const val POOL = AHEAD + 3', 'private fun lookaheadFor(width: Int, height: Int): Int = if (width.toLong() * height <= 262144L) 6 else AHEAD')
replace(p, 'budget - POOL * 4L * width * height', 'budget - (lookaheadFor(width, height) + 3) * 4L * width * height')
replace(p, '    private val decoded = HashMap<Int, Decoded>()', '    private val lookahead = lookaheadFor(width, height)\n    private val pool = lookahead + 3\n    private val decoded = HashMap<Int, Decoded>()')
replace(p, 'for (k in 1..AHEAD)', 'for (k in 1..lookahead)')
replace(p, 'now..now + AHEAD', 'now..now + lookahead')
replace(p, 'target..target + AHEAD', 'target..target + lookahead')
replace(p, 'decoded.size < POOL', 'decoded.size < pool')
replace(p, 'if (wanted != target || closed || epoch.get() != version) return\n            decode(target + k, version)', 'if (!ahead || closed || epoch.get() != version) return\n            if (target + k < wanted) continue\n            if (!current(target + k, version)) return\n            decode(target + k, version)')
replace(p, 'if (closed || epoch.get() != version) return\n            if (recent.lastOrNull()', 'if (closed || epoch.get() != version) return\n            if (shown?.frame == frame && shown?.image === image) return\n            if (recent.lastOrNull()')
for name, before, after in [
    ('Timeline.kt', 'val divisor = state.settings.previewQuality.divisor', 'val divisor = state.performancePreviewDivisor()'),
    ('RenderPreview.kt', 'state.settings.previewQuality.divisor == request.key.divisor', 'state.performancePreviewDivisor() == request.key.divisor')]:
    p = 'shared/kotlin/app/absentmotion/ui/editor/' + name
    replace(p, 'import app.absentmotion.editor.PreviewCache', 'import app.absentmotion.editor.PreviewCache\nimport app.absentmotion.editor.performancePreviewDivisor')
    replace(p, before, after)
p = 'shared/kotlin/app/absentmotion/ui/editor/PreviewMode.kt'
replace(p, 'import app.absentmotion.editor.EditorState', 'import app.absentmotion.editor.EditorState\nimport app.absentmotion.editor.performancePreviewDivisor')
replace(p, 'Text(stringResource(quality.label), color = if (quality == PreviewQuality.Full) Color.White else Am.Accent,', 'Text(if (state.performancePreviewDivisor() > quality.divisor) "1/${state.performancePreviewDivisor()}" else stringResource(quality.label), color = if (state.performancePreviewDivisor() == 1) Color.White else Am.Accent,')

p = 'shared/cpp/effects.h'
replace(p, 'struct Palette;', '''struct Palette;

class PreviewEffectScope {
public:
    explicit PreviewEffectScope(bool lightweight);
    ~PreviewEffectScope();
    PreviewEffectScope(const PreviewEffectScope&) = delete;
    PreviewEffectScope& operator=(const PreviewEffectScope&) = delete;
private:
    bool previous;
};''')
p = 'shared/cpp/effects.cpp'
replace(p, 'const float kWrapPixels = 4096;', '''const float kWrapPixels = 4096;
thread_local bool tLightweightPreview = false;
float WrapPixels() { return tLightweightPreview ? 1024.0f : kWrapPixels; }''')
replace(p, 'bool TilesEffect(const std::string& id) { return TilesLayer(id); }', '''PreviewEffectScope::PreviewEffectScope(bool lightweight) : previous(tLightweightPreview) { tLightweightPreview = lightweight; }
PreviewEffectScope::~PreviewEffectScope() { tLightweightPreview = previous; }

bool TilesEffect(const std::string& id) { return TilesLayer(id); }''')
f = Path(p)
s = f.read_text()
start = s.index('sk_sp<SkImageFilter> EffectRuntime::chain(')
assert s[start:].count('kWrapPixels') == 11, s[start:].count('kWrapPixels')
f.write_text(s[:start] + s[start:].replace('kWrapPixels', 'WrapPixels()'))
replace(p, '''    size_t at = 0, shapeAt = 0;
    const auto own = [&]() -> const SkRect& {
        if (!shape || shapeAt != at) shape = CroppedBox(layer, t, at), shapeAt = at;
        return *shape;
    };''', '''    size_t at = 0, cropScanned = 0;
    const auto own = [&]() -> const SkRect& {
        bool changed = !shape || at < cropScanned;
        if (at < cropScanned) cropScanned = 0;
        for (; cropScanned < at; ++cropScanned) {
            const auto& e = layer.effects[cropScanned];
            changed = changed || (!e.hidden && e.id == "absent.crop");
        }
        if (changed) shape = CroppedBox(layer, t, at);
        return *shape;
    };''')
f = Path(p)
s = f.read_text()
a = s.index('    const auto pointwiseAfter = [&](size_t from) {', s.index('EffectRuntime::chain('))
b = s.index('    bool wrapped = false;', a)
s = s[:a] + '''    std::vector<uint8_t> pointwiseSuffix;
    const auto pointwiseAfter = [&](size_t from) {
        if (pointwiseSuffix.empty()) {
            pointwiseSuffix.assign(end + 1, 1);
            for (size_t j = end; j-- > 0;) {
                const LayerEffect& next = layer.effects[j];
                bool safe = true;
                if (!next.hidden && next.id != kLift && !(layer.video && next.id == "absent.datamosh")) {
                    const Definition* d = find(next.id);
                    safe = next.id != kPuppet && !BuiltIn(next.id) && !(d && d->shader && (!d->pointwise || d->blurred));
                }
                pointwiseSuffix[j] = safe && pointwiseSuffix[j + 1];
            }
        }
        return pointwiseSuffix[std::min(from, end)] != 0;
    };
''' + s[b:]
a = s.index('    const auto needed = [&](size_t from) {', s.index('EffectRuntime::chain('))
b = s.index('    const auto kept =', a)
s = s[:a] + '''    std::vector<float> reachMemo;
    std::vector<uint8_t> reachKnown;
    const auto needed = [&](size_t from) {
        if (reachMemo.empty()) { reachMemo.resize(end); reachKnown.resize(end); }
        float sum = 0;
        for (size_t j = from; j < end; j++) {
            if (!reachKnown[j]) {
                const LayerEffect& next = layer.effects[j];
                float r = 0;
                if (!next.hidden && next.id != kLift && !(layer.video && next.id == "absent.datamosh")) {
                    const Definition* d = find(next.id);
                    if ((BuiltIn(next.id) || (d && d->shader)) &&
                        (!TightEffectReach(next, d ? &d->defaults : nullptr, t, area, scene, &r) || !std::isfinite(r))) r = INFINITY;
                }
                reachMemo[j] = r;
                reachKnown[j] = 1;
            }
            if (!std::isfinite(reachMemo[j])) return reach;
            sum += reachMemo[j];
        }
        return std::min(sum, reach);
    };
''' + s[b:]
f.write_text(s)
replace(p, 'else if (automatic && sv == "pixel")', 'else if (automatic && sv == "previewSamples") put({tLightweightPreview ? 12.0f : 48.0f});\n                    else if (automatic && sv == "pixel")')
p = 'shared/cpp/engine.cpp'
replace(p, '        SetFastShutterBlur(!fAccurateBlur);', '        const PreviewEffectScope effectBudget(!fAccurateBlur && std::max(target->width, target->height) <= 512);\n        SetFastShutterBlur(!fAccurateBlur);')
replace(p, '        SetFastShutterBlur(!accurateBlur);', '        const PreviewEffectScope effectBudget(!accurateBlur && std::max(width, height) <= 512);\n        SetFastShutterBlur(!accurateBlur);')
p = 'shared/cpp/motion.cpp'
replace(p, '''            const double c = Integral(e, "frequency", l, s, 2) + Param(e, "phase", t, 0) / 2;
            const float kind = Param(e, "wave", t, 0), m = Param(e, "magnitude", t, 25), angle = Param(e, "angle", t, 45);''', '''            const float m = Param(e, "magnitude", t, 25);
            if (m == 0) continue;
            const double c = Integral(e, "frequency", l, s, 2) + Param(e, "phase", t, 0) / 2;
            const float kind = Param(e, "wave", t, 0), angle = Param(e, "angle", t, 45);''')
p = Path('shared/assets/effects/rays.json')
d = json.loads(p.read_text())
s = d['sksl']
assert s.count('uniform float intensity;') == 1
s = s.replace('uniform float intensity;', 'uniform float intensity;\nuniform float previewSamples;')
assert s.count('    for (int i = 0; i < 48; i++) {\n        float t = float(i) / 47.0;') == 1
s = s.replace('    for (int i = 0; i < 48; i++) {\n        float t = float(i) / 47.0;', '''    float count = previewSamples > 0.0 ? clamp(previewSamples, 2.0, 48.0) : 48.0;
    if (count < 48.0 && intensity <= 0.0) return src;
    for (int i = 0; i < 48; i++) {
        if (float(i) >= count) break;
        float t = float(i) / (count - 1.0);''')
s = s.replace('sum / 24.0 * intensity', 'sum / (count * 0.5) * intensity')
assert s.count('1.0, 48.0);') == 1
s = s.replace('1.0, 48.0);', '1.0, previewSamples > 0.0 ? clamp(previewSamples, 2.0, 48.0) : 48.0);')
d['sksl'] = s
p.write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
p = Path('shared/assets/effects/circularripple.json')
d = json.loads(p.read_text())
s = d['sksl']
before = '    float wave = sin(6.2831853 * (frequency * r + (style > 0.5 ? phase : -phase)));'
assert s.count(before) == 1
s = s.replace(before, '    if (strength == 0.0 || fade == 0.0) return image.eval(style > 0.5 ? clamp(coord, screen.xy + 0.5, screen.xy + screen.zw - 0.5) : coord);\n' + before)
d['sksl'] = s
p.write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')

add('android/src/test/kotlin/app/absentmotion/editor/PreviewWorkloadTest.kt', '''package app.absentmotion.editor

import app.absentmotion.model.XmlNode
import org.junit.Assert.assertEquals
import org.junit.Test

class PreviewWorkloadTest {
    @Test fun heavy60FpsShakesStartAtEighthResolution() {
        val children = List(4) { XmlNode("shape", children = listOf(
            XmlNode("effect", mapOf("id" to "absent.tiles")),
            XmlNode("effect", mapOf("id" to "absent.motionblur")),
            XmlNode("effect", mapOf("id" to "absent.oscillate")),
            XmlNode("effect", mapOf("id" to "absent.circularripple"))
        )) }
        val load = XmlNode("scene", children = children).previewEffectLoad()
        assertEquals(68, load)
        assertEquals(8, workloadDivisor(4, 60, load))
        assertEquals(4, workloadDivisor(4, 30, load))
    }
    @Test fun hiddenSubtreesAndRepeatedReadsAreSafe() {
        val fx = XmlNode("effect", mapOf("id" to "absent.rays"))
        val hidden = XmlNode("shape", mapOf("hidden" to "true"), List(20) { fx })
        val scene = XmlNode("scene", children = listOf(fx, hidden))
        repeat(50) { assertEquals(8, scene.previewEffectLoad()) }
        assertEquals(256, XmlNode("scene", children = List(1000) { fx }).previewEffectLoad())
        assertEquals(1, workloadDivisor(1, 30, 0))
    }
}
''')
print('X7a V4: shared renderer, fast blur, workload and cache updates applied')

# Measure actual cached-frame draw calls instead of the decoder's 'shown' counter.
# Frame sets are collected only while the debug benchmark is running.
p = 'shared/kotlin/app/absentmotion/engine/RenderStats.kt'
replace(p, '    private val shown = HashSet<Int>()', '''    private val shown = HashSet<Int>()
    private val drawn = HashSet<Int>()

    @Synchronized fun cachedDraw(frame: Int) {
        if (recording) drawn.add(frame)
    }
    @Synchronized fun takeCachedDraws(): Set<Int> = drawn.toSet().also { drawn.clear() }
    @Synchronized fun renderedTimes(): Set<Int> = shown.toSet()''')
p = 'shared/kotlin/app/absentmotion/ui/editor/RenderPreview.kt'
replace(p, '        drawRect(background)\n        drawImage(', '''        if (state.playing && app.absentmotion.engine.RenderStats.recording)
            app.absentmotion.engine.RenderStats.cachedDraw(shown.frame)
        drawRect(background)
        drawImage(''')
p = 'android/src/debug/kotlin/app/absentmotion/Bench.kt'
replace(p, '        RenderStats.take()\n        synchronized(ui)', '''        RenderStats.take()
        RenderStats.takeCachedDraws()
        val initialFrame = state.frame
        synchronized(ui)''')
replace(p, '        val cachePlayer = if (name == "cached") PreviewCache.player else null\n        val cacheStart = cachePlayer?.shows ?: 0L\n', '')
replace(p, '        val (renders, nativeDistinct) = RenderStats.take()\n        val distinct = if (cachePlayer != null) (cachePlayer.shows - cacheStart).toInt() else nativeDistinct', '''        val liveTimes = RenderStats.renderedTimes()
        val drawn = RenderStats.takeCachedDraws()
        val (renders, nativeDistinct) = RenderStats.take()
        val distinct = if (name == "cached") drawn.size else nativeDistinct
        val lastFrame = state.frame
        // The first and last frame can straddle the measurement boundary.
        // Count missing frames in the interior, not merely total render calls.
        val expected = if (name in listOf("play", "cached") && lastFrame > initialFrame)
            (initialFrame + 1 until lastFrame) else IntRange.EMPTY
        val missed = expected.count { if (name == "cached") it !in drawn else state.scene.frameStart(it) !in liveTimes }''')
replace(p, '.put("renders", renders.size).put("distinct", distinct).put("previewFps", distinct / elapsed)', '''.put("renders", renders.size).put("distinct", distinct).put("previewFps", distinct / elapsed)
            .put("targetFps", state.scene.fps).put("interiorFrames", expected.count()).put("missedInteriorFrames", missed)''')
replace(p, 'result.put("uiFrames", frames.size).put("uiSlow", frames.count { it > 1000.0 / 60 })', '''result.put("uiFrames", frames.size).put("uiSlow", frames.count { it > 1000.0 / 60 })
                .put("uiMax", frames.maxOrNull() ?: 0.0)''')
print('X7a V4 draw-based benchmark counters installed')

# Keep the upstream catalogue validator aware of the new engine-supplied uniform.
replace('tools/effect_lint.py', '"pixel", "sourceInset", "cropped"}', '"pixel", "sourceInset", "cropped", "previewSamples"}')
# Prevent loops and playback speed preferences from distorting benchmark frame counts.
p = 'android/src/debug/kotlin/app/absentmotion/TestHooks.kt'
replace(p, '            activity.settings.lighterPreview = true', '''            activity.settings.loopingPlay = false
            activity.settings.playbackSpeed = 4
            activity.settings.fullMotionBlur = false
            activity.settings.lighterPreview = true''')
# Proxy generation and explicit preview preparation each have their own 600s cap.
replace('tools/perf_bench.py', 'deadline = time.time() + 600 + 4 * seconds', 'deadline = time.time() + 1350 + 5 * seconds')

# The new engine-supplied rays uniform must also be covered by the exact
# shader contract test. Require it for rays only; reject it elsewhere.
replace('android/src/test/kotlin/app/absentmotion/effects/EffectPackTest.kt',
    '                (if ("pixel" in uniforms) mapOf("pixel" to ("float" to false)) else emptyMap()) +',
    '''                (if ("pixel" in uniforms) mapOf("pixel" to ("float" to false)) else emptyMap()) +
                (if (effect.key == "rays") mapOf("previewSamples" to ("float" to false)) else emptyMap()) +''')
