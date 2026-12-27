package com.sysservice.appstopper

import android.content.Context
import java.util.ArrayDeque

object StopQueue {
    private const val PREFS_NAME = "stop_queue_state"
    private const val KEY_REMAINING = "remaining"
    private const val KEY_SKIPPED = "skipped"

    private val queue = ArrayDeque<String>()
    private val skippedPackages = LinkedHashSet<String>()
    private val needVerifyPackages = LinkedHashSet<String>()

    @Volatile var activePackage: String? = null
    @Volatile var step: Step = Step.IDLE
    @Volatile var running: Boolean = false

    var passNumber: Int = 1
    var verifyPassesLeft: Int = 1
    var totalCount: Int = 0
    var processedCount: Int = 0
    var stoppedCount: Int = 0
    var skippedCount: Int = 0
    @Volatile var lastStatus: String = ""

    enum class Step {
        IDLE,
        WAITING_FORCE_STOP,
        WAITING_CONFIRM
    }

    @Synchronized
    fun start(
        context: Context,
        packages: List<String>,
        resetSkipped: Boolean = true,
        verifyPasses: Int = 1
    ) {
        queue.clear()
        queue.addAll(packages.filter { it.isNotBlank() })
        needVerifyPackages.clear()
        if (resetSkipped) {
            skippedPackages.clear()
        }
        activePackage = null
        step = Step.IDLE
        running = queue.isNotEmpty()
        passNumber = 1
        verifyPassesLeft = verifyPasses
        totalCount = queue.size
        processedCount = 0
        stoppedCount = 0
        skippedCount = 0
        lastStatus = if (running) "Проход $passNumber: запуск ($totalCount)" else ""
        persist(context)
    }

    @Synchronized
    fun next(context: Context): String? {
        activePackage = queue.pollFirst()
        if (activePackage != null) {
            step = Step.WAITING_FORCE_STOP
            running = true
            persist(context)
            return activePackage
        }

        if (verifyPassesLeft > 0 && needVerifyPackages.isNotEmpty()) {
            val nextPass = needVerifyPackages.toList()
            needVerifyPackages.clear()
            queue.addAll(nextPass)
            passNumber += 1
            verifyPassesLeft -= 1
            totalCount = nextPass.size
            processedCount = 0
            stoppedCount = 0
            skippedCount = 0
            lastStatus = "Проверка (проход $passNumber): ${nextPass.size}"
            activePackage = queue.pollFirst()
            if (activePackage != null) {
                step = Step.WAITING_FORCE_STOP
                running = true
                persist(context)
                return activePackage
            }
        }

        step = Step.IDLE
        running = false
        activePackage = null
        lastStatus = "Готово (проходов $passNumber): остановлено $stoppedCount, осталось $skippedCount"
        persist(context)
        return null
    }

    @Synchronized
    fun markStopped(context: Context) {
        activePackage?.let {
            skippedPackages.remove(it)
            needVerifyPackages.remove(it)
        }
        processedCount += 1
        stoppedCount += 1
        lastStatus = "П$passNumber Остановлено ($processedCount/$totalCount): ${activePackage ?: ""}"
        persist(context)
    }

    @Synchronized
    fun markSkipped(context: Context, reason: String, recheck: Boolean = true) {
        activePackage?.let {
            skippedPackages.add(it)
            if (recheck) {
                needVerifyPackages.add(it)
            }
        }
        processedCount += 1
        skippedCount += 1
        lastStatus = "П$passNumber Пропущено ($processedCount/$totalCount, $reason): ${activePackage ?: ""}"
        persist(context)
    }

    @Synchronized
    fun getSkippedPackages(context: Context): List<String> {
        if (skippedPackages.isEmpty()) {
            loadFromPrefs(context)
        }
        return skippedPackages.toList()
    }

    @Synchronized
    fun loadFromPrefs(context: Context) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val savedSkipped = prefs.getString(KEY_SKIPPED, "").orEmpty()
        skippedPackages.clear()
        if (savedSkipped.isNotBlank()) {
            savedSkipped.split(',').map { it.trim() }.filter { it.isNotBlank() }.forEach { skippedPackages.add(it) }
        }
    }

    private fun persist(context: Context) {
        val remaining = buildList {
            activePackage?.let { add(it) }
            addAll(queue)
        }.joinToString(",")
        try {
            context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_REMAINING, remaining)
                .putString(KEY_SKIPPED, skippedPackages.joinToString(","))
                .apply()
        } catch (_: Throwable) {
        }
    }

    @Synchronized
    fun clear(context: Context) {
        queue.clear()
        needVerifyPackages.clear()
        activePackage = null
        step = Step.IDLE
        running = false
        persist(context)
    }
}
