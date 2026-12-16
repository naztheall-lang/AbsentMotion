"""Apply the xoMotion Android changes after the pinned X7a V5 patches."""
from pathlib import Path
import re

shared = Path("shared/kotlin/app/absentmotion")
android = Path("android/src/main/kotlin/app/absentmotion")
debug = Path("android/src/debug/kotlin/app/absentmotion")
tests = Path("android/src/test/kotlin/app/absentmotion")
ui = shared / "ui"
def rep(p, a, b, times=1):
    p = Path(p)
    s = p.read_text()
    assert s.count(a) == times, (p, a[:80], s.count(a))
    p.write_text(s.replace(a, b))

def section(p, a, b, content):
    s = p.read_text()
    i = s.index(a)
    j = s.index(b, i)
    p.write_text(s[:i] + content + s[j:])

def new(p, s):
    assert not p.exists(), p
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(s)

p = shared / "library/AppSettings.kt"
rep(p, 'if (lighterPreview) { if (app.absentmotion.platform.PlatformFeatures.desktop) PreviewQuality.Half else PreviewQuality.Quarter }', 'if (lighterPreview) PreviewQuality.Half')
rep(p, '    var smoothPlayback: Boolean', '''    private var previewRateState by mutableStateOf(prefs.getInt("xoPreviewRate", -1))
    var previewRate: Int
        get() = if (previewRateState == -1) {
            if (lighterPreview && !app.absentmotion.platform.PlatformFeatures.desktop) 30 else 0
        } else previewRateState
        set(value) { previewRateState = value; prefs.edit().putInt("xoPreviewRate", value).apply() }

    var smoothPlayback: Boolean''')
rep(p,'get() = backgroundPreviewState ?: (!lighterPreview || smoothPlayback)', 'get() = backgroundPreviewState ?: !lighterPreview')
rep(shared/"media/VideoProxies.kt", "AppSettings.lighterPreview(context)) 360 else", "AppSettings.lighterPreview(context)) 540 else")

p=shared/"editor/PreviewWorkload.kt"
s=p.read_text()
p.write_text(s[:s.index("internal fun workloadDivisor")] + '''internal fun EditorState.performancePreviewDivisor(): Int = settings.previewQuality.divisor

internal class PreviewClock {
    private var last = Long.MIN_VALUE
    private var next = Long.MIN_VALUE
    private var previousCap = 0

    fun due(now: Long, cap: Int, force: Boolean = false): Boolean {
        if (cap <= 0) { previousCap = 0; return true }
        val period = 1_000_000_000L / cap
        if (force || previousCap != cap || now < last || next == Long.MIN_VALUE || now - next > period) {
            previousCap = cap
            next = now + period
        } else {
            if (now + 1_000_000L < next) return false
            next += period
        }
        last = now
        return true
    }
}
''')
p=ui/"editor/EditorScreen.kt"
rep(p, '            var shown = startFrame', '''            var shown = startFrame
            val previewClock = app.absentmotion.editor.PreviewClock()''')
rep(p, '                if (state.frame != shown) {','''                val seeking = state.frame != shown
                if (seeking) {''')
rep(p,'                    state.frame = maxOf(frame, startFrame)', '''                    val cap = state.settings.previewRate
                    val limit = if (cap > 0 && fps * speed > cap * 4 && state.liveRecording == null &&
                        !app.absentmotion.editor.PreviewCache.covers(frame)) cap else 0
                    if (previewClock.due(now, limit, seeking || frame == state.scene.lastFrame)) {
                        val wanted = maxOf(frame, startFrame)
                        if (wanted != state.frame) state.frame = wanted
                    }''')
