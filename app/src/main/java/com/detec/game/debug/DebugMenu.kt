package com.detec.game.debug

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.detec.game.BuildConfig
import com.detec.game.story.StoryDebug
import com.detec.game.ui.Noir
import com.detec.game.ui.Noir.dpi
import com.detec.game.ui.NoirWindow
import com.detec.game.update.Updater
import kotlin.math.roundToInt

/** The in-game debug window: variables, gameplay toggles and the updater. */
object DebugMenu {
    fun show(a: Activity) {
        val win = NoirWindow(a, "Debug", "Casefile · build ${BuildConfig.VERSION_CODE} (v${BuildConfig.VERSION_NAME})", Noir.CYAN)
        val body = win.body

        // ---------- variables, grouped ----------
        val vars = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
        fun buildVars() {
            vars.removeAllViews()
            for ((group, list) in DebugVars.vars.groupBy { it.group }) {
                if (group == "Updates") continue
                vars.addView(Noir.section(a, group))
                val card = Noir.card(a)
                for (v in list) card.addView(when (v) {
                    is DebugVars.BoolVar -> Noir.toggle(a, v.label, v.value) { v.value = it }
                    is DebugVars.FloatVar -> {
                        val steps = ((v.max - v.min) / v.step).roundToInt()
                        val decimals = if (v.step >= 1f) 0 else 2
                        Noir.slider(a, v.label, steps, ((v.value - v.min) / v.step).roundToInt(),
                            { p -> "%.${decimals}f".format(v.min + p * v.step) }) { p -> v.value = v.min + p * v.step }
                    }
                })
                vars.addView(card)
            }
        }
        buildVars()
        body.addView(vars)

        // ---------- actions ----------
        body.addView(Noir.section(a, "Actions"))
        body.addView(Noir.card(a).apply {
            addView(Noir.button(a, "Light a cigarette", Noir.CYAN) {
                DebugVars.smokeRequest = true
                win.close()
            }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        })

        body.addView(Noir.card(a).apply {
            addView(Noir.button(a, "Room cameras", Noir.CYAN) { RoomCameraWindow.show(a) },
                LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        })

        // ---------- the case ----------
        StoryDebug.ui?.let { ui ->
            body.addView(Noir.section(a, "Case"))
            body.addView(Noir.card(a).apply {
                val lp = { LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = a.dpi(8) } }
                addView(Noir.button(a, "Restart this case", Noir.PINK) { win.close(); ui.debugRestart() }, lp())
                addView(Noir.button(a, "Give every clue except the final photo", Noir.CYAN) { win.close(); ui.debugGrant(false) }, lp())
                addView(Noir.button(a, "Give every clue and open the final call", Noir.CYAN) { win.close(); ui.debugGrant(true) }, lp())
                addView(Noir.button(a, "Wipe all case progress", Noir.MUTED) { win.close(); ui.debugWipe() }, lp())
            })
        }

        // ---------- updates ----------
        body.addView(Noir.section(a, "Updates"))
        val upd = Noir.card(a)
        upd.addView(Noir.toggle(a, DebugVars.autoUpdateCheck.label, DebugVars.autoUpdateCheck.value) { DebugVars.autoUpdateCheck.value = it })
        val status = Noir.text(a, "Installed: build ${BuildConfig.VERSION_CODE}", 14f, Noir.MUTED).apply {
            setPadding(0, a.dpi(6), 0, a.dpi(8))
        }
        upd.addView(status)
        // one button: check GitHub, and if there's a newer build, download and install it straight away
        upd.addView(Noir.button(a, "Check for updates", Noir.CYAN) {
            status.text = "Checking GitHub…"
            Updater.check(a) { r ->
                when (r) {
                    is Updater.Result.UpToDate -> status.text = "You're up to date. Newest release is build ${r.latest}."
                    is Updater.Result.Error -> status.text = r.message
                    is Updater.Result.Available -> {
                        status.text = "Build ${r.release.buildNumber} found. Downloading…"
                        startInstall(a, r.release, status)
                    }
                }
            }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        val token = Noir.input(a, "GitHub token (optional, only for a private repo)", password = true).apply {
            setText(Updater.token(a))
        }
        upd.addView(token, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = a.dpi(10)
        })
        body.addView(upd)

        // ---------- device ----------
        body.addView(Noir.section(a, "Device"))
        body.addView(Noir.card(a).apply {
            addView(TextView(a).apply {
                textSize = 13f; setTextColor(Noir.MUTED)
                text = "${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\n" +
                    "Screen ${a.resources.displayMetrics.widthPixels}×${a.resources.displayMetrics.heightPixels}"
            })
        })

        win.addFooterButton(Noir.button(a, "Reset all", Noir.MUTED) { DebugVars.resetAll(); buildVars() })
        win.addFooterButton(Noir.button(a, "Done", Noir.CYAN, filled = true) { win.close() })
        win.onClose = { Updater.setToken(a, token.text.toString()) }
        win.show()
    }

    private fun startInstall(a: Activity, r: Updater.Release, status: TextView) {
        if (!a.packageManager.canRequestPackageInstalls()) {
            Toast.makeText(a, "Allow Casefile to install apps, then press Check for updates again.", Toast.LENGTH_LONG).show()
            a.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${a.packageName}")))
            return
        }
        Updater.downloadAndInstall(a, r) { status.text = it }
    }

    /** Quiet check on launch: only speaks up when there is something new. */
    fun autoCheck(a: Activity) {
        if (!DebugVars.autoUpdateCheck.value) return
        Updater.check(a) { r ->
            if (r is Updater.Result.Available && !a.isFinishing)
                Toast.makeText(a, "Update available: build ${r.release.buildNumber}. Open Debug and press Check for updates.",
                    Toast.LENGTH_LONG).show()
        }
    }
}
