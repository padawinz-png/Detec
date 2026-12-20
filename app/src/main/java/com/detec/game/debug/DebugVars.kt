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
    val vignette = bool("vignette", "Vignette (dark edges)", "Display", true)
    val parallax = bool("parallax", "Parallax skyline", "Display", true)
    val zoom = float("zoom", "Camera zoom", "Display", 1f, 0.5f, 2f, 0.05f)

    /** Swaps the whole street for the industrial one; the debug menu restarts the game when it changes. */
    val industrialStreet = bool("industrial_street", "Industrial street (restarts the game)", "Display", false)

    // ---- Weather ----
    val rain = float("rain", "Rain amount", "Weather", 1f, 0f, 3f, 0.1f)
    val rainAngle = float("rain_angle", "Rain slant", "Weather", 0.25f, -1f, 1f, 0.05f)
    val steam = bool("steam", "Steam from manholes", "Weather", true)
    val neonFlicker = bool("neon_flicker", "Flickering neon", "Weather", true)

    // ---- Gameplay ----
    val timeScale = float("time_scale", "Time scale", "Gameplay", 1f, 0.1f, 4f, 0.1f)
    val walkSpeed = float("walk_speed", "Detective walk speed (px/s)", "Gameplay", 40f, 10f, 160f, 5f)
    val officeSize = float("office_size", "Detective size in the office", "Gameplay", 2.75f, 1.5f, 4f, 0.05f)
    val smokeChance = float("smoke_chance", "Chance to light up while idle (%/s)", "Gameplay", 3f, 0f, 50f, 1f)

    /** Set from the Debug menu; the game lights a cigarette the next time he's standing still outside. */
    @Volatile var smokeRequest = false
    /** Set by the room camera window: the game jumps straight into this room. */
    @Volatile var roomRequest: String? = null

    // ---- Traffic ----
    val carsPerMin = float("cars_per_min", "Cars per minute", "Traffic", 5f, 0f, 40f, 1f)
    val busEvery = float("bus_every", "Bus comes every (s)", "Traffic", 45f, 10f, 180f, 5f)
    val pedsPerMin = float("peds_per_min", "Pedestrians per minute", "Traffic", 12f, 0f, 80f, 1f)
    val carSpeed = float("car_speed", "Car speed (px/s)", "Traffic", 100f, 30f, 300f, 10f)
    val showDoors = bool("show_doors", "Show door tap areas", "Gameplay", false)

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

    /** Camera zoom per room (1.0 = as before, lower = further away). */
    private val roomZooms = HashMap<String, Float>()
    const val ROOM_ZOOM_MIN = 0.4f
    const val ROOM_ZOOM_MAX = 1.5f
    fun roomZoom(id: String): Float = roomZooms[id] ?: prefs?.getFloat("room_zoom_$id", 1f)?.also { roomZooms[id] = it } ?: 1f
    fun setRoomZoom(id: String, v: Float) {
        val z = v.coerceIn(ROOM_ZOOM_MIN, ROOM_ZOOM_MAX)
        roomZooms[id] = z
        prefs?.edit()?.putFloat("room_zoom_$id", z)?.apply()
    }

    /** true = the room sits in the middle of the screen, false = it stays at the bottom. */
    fun roomCentered(id: String): Boolean = prefs?.getBoolean("room_center_$id", false) ?: false
    fun setRoomCentered(id: String, v: Boolean) { prefs?.edit()?.putBoolean("room_center_$id", v)?.apply() }

    fun resetAll() {
        for (id in roomZooms.keys.toList()) setRoomZoom(id, 1f)
        prefs?.edit()?.let { e -> for (k in prefs!!.all.keys) if (k.startsWith("room_center_")) e.remove(k); e.apply() }
        for (v in all) when (v) {
            is BoolVar -> v.value = v.default
            is FloatVar -> v.value = v.default
        }
    }
}