p=ui/"editor/Preview.kt"
section(p, '            val adaptive = app.absentmotion.engine.AdaptivePreview', '        } else {\n            playDivisor', '''            playDivisor = chosenDivisor
''')
section(p,'    val divisor = when {','    val quality = 1f / divisor', '''    var moving by remember(state) { mutableStateOf(false) }
    LaunchedEffect(state, mobilePerformance) {
        if (!mobilePerformance) return@LaunchedEffect
        snapshotFlow { if (state.playing) -1 else state.frame }.collectLatest { frame ->
            moving = true
            if (frame >= 0) {
                delay(145)
                moving = false
            }
        }
    }
    val divisor = when {
        mobilePerformance && (state.playing || moving || gesture != IDLE) -> chosenDivisor
        mobilePerformance -> 1
        state.settings.quickerWhileMoving && (state.playing || gesture != IDLE) -> PreviewQuality.Quarter.divisor
        state.playing -> maxOf(chosenDivisor, playDivisor)
        else -> chosenDivisor
    }
''')
rep(p, '    val blurred = remember(state.scene) { state.scene.node.hasEffect', '    val blurred = !mobilePerformance && remember(state.scene) { state.scene.node.hasEffect')
rep(p, '        snapshotFlow { state.timeMs to state.playing }', '        if (mobilePerformance || !blurred) { blurSettled = false; return@LaunchedEffect }\n        snapshotFlow { state.timeMs to state.playing }')
rep(p,'snapshotFlow { state.timeMs.takeUnless { state.playing } }','snapshotFlow { if (state.playing) null else state.timeMs }',2)
rep(p,'        PreviewCache.checkerCell = 25f * (if (refPx > 0f) refPx * quality else size.width * quality / 1080f)', '''        val cacheScale = if (mobilePerformance) 1f / chosenDivisor else quality
        PreviewCache.checkerCell = 25f * (if (refPx > 0f) refPx * cacheScale else size.width * cacheScale / 1080f)''')
p=ui/"editor/PlaybackControl.kt"
rep(p,'        DropdownMenu(expanded = open, onDismissRequest = { open = false }, containerColor = Am.Field) {','''        DropdownMenu(expanded = open, onDismissRequest = { open = false }, containerColor = Am.Field) {
            if (!desktop) {
                DropdownMenuItem(text = { Text("Preview only   /   Project ${state.scene.fps} fps", color = Am.Accent, fontSize = 12.sp) }, onClick = {}, enabled = false)
                listOf(30 to "30 fps", 24 to "24 fps", 0 to "Project rate").forEach { (rate, label) ->
                    DropdownMenuItem(text = { Text(label) }, trailingIcon = { if (settings.previewRate == rate) Text("✓", color = Am.Accent) },
                        colors = colors, onClick = { settings.previewRate = rate; open = false })
                }
                DropdownMenuItem(text = { Text("Playback resolution", color = Am.Accent, fontSize = 12.sp) }, onClick = {}, enabled = false)
                app.absentmotion.library.PreviewQuality.entries.forEach { level ->
                    DropdownMenuItem(text = { Text(stringResource(level.label)) }, trailingIcon = { if (settings.previewQuality == level) Text("✓", color = Am.Accent) },
                        colors = colors, onClick = { settings.previewQuality = level; open = false })
                }
            }''')
rep(p, '            stringResource(if (active) R.string.play_pause else R.string.play_play), Modifier.fillMaxSize(),','''            stringResource(if (active) R.string.play_pause else R.string.play_play),
            Modifier.fillMaxSize().padding(3.dp).background(if (active) Am.AccentDeep else Am.FieldHi, androidx.compose.foundation.shape.RoundedCornerShape(9.dp)),''')
p=shared/"model/XmlNode.kt"
rep(p,'        @Volatile var videoTracks: List<LayerTrack>? = null','''        @Volatile var videoTracks: List<LayerTrack>? = null
        @Volatile var videoWindow: app.absentmotion.media.VideoWindow? = null''')
