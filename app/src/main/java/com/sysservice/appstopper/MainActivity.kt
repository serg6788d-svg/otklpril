package com.sysservice.appstopper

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
            base + "\n" + StopQueue.lastStatus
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
