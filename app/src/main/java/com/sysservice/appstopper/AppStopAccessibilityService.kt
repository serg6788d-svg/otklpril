package com.sysservice.appstopper

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Path
import android.graphics.Rect
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class AppStopAccessibilityService : AccessibilityService() {

    private val handler = Handler(Looper.getMainLooper())
    private var busy = false
    private var launchSettling = false
    private var pollCount = 0
    private var confirmPollCount = 0
    private var packageRetries = 0
    private var pollRunnable: Runnable? = null

    @Volatile private var serviceAlive = true
    @Volatile private var lastEventTickMs = 0L
    private val EVENT_TICK_MIN_GAP = 350L

    private val forceStopLabels = listOf(
        "Остановить", "Принудительная остановка", "Принудительно остановить",
        "Завершить", "Force stop", "Stop"
    )
    private val confirmLabels = listOf(
        "ОК", "OK", "Остановить", "Принудительно остановить", "Force stop", "Остановить приложение"
    )

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        serviceAlive = true
        resetState()
        StopQueue.loadFromPrefs(this)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (!serviceAlive) return
        instance = this
        if (!StopQueue.running || StopQueue.activePackage == null || busy || launchSettling) return
        val now = SystemClock.uptimeMillis()
        if (now - lastEventTickMs < EVENT_TICK_MIN_GAP) return
        lastEventTickMs = now
        safeTick()
    }

    fun startQueueFromApp(packages: List<String>, resetSkipped: Boolean = true) {
        if (!serviceAlive) return
        resetState()
        StopQueue.start(this, packages, resetSkipped = resetSkipped, verifyPasses = 1)
        openNextApp()
    }

    private fun resetState() {
        stopPolling()
        try {
            handler.removeCallbacksAndMessages(null)
        } catch (_: Throwable) {
        }
        busy = false
        launchSettling = false
        pollCount = 0
        confirmPollCount = 0
        packageRetries = 0
    }

    private fun safeTick() {
        if (!serviceAlive || busy) return
        try {
            tick()
        } catch (_: Throwable) {
            busy = false
            retryOrSkip("сбой окна", recheck = false)
        }
    }

    private fun tick() {
        if (!serviceAlive || busy) return
        if (!StopQueue.running || StopQueue.activePackage == null || launchSettling) return
        val root = activeRoot() ?: return
        try {
            when (StopQueue.step) {
                StopQueue.Step.WAITING_FORCE_STOP -> {
                    val btn = findClickableByTextOrDesc(root, forceStopLabels)
                    if (btn == null) {
                        pollCount += 1
                        if (pollCount == 5) {
                            scrollDownOnce(root)
                        }
                        if (pollCount >= 18) {
                            retryOrSkip("кнопка не найдена", recheck = true)
                        }
                        return
                    }
                    try {
                        if (!btn.isEnabled) {
                            pollCount += 1
                            if (pollCount >= 4) {
                                stopPolling()
                                StopQueue.markStopped(this)
                                scheduleNext(450)
                            }
                            return
                        }
                        busy = true
                        stopPolling()
                        val clicked = clickNodeOrGesture(btn)
                        if (!clicked) {
                            busy = false
                            retryOrSkip("клик не прошёл", recheck = true)
                            return
                        }
                        StopQueue.step = StopQueue.Step.WAITING_CONFIRM
                        confirmPollCount = 0
                        busy = false
                        startPolling(500)
                    } finally {
                        recycle(btn)
                    }
                }

                StopQueue.Step.WAITING_CONFIRM -> {
                    val confirmBtn = findClickableByTextOrDesc(root, confirmLabels)
                        ?: root.findAccessibilityNodeInfosByViewId("android:id/button1").firstOrNull()
                    if (confirmBtn == null) {
                        confirmPollCount += 1
                        if (confirmPollCount >= 12) {
                            retryOrSkip("нет диалога", recheck = true)
                        }
                        return
                    }
                    try {
                        if (!confirmBtn.isEnabled) {
                            confirmPollCount += 1
                            if (confirmPollCount >= 12) {
                                retryOrSkip("нет диалога", recheck = true)
                            }
                            return
                        }
                        busy = true
                        stopPolling()
                        clickNodeOrGesture(confirmBtn)
                        StopQueue.markStopped(this)
                        scheduleNext(1100)
                    } finally {
                        recycle(confirmBtn)
                    }
                }

                StopQueue.Step.IDLE -> Unit
            }
        } finally {
            recycle(root)
        }
    }

    private fun activeRoot(): AccessibilityNodeInfo? {
        return try {
            rootInActiveWindow
        } catch (_: Throwable) {
            null
        } ?: try {
            windows?.firstOrNull { it.isActive }?.root
        } catch (_: Throwable) {
            null
        }
    }

    private fun recycle(node: AccessibilityNodeInfo?) {
        if (node == null) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) return
        try {
            node.recycle()
        } catch (_: Throwable) {
        }
    }

    private fun clickNodeOrGesture(node: AccessibilityNodeInfo): Boolean {
        val ok = try {
            node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
        } catch (_: Throwable) {
            false
        }
        if (ok) return true

        val rect = Rect()
        try {
            node.getBoundsInScreen(rect)
        } catch (_: Throwable) {
            return false
        }
        if (rect.width() <= 0 || rect.height() <= 0) return false

        val x = rect.exactCenterX()
        val y = rect.exactCenterY()
        if (x <= 0f || y <= 0f) return false

        return try {
            val path = Path().apply { moveTo(x, y) }
            val gesture = GestureDescription.Builder()
                .addStroke(GestureDescription.StrokeDescription(path, 0, 60))
                .build()
            dispatchGesture(gesture, null, null)
        } catch (_: Throwable) {
            false
        }
    }

    private fun scrollDownOnce(root: AccessibilityNodeInfo) {
        try {
            root.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD)
        } catch (_: Throwable) {
        }
    }

    private fun retryOrSkip(reason: String, recheck: Boolean) {
        if (!serviceAlive) return
        stopPolling()
        val currentPkg = StopQueue.activePackage
        if (currentPkg != null && packageRetries < 1) {
            packageRetries += 1
            pollCount = 0
            confirmPollCount = 0
            StopQueue.step = StopQueue.Step.WAITING_FORCE_STOP
            launchPackageScreen(currentPkg)
            return
        }
        StopQueue.markSkipped(this, reason, recheck = recheck)
        scheduleNext(600)
    }

    private fun startPolling(intervalMs: Long) {
        stopPolling()
        val r = object : Runnable {
            override fun run() {
                if (!serviceAlive) return
                if (!StopQueue.running || StopQueue.activePackage == null) return
                safeTick()
                if (serviceAlive && StopQueue.running && StopQueue.activePackage != null && pollRunnable === this) {
                    handler.postDelayed(this, intervalMs)
                }
            }
        }
        pollRunnable = r
        handler.postDelayed(r, intervalMs)
    }

    private fun stopPolling() {
        try {
            pollRunnable?.let { handler.removeCallbacks(it) }
        } catch (_: Throwable) {
        }
        pollRunnable = null
    }

    private fun scheduleNext(delayMs: Long) {
        if (!serviceAlive) return
        busy = true
        stopPolling()
        handler.postDelayed({
            if (!serviceAlive) return@postDelayed
            busy = false
            openNextApp()
        }, delayMs)
    }

    private fun openNextApp() {
        if (!serviceAlive) return
        val nextPkg = StopQueue.next(this)
        if (nextPkg == null) {
            stopPolling()
            handler.postDelayed({
                if (!serviceAlive) return@postDelayed
                try {
                    performGlobalAction(GLOBAL_ACTION_HOME)
                } catch (_: Throwable) {
                }
            }, 400)
            return
        }
        packageRetries = 0
        launchPackageScreen(nextPkg)
    }

    private fun launchPackageScreen(pkg: String) {
        if (!serviceAlive) return
        pollCount = 0
        confirmPollCount = 0
        busy = false
        launchSettling = true
        val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
            data = Uri.parse("package:$pkg")
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        }
        try {
            startActivity(intent)
        } catch (_: Throwable) {
            launchSettling = false
            StopQueue.markSkipped(this, "ошибка открытия", recheck = false)
            scheduleNext(450)
            return
        }
        handler.postDelayed({
            if (!serviceAlive) return@postDelayed
            launchSettling = false
            safeTick()
            startPolling(550)
        }, 650)
    }

    private fun findClickableByTextOrDesc(
        root: AccessibilityNodeInfo,
        labels: List<String>
    ): AccessibilityNodeInfo? {
        for (label in labels) {
            val nodes = try {
                root.findAccessibilityNodeInfosByText(label)
            } catch (_: Throwable) {
                emptyList()
            }
            var matched: AccessibilityNodeInfo? = null
            try {
                for (node in nodes) {
                    if (matched == null) {
                        val clickable = try {
                            ascendToClickable(node)
                        } catch (_: Throwable) {
                            null
                        }
                        if (clickable != null) matched = clickable
                    }
                }
            } finally {
                for (node in nodes) {
                    if (node !== matched) recycle(node)
                }
            }
            if (matched != null) return matched
        }
        return try {
            findByContentDescRecursive(root, labels, depth = 0)
        } catch (_: Throwable) {
            null
        }
    }

    private fun findByContentDescRecursive(
        node: AccessibilityNodeInfo,
        labels: List<String>,
        depth: Int
    ): AccessibilityNodeInfo? {
        if (depth > 6) return null
        try {
            val desc = node.contentDescription?.toString()?.trim().orEmpty()
            if (desc.isNotEmpty() && labels.any {
                    desc.equals(it, ignoreCase = true) || desc.contains(it, ignoreCase = true)
                }
            ) {
                val clickable = ascendToClickable(node)
                if (clickable != null) return clickable
            }
        } catch (_: Throwable) {
            return null
        }

        val count = try {
            node.childCount
        } catch (_: Throwable) {
            return null
        }
        val limit = if (count > 60) 60 else count
        for (i in 0 until limit) {
            val child = try {
                node.getChild(i)
            } catch (_: Throwable) {
                null
            } ?: continue
            val found = findByContentDescRecursive(child, labels, depth + 1)
            if (found != null) {
                if (found !== child) recycle(child)
                return found
            }
            recycle(child)
        }
        return null
    }

    private fun ascendToClickable(node: AccessibilityNodeInfo?): AccessibilityNodeInfo? {
        var cur = node
        var hops = 0
        while (cur != null && hops < 6) {
            val clickable = try {
                cur.isClickable
            } catch (_: Throwable) {
                false
            }
            if (clickable) return cur
            val parent = try {
                cur.parent
            } catch (_: Throwable) {
                null
            }
            if (cur !== node) recycle(cur)
            cur = parent
            hops += 1
        }
        if (cur != null && cur !== node) recycle(cur)
        return null
    }

    override fun onInterrupt() {
        resetState()
    }

    override fun onDestroy() {
        serviceAlive = false
        resetState()
        if (instance === this) instance = null
        super.onDestroy()
    }

    companion object {
        @Volatile
        var instance: AppStopAccessibilityService? = null
    }
}