p=shared/"media/PreviewVideoStamp.kt"
rep(p, 'private const val WARM_MS = 1000','''private const val WARM_MS = 1000
internal class VideoWindow(val second: Int, val tracks: List<LayerTrack>)''')
rep(p, '    val tracks = cache.videoTracks', '    val all = cache.videoTracks')
rep(p, '    fun at(ms: Int, among: List<LayerTrack>) = among.mapNotNull { track -> track.timeAt(ms.toDouble(), true)?.let { VideoSample(track, it.ms) } }','''    if (all.isEmpty()) return emptyList()
    val second = timeMs / 1000
    val tracks = if (all.size < 16 || timeMs < 0 || warmMs !in 0..WARM_MS) all else {
        cache.videoWindow?.takeIf { it.second == second }?.tracks ?: run {
            val start = second * 1000L
            all.filter { it.endMs > start - 1000L && it.startMs < start + 2000L }.also {
                cache.videoWindow = VideoWindow(second, it)
            }
        }
    }
    fun at(ms: Int, among: List<LayerTrack>) = among.mapNotNull { track ->
        if (ms < track.startMs || ms >= track.endMs) null
        else track.timeAt(ms.toDouble(), true)?.let { VideoSample(track, it.ms) }
    }''')
rep(p,'    if (!warm) return now','    if (!warm || now.size == tracks.size || maxWarm <= 0) return now')
p=android/"media/VideoLibrary.kt"
rep(p, '    private val lock = Mutex()', '''    private val lock = Mutex()
    private val detailLock = Mutex()''')
rep(p, '                        if (lightPreview()) {\n                            decoderLock.withLock { sharp?.close(); sharp = null }\n                            continue\n                        }','''                        if (lightPreview()) {
                            if (latest !== request || paused || stopped || request.playing) continue
                            detailLock.withLock {
                                if (latest === request && !paused && !stopped) {
                                    try { decode(request, layer, exact = false, full = true) }
                                    catch (e: CancellationException) { throw e }
                                    catch (e: Exception) { Log.w("AMVideo", "Detail frame unavailable", e) }
                                    finally { decoderLock.withLock { sharp?.close(); sharp = null } }
                                }
                            }
                            continue
                        }''')
rep(p,'if (!lightPreview() && !request.playing && proxy != null && !publishedSharp) {','''if (!request.playing && proxy != null && !publishedSharp &&
                            (!lightPreview() || activeAt(request.scene, request.timeMs, false).any { it.layer.id == id })) {''')
rep(p, 'delay(SHARP_AFTER_MS)\n                                if (!lightPreview() && latest === request && !stopped)', '''delay(if (lightPreview()) 375L else SHARP_AFTER_MS)
                                if (latest === request && !paused && !stopped)''')
rep(p, '        val wanted = visible(request).associateBy { it.layer.id }\n        for ((id, session) in sessions.toMap()) {', '''        val samples = visible(request)
        if (samples.size == sessions.size && samples.all { sessions[it.layer.id]?.uri == it.layer.mediaFill?.uri }) return
        val wanted = samples.associateBy { it.layer.id }
        for ((id, session) in sessions.toMap()) {''')
rep(p, '                if (!obsolete()) engine.videoFrameReady()', '''                if (!obsolete() && (!request.playing || latest === request)) engine.videoFrameReady()''')
rep(p, '            if (publishedPts == pts && (publishedSharp || !full)) { ready(); return source }', '''            if (publishedPts == pts && (publishedSharp || !full)) {
                if (exact || !request.playing || installed[id]?.matches(request.scene, request.timeMs, true) != true) ready()
                return source
            }''')
p=ui/"editor/Timeline.kt"
rep(p,'    val strips by remember(view) { derivedStateOf { view.stripWindow() } }','''    val liveStrips by remember(view) { derivedStateOf { view.stripWindow() } }
    val freeze = state.playing && state.settings.lighterPreview && !deskLayout
    val strips = if (freeze) remember(view, state.scene.node) { view.stripWindow() } else liveStrips''')
rep(p,'    val locks = listOf(rememberVectorPainter(TimelineIcons.LockOpen), rememberVectorPainter(TimelineIcons.Lock), rememberVectorPainter(TimelineIcons.LockTiming))','''    val unlocked = rememberVectorPainter(TimelineIcons.LockOpen)
    val locked = rememberVectorPainter(TimelineIcons.Lock)
    val timingLocked = rememberVectorPainter(TimelineIcons.LockTiming)
    val locks = remember(unlocked, locked, timingLocked) { listOf(unlocked, locked, timingLocked) }''')
