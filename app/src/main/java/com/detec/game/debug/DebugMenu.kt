package com.detec.game.debug

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.text.InputType
import android.widget.EditText
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import com.detec.game.BuildConfig
import com.detec.game.button
import com.detec.game.dp
import com.detec.game.hbox
import com.detec.game.header
import com.detec.game.label
import com.detec.game.update.Updater
import com.detec.game.vbox
import com.detec.game.weighted
import kotlin.math.roundToInt

/** The in-game debug menu: variables, gameplay test toggles and the updater. */
object DebugMenu {
    fun show(a: Activity) {
        val root = a.vbox()
        val dialog = AlertDialog.Builder(a)
            .setTitle("Debug menu  ·  v${BuildConfig.VERSION_NAME}")
            .setView(ScrollView(a).apply { addView(root) })
            .setPositiveButton("Close", null)
            .create()

        // ---------- Variables, grouped ----------
        val varRows = a.vbox(0)
        fun buildVars() {
            varRows.removeAllViews()
            for ((group, vars) in DebugVars.vars.groupBy { it.group }) {
                varRows.addView(a.header(group))
                for (v in vars) varRows.addView(when (v) {
                    is DebugVars.BoolVar -> Switch(a).apply {
                        text = v.label; isChecked = v.value; textSize = 15f
                        setPadding(0, a.dp(6), 0, a.dp(6))
                        setOnCheckedChangeListener { _, c -> v.value = c }
                    }
                    is DebugVars.FloatVar -> a.vbox(0).apply {
                        val title = a.label("")
                        fun refresh() { title.text = "${v.label}: ${"%.2f".format(v.value)}" }
                        refresh()
                        val steps = ((v.max - v.min) / v.step).roundToInt()
                        addView(title)
                        addView(SeekBar(a).apply {
                            max = steps
                            progress = ((v.value - v.min) / v.step).roundToInt()
                            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                                override fun onProgressChanged(s: SeekBar, p: Int, fromUser: Boolean) {
                                    if (fromUser) { v.value = v.min + p * v.step; refresh() }
                                }
                                override fun onStartTrackingTouch(s: SeekBar) {}
                                override fun onStopTrackingTouch(s: SeekBar) {}
                            })
                        })
                    }
                })
            }
        }
        buildVars()
        root.addView(varRows)
        root.addView(a.button("Reset all variables to defaults") { DebugVars.resetAll(); buildVars() })

        // ---------- Updates ----------
        root.addView(a.header("Check for updates"))
        root.addView(a.label("Installed: build ${BuildConfig.VERSION_CODE} (v${BuildConfig.VERSION_NAME})", 14f))
        val tokenField = EditText(a).apply {
            hint = "GitHub token (needed while the repo is private)"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            setText(Updater.token(a)); textSize = 14f
        }
        root.addView(tokenField)
        val status = a.label("", 14f).apply { setPadding(0, a.dp(4), 0, a.dp(4)) }
        val installBtn = a.button("Download and install") {}.apply { isEnabled = false }
        val row = a.hbox()
        row.addView(a.button("Check for updates") {
            Updater.setToken(a, tokenField.text.toString())
            status.text = "Checking GitHub…"
            installBtn.isEnabled = false
            Updater.check(a) { r ->
                when (r) {
                    is Updater.Result.UpToDate -> status.text = "Up to date. Newest release is build ${r.latest}."
                    is Updater.Result.Error -> status.text = r.message
                    is Updater.Result.Available -> {
                        status.text = "Build ${r.release.buildNumber} is available.\n${r.release.notes.take(400)}"
                        installBtn.isEnabled = true
                        installBtn.setOnClickListener { startInstall(a, r.release, status) }
                    }
                }
            }
        }, weighted())
        row.addView(installBtn, weighted())
        root.addView(row)
        root.addView(status)

        // ---------- Info ----------
        root.addView(a.header("Device"))
        root.addView(TextView(a).apply {
            textSize = 13f
            text = "${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\n" +
                "Screen ${a.resources.displayMetrics.widthPixels}×${a.resources.displayMetrics.heightPixels}"
        })

        dialog.show()
    }

    private fun startInstall(a: Activity, r: Updater.Release, status: TextView) {
        if (!a.packageManager.canRequestPackageInstalls()) {
            Toast.makeText(a, "Allow Detec to install apps, then press Download again.", Toast.LENGTH_LONG).show()
            a.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${a.packageName}")))
            return
        }
        Updater.downloadAndInstall(a, r) { status.text = it }
    }

    /** Quiet check on launch: only speaks up when there is something new. */
    fun autoCheck(a: Activity) {
        if (!DebugVars.autoUpdateCheck.value || Updater.token(a).isEmpty()) return
        Updater.check(a) { r ->
            if (r is Updater.Result.Available && !a.isFinishing)
                Toast.makeText(a, "Update available: build ${r.release.buildNumber}. Open the debug menu to install.",
                    Toast.LENGTH_LONG).show()
        }
    }
}
