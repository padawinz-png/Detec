package com.detec.game.debug

import android.content.Context
import android.content.SharedPreferences

/**
 * Tweakable variables shown in the debug menu and saved between launches.
 * Add a new variable by declaring it below; the menu picks it up on its own.
 * Read it in game code with e.g. `DebugVars.timeScale.value`.
 */
object DebugVars {
    sealed class Var(val key: String, val label: String, val group: String)

    class BoolVar(key: String, label: String, group: String, val default: Boolean) :
        Var(key, label, group) {
        var value: Boolean = default
            set(v) { field = v; prefs?.edit()?.putBoolean(key, v)?.apply() }
    }

    class FloatVar(
        key: String, label: String, group: String,
        val default: Float, val min: Float, val max: Float, val step: Float,
    ) : Var(key, label, group) {
        var value: Float = default
            set(v) { field = v.coerceIn(min, max); prefs?.edit()?.putFloat(key, field)?.apply() }
    }

    private var prefs: SharedPreferences? = null
    private val all = mutableListOf<Var>()

    private fun bool(key: String, label: String, group: String, default: Boolean) =
        BoolVar(key, label, group, default).also { all += it }

    private fun float(key: String, label: String, group: String, default: Float, min: Float, max: Float, step: Float) =
        FloatVar(key, label, group, default, min, max, step).also { all += it }

    // ---- Display ----
    val showFps = bool("show_fps", "Show FPS", "Display", true)
    val showTouches = bool("show_touches", "Show touch points", "Display", false)

    // ---- Gameplay ----
    val timeScale = float("time_scale", "Time scale", "Gameplay", 1f, 0.1f, 4f, 0.1f)
    val testBox = bool("test_box", "Test: bouncing box (checks game loop and time scale)", "Gameplay", false)
    val testBoxSpeed = float("test_box_speed", "Test box speed (px/s)", "Gameplay", 300f, 50f, 1500f, 50f)

    // ---- Updates ----
    val autoUpdateCheck = bool("auto_update_check", "Check for updates on launch", "Updates", true)

    val vars: List<Var> get() = all

    fun init(context: Context) {
        val p = context.getSharedPreferences("debug_vars", Context.MODE_PRIVATE)
        prefs = null // don't write back while loading
        for (v in all) when (v) {
            is BoolVar -> v.value = p.getBoolean(v.key, v.default)
            is FloatVar -> v.value = p.getFloat(v.key, v.default)
        }
        prefs = p
    }

    fun resetAll() {
        for (v in all) when (v) {
            is BoolVar -> v.value = v.default
            is FloatVar -> v.value = v.default
        }
    }
}