rep(shared/"editor/EditorState.kt", '    private var liveRecording: LiveRecording? = null', '''    private var liveRecording: LiveRecording? = null
    internal val recordingMotion: Boolean get() = liveRecording != null''')
rep(ui/"editor/EditorScreen.kt", 'state.liveRecording == null', '!state.recordingMotion')
p=ui/"editor/Timeline.kt"
for a,b in [('PillColor get() = Am.Button','PillColor get() = Am.Accent'),('val timecode = TextStyle(color = Am.OnDark, fontSize = 14.sp, fontFamily = font)', 'val timecode = TextStyle(color = Am.OnAccent, fontSize = 12.sp, fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace, fontWeight = androidx.compose.ui.text.font.FontWeight.Bold)'),('PillNotch = 5.dp','PillNotch = 2.dp'),('PillHeight = 16.7.dp','PillHeight = 19.dp'),('PillWidth = 70.dp','PillWidth = 76.dp'),('PillTop = 17.8.dp','PillTop = 16.dp'),('RulerMajor get() = Am.Inactive','RulerMajor get() = Am.Caption'),('TickShort = 5.dp','TickShort = 3.dp'),('MIN_TICK_GAP_DP = 3f','MIN_TICK_GAP_DP = 5f'),('SelectedRowShade = 0.16f','SelectedRowShade = 0.24f'),('val round = (if (deskLayout) 4.dp else 1.dp).toPx()', 'val round = 4.dp.toPx()')]:
    rep(p,a,b)
s=p.read_text()
p.write_text(s[:s.index('    val glyphs = timecode.map')] + '''    val text = measurer.measure(timecode, styles.timecode)
    drawText(text, topLeft = Offset((left + right - text.size.width) / 2, (top + bottom - text.size.height) / 2))
}
''')
p=ui/"theme/Am.kt"
colors = dict(TopBar="111723",PreviewBg="070B12",TimelineBg="0B1019",Panel="121925",PanelInset="182231",Button="202E42",Field="1B283A",FieldHi="304766",Chosen="365477",Well="0C131F",Deepest="05080F",Line="273648",MenuLine="263649",KeyDigit="2A3B51",KeySymbol="172334",OnDark="F5F9FF",OnDarkDim="AABCD3",Caption="C5D9F2",Faint="8B9EBB",Inactive="60728B",Accent="84C5FF",AccentLit="BCDAFF",AccentGlow="B8ECFF",AccentDeep="184B7D",OnAccent="061322",Cool="8BF2D7",CoolDeep="104F50",Gold="FFD084",Favorite="FFE59D",Warning="FF8A92",Bookmark="FF929C",LayerBar="81B5EE",LayerBarStripe="5496DE",TextBar="E7C48E",TextBarStripe="DBAD6D",AudioBar="5145A2",AudioWave="DED6FF",OnBar="08111F")
dark=dict(HomeBg="090E17",Card="131D2B",SheetBg="0C131E",Navy="F3F8FF",HomeAccent="84C5FF",OnNavy="0B1829",OnNavyAccent="155597",NavyHi="D5E4F5",NavyLine="A7BAD0",HomeInk="F0F7FF",HomeMid="BACDE3",HomeDim="9FB3CE",HomeFaint="566B89",HomeLine="25364E",HomePanel="1B293C",HomeDrawer="101A28",SwitchOff="425772",Thumb="22344C")
light=dict(HomeBg="EDF3FB",Card="FFFFFF",HomeAccent="185CA8",HomeInk="10253F",Navy="122A45",HomeMid="445973",HomeDim="516987",HomeLine="CCDBEF",HomePanel="DCE8F7",HomeDrawer="F6FAFF",SheetBg="E5EFFB",OnNavyAccent="96C9FF",NavyHi="203B5A",NavyLine="244462")
s=p.read_text()
for first,last,palette in [('val AbsentMotion = Palette(', 'val Dark = AbsentMotion.copy(',{**colors,**light}),('val Dark = AbsentMotion.copy(', 'val Daylight = Palette(',dark)]:
    i=s.index(first); j=s.index(last,i); chunk=s[i:j]
    for key,value in palette.items():
        chunk,n=re.subn(r'(\b'+key+r' = Color\(0xFF)[0-9A-F]+',r'\g<1>'+value,chunk)
        assert n==1,key
    s=s[:i]+chunk+s[j:]
