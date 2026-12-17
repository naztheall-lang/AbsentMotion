"""Record delayed UI heartbeats without asking ART to suspend a blocked thread."""
from xo_pixels import shared, android, ui, cpp, tests, rep, section, Path, new, debug
p = android / 'library/StallWatch.kt'
rep(p, '    fun start(context: Context) {', r'''    // A thread blocked in a native driver may be unable to service an ART
    // suspension request. Never request its stack while checking the heartbeat.
    internal fun inspect(out: File, target: Handler, intervalMs: Long): Boolean {
        val sent = android.os.SystemClock.uptimeMillis()
        val answered = AtomicBoolean(false)
        if (!target.post { answered.set(true) }) return false
        Thread.sleep(intervalMs)
        if (answered.get()) return true
        val elapsed = android.os.SystemClock.uptimeMillis() - sent
        runCatching {
            out.parentFile?.mkdirs()
            val runtime = Runtime.getRuntime()
            val used = (runtime.totalMemory() - runtime.freeMemory()) / 1048576L
            out.writeText("${System.currentTimeMillis()}\nUI heartbeat delayed by at least ${elapsed} ms. Managed heap ${used} MiB.\n")
        }
        while (!answered.get()) {
            if (!target.looper.thread.isAlive) return false
            Thread.sleep(minOf(intervalMs, 250L))
        }
        return true
    }

    @Synchronized
    fun start(context: Context) {''')
section(p,'            while (true) {','        }, "am-stall-watch"', '''            try {
                while (inspect(out, main, STUCK_MS)) Unit
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
            }
''')
assert 'stackTrace' not in p.read_text()
p=debug / 'TestHooks.kt'
rep(p,'        keepShared(activity, intent)\n        intent.getStringExtra("failengine")',r'''        keepShared(activity, intent)
        if (intent.getBooleanExtra("stallProbe", false)) {
            val report = java.io.File(activity.cacheDir, "watch-probe.txt")
            Thread({
                val worker = android.os.HandlerThread("watch-probe-target").apply { start() }
                val release = java.util.concurrent.CountDownLatch(1)
                try {
                    val target = android.os.Handler(worker.looper)
                    report.delete()
                    val startTime = System.currentTimeMillis()
                    check(target.post { release.await(8, java.util.concurrent.TimeUnit.SECONDS) })
                    val delayed = java.util.concurrent.FutureTask<Boolean> {
                        app.absentmotion.library.StallWatch.inspect(report, target, 100L)
                    }
                    Thread(delayed, "watch-probe-check").start()
                    val deadline = android.os.SystemClock.uptimeMillis() + 6000L
                    while ((!report.exists() || report.length() == 0L) && android.os.SystemClock.uptimeMillis() < deadline) Thread.sleep(20L)
                    check(report.length() > 0L && !delayed.isDone)
                    release.countDown()
                    check(delayed.get(3, java.util.concurrent.TimeUnit.SECONDS))
                    val lines = report.readLines()
                    check(lines.first().toLong() >= startTime && lines[1].contains("UI heartbeat delayed"))
                    report.delete()
                    check(app.absentmotion.library.StallWatch.inspect(report, target, 500L))
                    check(!report.exists())
                    Log.i("AMTest", "watch probe passed")
                } finally {
                    release.countDown()
                    worker.quitSafely()
                    report.delete()
                }
            }, "watch-probe").start()
        }
        intent.getStringExtra("failengine")''')
