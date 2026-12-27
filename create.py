import os
import subprocess

REPO_URL = "https://github.com/serg6788d-svg/otklpril.git"

files = {
    ".github/workflows/build.yml": """name: Build Android APK

on:
  push:
    branches: [ "main" ]
  pull_request:
    branches: [ "main" ]
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-latest

    steps:
    - name: Checkout code
      uses: actions/checkout@v4

    - name: Set up JDK 17
      uses: actions/setup-java@v4
      with:
        distribution: 'temurin'
        java-version: '17'

    - name: Setup Gradle
      uses: gradle/actions/setup-gradle@v4

    - name: Generate wrapper if missing & build APK
      run: |
        if [ ! -f gradle/wrapper/gradle-wrapper.jar ]; then
          gradle wrapper --gradle-version 8.6 --distribution-type bin
        fi
        chmod +x gradlew
        ./gradlew assembleDebug --stacktrace

    - name: Upload APK
      uses: actions/upload-artifact@v4
      with:
        name: app-stopper-debug
        path: app/build/outputs/apk/debug/app-debug.apk
""",

    "settings.gradle": """pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.PREFER_SETTINGS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "AppStopper"
include ':app'
""",

    "build.gradle": """buildscript {
    ext.kotlin_version = '1.9.23'
    repositories {
        google()
        mavenCentral()
    }
    dependencies {
        classpath 'com.android.tools.build:gradle:8.3.2'
        classpath "org.jetbrains.kotlin:kotlin-gradle-plugin:$kotlin_version"
    }
}

task clean(type: Delete) {
    delete rootProject.buildDir
}
""",

    "gradle.properties": """org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
android.nonTransitiveRClass=true
""",

    "gradle/wrapper/gradle-wrapper.properties": """distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\\://services.gradle.org/distributions/gradle-8.6-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipPath=wrapper/dists
""",

    "app/build.gradle": """plugins {
    id 'com.android.application'
    id 'kotlin-android'
}

android {
    namespace 'com.sysservice.appstopper'
    compileSdk 34

    defaultConfig {
        applicationId "com.sysservice.appstopper"
        minSdk 24
        targetSdk 34
        versionCode 3
        versionName "1.3.6"
    }

    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = '17'
    }
}

dependencies {
    implementation 'androidx.core:core-ktx:1.12.0'
    implementation 'androidx.appcompat:appcompat:1.6.1'
    implementation 'com.google.android.material:material:1.11.0'
    implementation 'androidx.recyclerview:recyclerview:1.3.2'
}
""",

    "app/src/main/AndroidManifest.xml": """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission
        android:name="android.permission.QUERY_ALL_PACKAGES"
        tools:ignore="QueryAllPackagesPermission" />

    <application
        android:allowBackup="true"
        android:icon="@android:drawable/ic_menu_close_clear_cancel"
        android:label="App Stopper"
        android:supportsRtl="true"
        android:theme="@style/Theme.AppCompat.Light.DarkActionBar">

        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:configChanges="orientation|screenSize|keyboardHidden">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <service
            android:name=".AppStopAccessibilityService"
            android:exported="false"
            android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE">
            <intent-filter>
                <action android:name="android.accessibilityservice.AccessibilityService" />
            </intent-filter>
            <meta-data
                android:name="android.accessibilityservice"
                android:resource="@xml/accessibility_service_config" />
        </service>

    </application>
</manifest>
""",

    "app/src/main/res/xml/accessibility_service_config.xml": """<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:accessibilityFlags="flagDefault|flagRetrieveInteractiveWindows|flagReportViewIds"
    android:canPerformGestures="true"
    android:canRetrieveWindowContent="true"
    android:notificationTimeout="400" />
""",

    "app/src/main/res/layout/activity_main.xml": """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/tvStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Отметь приложения для остановки"
        android:textSize="15sp"
        android:textStyle="bold"
        android:layout_marginBottom="10dp" />

    <Button
        android:id="@+id/btnAccessibility"
        android:layout_width="match_parent"
        android:layout_height="48dp"
        android:text="1. Специальные возможности"
        android:layout_marginBottom="8dp" />

    <Button
        android:id="@+id/btnStopSelected"
        android:layout_width="match_parent"
        android:layout_height="48dp"
        android:text="2. Остановить отмеченные"
        android:backgroundTint="#C62828"
        android:textColor="#FFFFFF"
        android:layout_marginBottom="8dp" />

    <Button
        android:id="@+id/btnRetrySkipped"
        android:layout_width="match_parent"
        android:layout_height="44dp"
        android:text="3. Повторить пропущенные (0)"
        android:enabled="false"
        android:layout_marginBottom="10dp" />

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:gravity="center_vertical"
        android:layout_marginBottom="8dp">

        <EditText
            android:id="@+id/etSearch"
            android:layout_width="0dp"
            android:layout_height="46dp"
            android:layout_weight="1"
            android:hint="Поиск по названию или пакету..."
            android:inputType="text"
            android:singleLine="true"
            android:paddingHorizontal="12dp" />

        <Button
            android:id="@+id/btnClearSearch"
            android:layout_width="wrap_content"
            android:layout_height="46dp"
            android:layout_marginStart="6dp"
            android:text="Сброс" />
    </LinearLayout>

    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/rvApps"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />

</LinearLayout>
""",

    "app/src/main/java/com/sysservice/appstopper/StopQueue.kt": """package com.sysservice.appstopper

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
""",

    "app/src/main/java/com/sysservice/appstopper/AppStopAccessibilityService.kt": """package com.sysservice.appstopper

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
""",

    "app/src/main/java/com/sysservice/appstopper/MainActivity.kt": """package com.sysservice.appstopper

import android.content.Intent
import android.content.pm.ApplicationInfo
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.text.Editable
import android.text.TextWatcher
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView

data class AppItem(
    val label: String,
    val packageName: String,
    var selected: Boolean
)

class MainActivity : AppCompatActivity() {

    private val prefsName = "selected_apps_prefs"
    private val keyPackages = "packages"

    private val uiHandler = Handler(Looper.getMainLooper())
    private lateinit var tvStatus: TextView
    private lateinit var btnRetrySkipped: Button

    private var allApps: List<AppItem> = emptyList()
    private lateinit var adapter: AppAdapter

    private val keepAwakePoll = object : Runnable {
        override fun run() {
            if (isFinishing || isDestroyed) return
            applyKeepScreenOn(StopQueue.running)
            updateStatusText()
            if (StopQueue.running) {
                uiHandler.postDelayed(this, 700)
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        StopQueue.loadFromPrefs(this)

        tvStatus = findViewById(R.id.tvStatus)
        val btnAccessibility = findViewById<Button>(R.id.btnAccessibility)
        val btnStopSelected = findViewById<Button>(R.id.btnStopSelected)
        btnRetrySkipped = findViewById(R.id.btnRetrySkipped)
        val etSearch = findViewById<EditText>(R.id.etSearch)
        val btnClearSearch = findViewById<Button>(R.id.btnClearSearch)
        val rvApps = findViewById<RecyclerView>(R.id.rvApps)

        val prefs = getSharedPreferences(prefsName, MODE_PRIVATE)
        val savedSet = prefs.getStringSet(keyPackages, emptySet())?.toMutableSet() ?: mutableSetOf()

        adapter = AppAdapter(mutableListOf()) { item, checked ->
            item.selected = checked
            val updated = allApps.filter { it.selected }.map { it.packageName }.toSet()
            prefs.edit().putStringSet(keyPackages, updated).apply()
            updateStatusText()
        }

        rvApps.layoutManager = LinearLayoutManager(this)
        rvApps.adapter = adapter

        updateStatusText()
        loadApps(savedSet)

        etSearch.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                applyFilter(s?.toString().orEmpty())
            }
            override fun afterTextChanged(s: Editable?) = Unit
        })

        btnClearSearch.setOnClickListener {
            etSearch.text.clear()
        }

        btnAccessibility.setOnClickListener {
            try {
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            } catch (_: Throwable) {
                Toast.makeText(this, "Не удалось открыть настройки", Toast.LENGTH_SHORT).show()
            }
        }

        btnStopSelected.setOnClickListener {
            val selected = allApps.filter { it.selected }.map { it.packageName }
            prefs.edit().putStringSet(keyPackages, selected.toSet()).apply()

            if (selected.isEmpty()) {
                Toast.makeText(this, "Ничего не отмечено", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            launchQueue(selected, resetSkipped = true)
        }

        btnRetrySkipped.setOnClickListener {
            val skipped = StopQueue.getSkippedPackages(this)
            if (skipped.isEmpty()) {
                Toast.makeText(this, "Пропущенных нет", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }
            launchQueue(skipped, resetSkipped = false)
        }
    }

    private fun loadApps(savedSet: Set<String>) {
        val pm = packageManager
        allApps = try {
            pm.getInstalledApplications(0)
                .filter {
                    (it.flags and ApplicationInfo.FLAG_SYSTEM) == 0 &&
                        it.packageName != packageName
                }
                .map {
                    val label = try {
                        it.loadLabel(pm).toString()
                    } catch (_: Throwable) {
                        it.packageName
                    }
                    AppItem(
                        label = label,
                        packageName = it.packageName,
                        selected = savedSet.contains(it.packageName)
                    )
                }
                .sortedBy { it.label.lowercase() }
        } catch (_: Throwable) {
            emptyList()
        }
        adapter.updateItems(allApps)
        updateStatusText()
    }

    private fun launchQueue(packages: List<String>, resetSkipped: Boolean) {
        applyKeepScreenOn(true)
        uiHandler.removeCallbacks(keepAwakePoll)
        uiHandler.postDelayed(keepAwakePoll, 700)

        val service = AppStopAccessibilityService.instance
        if (service != null) {
            try {
                service.startQueueFromApp(packages, resetSkipped)
                return
            } catch (_: Throwable) {
            }
        }

        Toast.makeText(
            this,
            "Служба не активна — включи App Stopper в спецвозможностях",
            Toast.LENGTH_LONG
        ).show()
        try {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        } catch (_: Throwable) {
        }
    }

    private fun applyKeepScreenOn(keep: Boolean) {
        if (isFinishing || isDestroyed) return
        try {
            if (keep) {
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            } else {
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            }
        } catch (_: Throwable) {
        }
    }

    override fun onResume() {
        super.onResume()
        StopQueue.loadFromPrefs(this)
        updateStatusText()
        applyKeepScreenOn(StopQueue.running)
        uiHandler.removeCallbacks(keepAwakePoll)
        if (StopQueue.running) {
            uiHandler.postDelayed(keepAwakePoll, 700)
        }
    }

    override fun onPause() {
        uiHandler.removeCallbacks(keepAwakePoll)
        super.onPause()
        if (StopQueue.running) {
            applyKeepScreenOn(true)
        }
    }

    private fun applyFilter(query: String) {
        val q = query.trim().lowercase()
        val filtered = if (q.isEmpty()) {
            allApps
        } else {
            allApps.filter {
                it.label.lowercase().contains(q) || it.packageName.lowercase().contains(q)
            }
        }
        adapter.updateItems(filtered)
    }

    private fun updateStatusText() {
        val selectedCount = allApps.count { it.selected }
        val skippedCount = StopQueue.getSkippedPackages(this).size
        val base = "Найдено: ${allApps.size} | Отмечено: $selectedCount"
        tvStatus.text = if (StopQueue.lastStatus.isNotEmpty()) {
            base + "\\n" + StopQueue.lastStatus
        } else {
            base
        }
        btnRetrySkipped.text = "3. Повторить пропущенные ($skippedCount)"
        btnRetrySkipped.isEnabled = skippedCount > 0 && !StopQueue.running
    }

    private class AppAdapter(
        private val items: MutableList<AppItem>,
        private val onToggle: (AppItem, Boolean) -> Unit
    ) : RecyclerView.Adapter<AppAdapter.VH>() {

        class VH(val checkBox: CheckBox) : RecyclerView.ViewHolder(checkBox)

        fun updateItems(newItems: List<AppItem>) {
            items.clear()
            items.addAll(newItems)
            notifyDataSetChanged()
        }

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH {
            val cb = CheckBox(parent.context).apply {
                layoutParams = ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                )
            }
            return VH(cb)
        }

        override fun getItemCount(): Int = items.size

        override fun onBindViewHolder(holder: VH, position: Int) {
            val item = items[position]
            holder.checkBox.setOnCheckedChangeListener(null)
            holder.checkBox.text = "${item.label} (${item.packageName})"
            holder.checkBox.isChecked = item.selected
            holder.checkBox.setOnCheckedChangeListener { _, isChecked ->
                onToggle(item, isChecked)
            }
        }
    }
}
""",
}

for filepath, content in files.items():
    dirname = os.path.dirname(filepath)
    if dirname:
        os.makedirs(dirname, exist_ok=True)
    with open(filepath, "w", encoding="utf-8", newline="\n") as f:
        f.write(content.lstrip("\n"))
    print(f"Создан/обновлен: {filepath}")

def run_git(args):
    res = subprocess.run(["git"] + args, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"git {' '.join(args)} -> {res.stderr.strip()}")
    return res.returncode == 0

if not os.path.isdir(".git"):
    run_git(["init", "-b", "main"])

remotes = subprocess.run(["git", "remote"], capture_output=True, text=True).stdout.splitlines()
if "origin" in remotes:
    run_git(["remote", "set-url", "origin", REPO_URL])
else:
    run_git(["remote", "add", "origin", REPO_URL])

run_git(["add", "."])
subprocess.run(
    ["git", "commit", "-m", "Throttle accessibility events, recycle nodes, and space launches in v1.3.6"],
    check=False,
)
print("Готово. Осталось выполнить: git push -u origin main --force")