p.write_text(s)
rep(ui/"theme/Themes.kt",'if (onboarding == 0 && !lookChosen) SYSTEM else DEFAULT','if (onboarding == 0 && !lookChosen) "Dark" else DEFAULT')
p=ui/"theme/Motion.kt"
for a,b in [('FastMs = 150','FastMs = 85'),('EnterMs = 210','EnterMs = 130'),('ExitMs = 150','ExitMs = 95'),('WindowFadeMs = 140','WindowFadeMs = 90'),('if (first) enterFade(10.dp, minOf(index, 6) * 30) else this','if (first && index in 0..3) enterFade(4.dp, index * 12) else this')]:
    rep(p,a,b)
p=ui/"home/HomeScreen.kt"
rep(p,'Text("AbsentMotion", color = Am.Navy, fontSize = 22.sp, fontWeight = FontWeight.Medium)', '''Row(verticalAlignment = Alignment.CenterVertically) {
                Text("xo", color = Am.HomeAccent, fontSize = 25.sp, letterSpacing = (-1).sp, fontWeight = FontWeight.Black)
                Text("Motion", color = Am.HomeInk, fontSize = 23.sp, letterSpacing = (-0.8f).sp, fontWeight = FontWeight.Bold)
            }''')
rep(p,'modifier.padding(bottom = 12.dp).fillMaxWidth().heightIn(min = 96.dp)','modifier.padding(bottom = 8.dp).fillMaxWidth().heightIn(min = 92.dp)')
rep(p,'''            .clip(RoundedCornerShape(12.dp)).background(Am.Card)
            .border(2.dp, animatedColor(if (selected) Am.Accent else Color.Transparent), RoundedCornerShape(12.dp))''','''            .clip(RoundedCornerShape(9.dp)).background(Am.Card)
            .border(if (selected) 2.dp else 1.dp, if (selected) Am.HomeAccent else Am.HomeLine, RoundedCornerShape(9.dp))''')
rep(p,'Thumbnail(info, version, thumbs, Modifier.padding(8.dp))','Thumbnail(info, version, thumbs, Modifier.padding(6.dp))')
rep(p,'Column(Modifier.padding(start = 104.dp, top = 16.dp, end = 52.dp, bottom = 12.dp))','Column(Modifier.padding(start = 98.dp, top = 13.dp, end = 44.dp, bottom = 10.dp))')
rep(p,'else facts(info).forEachIndexed','else remember(info) { facts(info) }.forEachIndexed')
rep(p,'info.title, color = Am.Navy, fontSize = 17.sp','info.title, color = Am.HomeInk, fontSize = 16.sp')
rep(p,'duration(info.durationMs),','remember(info.durationMs) { duration(info.durationMs) },')
rep(p,'title.orEmpty(), Modifier.weight(1f), color = Am.Navy, fontSize = 19.sp','title.orEmpty(), Modifier.weight(1f), color = Am.HomeInk, fontSize = 20.sp')
rep(p,'R.string.home_sort_by_date), color = Am.Navy, fontSize = 15.sp','R.string.home_sort_by_date), color = Am.HomeAccent, fontSize = 13.sp')
rep(p,'height(BarHeight + navInset).shadow(8.dp).background(Am.Card)','height(BarHeight + navInset).background(Am.Card)')
rep(p, '''.shadow(14.dp, CircleShape, ambientColor = Am.Accent, spotColor = Am.Accent)
                .background(Am.Accent, CircleShape)''','''.background(Am.Accent, RoundedCornerShape(15.dp))''')
for idx in range(4):
    rep(p, 'held && page == '+str(idx), 'page == '+str(idx))
rep(p,'    val ink = Am.Navy\n    Column(', '    val ink = if (lit) Am.HomeAccent else Am.HomeDim\n    Column(')
rep(p,'CornerRadius(h / 2f), alpha = 0.1f * glow','CornerRadius(8.dp.toPx()), alpha = 0.14f * glow')
rep(p,'val s = 1f - 0.1f * glow; scaleX = s; scaleY = s }, tint = Am.Navy','val s = 1f - 0.06f * glow; scaleX = s; scaleY = s }, tint = ink')
rep(p,'Text(label, Modifier.padding(horizontal = 2.dp), color = Am.Navy, fontWeight = FontWeight.Medium','Text(label, Modifier.padding(horizontal = 2.dp), color = ink, fontWeight = if (lit) FontWeight.Bold else FontWeight.Medium')
p=ui/"home/NewProjectSheet.kt"
rep(p, 'FieldShape = RoundedCornerShape(10.dp)', 'FieldShape = RoundedCornerShape(7.dp)')
rep(p, '.shadow(3.dp, FieldShape).background(Am.Navy, FieldShape)', '.background(Am.Navy, FieldShape)')
rep(p,'R.string.home_new_project), Modifier.padding(start = 4.dp), color = Am.Navy, fontSize = 20.sp','R.string.home_new_project), Modifier.padding(start = 4.dp), color = Am.HomeInk, fontSize = 22.sp')
p=ui/"editor/panels/EffectsPanel.kt"
rep(p,'private val RowShape = RoundedCornerShape(5.dp)','private val RowShape = RoundedCornerShape(8.dp)')
rep(p,'.height(37.dp).clip(RowShape).background(Am.Button)', '.height(40.dp).clip(RowShape).background(Am.AccentDeep)')
rep(p,'Text(stringResource(R.string.add_effect), color = Am.OnDark, fontSize = 14.sp)', 'Text(stringResource(R.string.add_effect), color = Am.AccentLit, fontSize = 14.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.Bold)')
rep(p, 'if (rail) 48.dp else 37.dp','if (rail) 48.dp else 40.dp')
rep(p,'if (rail) androidx.compose.ui.text.font.FontWeight.Medium else androidx.compose.ui.text.font.FontWeight.Normal','androidx.compose.ui.text.font.FontWeight.SemiBold')
p=ui/"editor/LayerTools.kt"
rep(p,'ToolShape = RoundedCornerShape(4.dp)','ToolShape = RoundedCornerShape(8.dp)')
rep(p,'modifier.shadow(2.dp, KeyShape).clip(KeyShape)','modifier.clip(KeyShape)')
p=ui/"editor/EditorTopBar.kt"
rep(p,'''        layer == null -> Am.TimelineBg
        inPanel -> Am.Button
        else -> Am.TopBar''','''        layer == null -> Am.TopBar
        inPanel -> Am.PanelInset
        else -> Am.Field''')
rep(p, 'Modifier.weight(1f).enterFade(),\n                color = Am.OnDark,\n                fontSize = 15.sp,', 'Modifier.weight(1f).enterFade(),\n                color = Am.Accent,\n                fontSize = 16.sp,')
rep(ui/"editor/PlayBar.kt", 'Row(modifier.background(Am.TimelineBg))', 'Row(modifier.background(Am.Panel))')
p=ui/"export/ExportScreen.kt"
rep(p,'    FrameRateField(rates, s, onChange)', '''    FrameRateField(rates, s, onChange)
    Text("Project  ${scene.fps} fps    ·    Export  ${s.fps} fps",
        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp),
        color = Am.HomeAccent, fontSize = 13.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold)''')
rep(p,'height(49.dp)) {','height(52.dp)) {')
rep(p,'clip(RoundedCornerShape(18.dp)).background(Am.SheetBg)','clip(RoundedCornerShape(12.dp)).background(Am.SheetBg)')
for p in [ui/"home/AboutScreen.kt",ui/"home/SettingsDrawer.kt",ui/"home/SettingsPage.kt",android/"MainActivity.kt"]:
    rep(p,'Text("AbsentMotion",','Text("xoMotion",')
rep(ui/"home/AboutScreen.kt",'Body(stringResource(R.string.about_licence_line))','''Body("xoMotion is a modified Android build of AbsentMotion 5.6.3. It includes changes to preview playback, media handling and the interface.")
            Body(stringResource(R.string.about_licence_line))''')
rep(ui/"home/SettingsDrawer.kt",'fontSize = if (DESK) 14.sp else 12.sp, fontWeight = if (DESK) FontWeight.Normal else FontWeight.Bold','fontSize = if (DESK) 14.sp else 13.sp, fontWeight = if (DESK) FontWeight.Normal else FontWeight.SemiBold')
p=ui/"adaptive/Adaptive.kt"
rep(p,'''    Box(modifier.size(size).clip(RoundedCornerShape(size * 0.22f)).background(LogoOrange)) {
        Image(LogoMark, null, Modifier.fillMaxSize())
    }''','''    Box(modifier.size(size).clip(RoundedCornerShape(size * 0.22f)).background(Color(0xFF102036))) {
        Image(androidx.compose.ui.res.painterResource(app.absentmotion.R.drawable.xo_photo), null,
            Modifier.fillMaxSize(), contentScale = androidx.compose.ui.layout.ContentScale.Crop)
    }''')
p=Path("android/build.gradle.kts")
rep(p, 'app.absentmotion.x7a.v5','app.xomotion.editor')
rep(p, 'AbsentMotion X7a V5','xoMotion')
rep(p, '-x7a-v5','-xo1')
for p in Path('shared/res').glob('values*/strings.xml'):
    s=p.read_text()
    def brand(m):
        line=m[0]
        if re.search(r'about_|licen[cs]e|/AbsentMotion|https?://|GitHub|FFamp|\.absproj|update_|credit|copyright',line): return line
        return line.replace('AbsentMotion','xoMotion')
    t=re.sub(r'<string name="[^"]+".*?</string>',brand,s)
    if t!=s: p.write_text(t)
p=Path('shared/res/values/strings.xml')
rep(p,'>Your projects</string>','>Projects</string>')
rep(p,'>No projects yet</string>','>Start your first edit</string>')
rep(p,'>There are no projects here. Create one to start animating.</string>','>Tap + to create a project or import an existing edit.</string>')
rep(p,'>Instant playback + quick cache</string>','>Quick cache at playhead</string>')
res=Path("android/src/main/res")
(res/"mipmap-anydpi-v26/ic_launcher.xml").write_text("""<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/xo_backdrop"/>
    <foreground android:drawable="@android:color/transparent"/>
</adaptive-icon>
""")
new(res/"drawable/xo_backdrop.xml", """<inset xmlns:android="http://schemas.android.com/apk/res/android"
    android:insetTop="-38.89%" android:insetBottom="-38.89%">
    <bitmap android:src="@drawable/xo_photo" android:gravity="fill" android:filter="true"/>
</inset>
""")
photo = res/"drawable-nodpi/xo_photo.webp"
photo.parent.mkdir(exist_ok=True,parents=True)
import base64,os
photo.write_bytes(Path(os.environ['XO_PHOTO']).read_bytes() if 'XO_PHOTO' in os.environ else base64.b64decode("UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA"))
p=tests/"editor/PreviewWorkloadTest.kt"
rep(p,"heavy60FpsShakesStartAtEighthResolution", "effectMetricsDoNotDrivePreviewResolution")
rep(p,'''        assertEquals(8, workloadDivisor(4, 60, load))
        assertEquals(4, workloadDivisor(4, 30, load))''','''        val clock = PreviewClock()
        assertEquals(30, (0 until 60).count { clock.due(it * 1_000_000_000L / 60, 30) })
        assertEquals(60, (0 until 60).count { clock.due(it * 1_000_000_000L / 60, 0) })
        assertEquals(24, (0 until 90).count { clock.due(it * 1_000_000_000L / 90, 24) })
        assertEquals(true, clock.due(1_000_000_000L, 24, true))
        assertEquals(false, clock.due(1_002_000_000L, 24))
        assertEquals(true, clock.due(4_000_000_000L, 24))''')
rep(p,'        assertEquals(1, workloadDivisor(1, 30, 0))','')
p=tests/"media/VideoSamplesTest.kt"
rep(p,'    @Test fun exactFramesOnlyDecodeWhatIsShown()', '''    @Test fun manyClipsStayCorrectAcrossCutsAndSeeks() {
        val clips = (1..200).joinToString("") {
            """<shape id="$it" startTime="${(it-1)*500}" endTime="${it*500-1}" fillType="media" fillVideo="v.mp4" s=".rect"/>"""
        }
        val project = Scene.parse("""<scene width="100" height="100" fps="60" totalTime="100000">$clips</scene>""")
        for (ms in listOf(0, 499, 500, 999, 1000, 61234, 99999, 2800, 1)) {
            assertEquals(listOf(ms / 500L + 1), project.videoSamples(ms, true, false).map { it.layer.id })
        }
        assertEquals(listOf(2L,3L), project.videoSamples(900, true, true, 250, 2).map { it.layer.id })
    }

    @Test fun exactFramesOnlyDecodeWhatIsShown()''')
p=debug/"TestHooks.kt"
rep(p, 'activity.settings.previewQuality = app.absentmotion.library.PreviewQuality.Quarter','''activity.settings.previewQuality = app.absentmotion.library.PreviewQuality.Half
            activity.settings.previewRate = 0''')
p=debug/"Bench.kt"
rep(p, '        phase("play") {','''        if (activity.intent.getBooleanExtra("x7aBench", false)) {
            state.settings.previewRate = 30
            phase("balanced") {
                val start = state.frame
                state.playing = true
                delay(seconds * 1000L)
                state.playing = false
                state.frame - start
            }
            state.frame = 0
            state.settings.previewRate = 0
            delay(750)
        }
        phase("play") {''')
rep(p,'        state.engine.awaitMedia()', '''        Log.i("AMBench", "waiting for media")
        withTimeout(90000L) { state.engine.awaitMedia() }
        Log.i("AMBench", "media ready")''')
p=Path("tools/perf_bench.py")
rep(p,'DEVICE_DIR = f"/sdcard/Android/data/{PKG}/files"', '''DEVICE_DIR = f"/data/user/0/{PKG}/files"

def stage(local, name):
    with open(local, "rb") as src:
        subprocess.run(ADB + ["shell","-T","run-as",PKG,"sh","-c",f"'cat > files/{name}'"],stdin=src,check=True,timeout=90)
    n = adb("shell", "run-as", PKG, "stat", "-c", "%s", "files/"+name).strip()
    if int(n) != Path(local).stat().st_size:
        raise ValueError(f"invalid app-owned fixture {name}")''')
rep(p,'''        if name not in adb("shell", "ls", DEVICE_DIR):
            adb("push", work / name, f"{DEVICE_DIR}/{name}")''','''        stage(work / name, name)''')
rep(p,'    adb("push", xml, f"{DEVICE_DIR}/perfbench.xml")','    stage(xml, "perfbench.xml")')
rep(p,'        if time.time() > deadline:', '''        if not adb("shell", "pidof", PKG).strip() or "cannot read" in adb("logcat","-d","-s","AMTest:E"):
            sys.exit("benchmark launch failed")
        if time.time() > deadline:''')
rep(p,'    deadline = time.time() + 1350 + 5 * seconds','''    time.sleep(5)
    deadline = time.time() + 1350 + 5 * seconds''')
rep(p,'''    for r in results:
        print(f"{label:''','''    for r in results:
        print(json.dumps(r))
        print(f"{label:''')
print("xoMotion Android revision applied")
