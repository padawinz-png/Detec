package com.detec.game

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LightingColorFilter
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RadialGradient
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import com.detec.game.debug.DebugVars
import com.detec.game.story.CaseEngine
import com.detec.game.story.Hotspot
import com.detec.game.story.StakeoutDef
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.random.Random

/**
 * The street. Everything is drawn at "game pixel" resolution (600 px tall) into a small
 * bitmap, then blown up to the screen without smoothing so it stays crisp pixel art.
 * Bottom up: road, sidewalk, buildings, sky.
 *
 * Tap the sidewalk to walk there. Tap a door to walk to it and go inside; tap again to come out.
 * The first door on the street is the detective's office: a side-on room you can walk around in,
 * with its own door on the far left that takes you back out.
 */
class GameView(context: Context, private val district: String = "") : SurfaceView(context), SurfaceHolder.Callback {
    @Volatile private var running = false
    private var thread: Thread? = null

    // ---------- assets ----------
    private fun load(name: String): Bitmap = context.assets.open(name).use {
        BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply {
            inScaled = false; inPreferredConfig = Bitmap.Config.ARGB_8888
        })!!
    }

    /** The street's art lives in assets/ (the neon street) or assets/<district>/ (e.g. "industrial"). */
    private fun streetAsset(name: String) = if (district.isEmpty()) name else "$district/$name"
    private val hasBus = district.isEmpty()
    private val streetId = if (district.isEmpty()) "street" else district
    private val near = load(streetAsset("near.png"))
    private val front = load(streetAsset("front.png"))
    private val far = load(streetAsset("far.png"))
    private val sheet = load("detective.png")
    private val pedSheet = load("pedestrians.png")
    private val carBmp = load("car.png")
    private val busBmp = load("bus.png")
    private val scene = JSONObject(context.assets.open(streetAsset("scene.json")).bufferedReader().readText())
    private val worldW = scene.getInt("world_w")
    private val worldH = scene.getInt("height")
    private val feetY = scene.getInt("feet_y")
    private val walkTop = scene.getInt("walk_top")
    private val curbTop = scene.getInt("curb_top")
    private val spriteW = scene.getInt("sprite_w")
    private val spriteH = scene.getInt("sprite_h")
    private val backFrame = scene.getInt("back_frame")
    private val smokeFrame = scene.optInt("smoke_frame", -1)
    private val smokeTips = scene.optJSONArray("smoke_tips")

    // ---------- the cigarette ----------
    private enum class Smoke { NONE, REACH, LIGHT, HOLD, PUFF }
    private var smoke = Smoke.NONE
    private var smokeT = 0f
    private var smokeLen = 0f
    private var drags = 0
    private var idleT = 0f
    private var wispT = 0f
    private class Butt(var x: Float, var y: Float, var vx: Float, var vy: Float, val floor: Float, var age: Float = 0f)
    private val butts = ArrayList<Butt>()
    private class Wisp(var x: Float, var y: Float, var vx: Float, var vy: Float, var life: Float, val max: Float)
    private val wisps = ArrayList<Wisp>()
    private val pedW = scene.getInt("ped_w")
    private val pedH = scene.getInt("ped_h")
    private val pedLooks = scene.getInt("ped_looks")
    private val carBottom = scene.getInt("car_bottom_y")
    private val manholeY = scene.getInt("manhole_y")
    private val manholes = scene.getJSONArray("manholes").let { a -> IntArray(a.length()) { a.getInt(it) } }
    private val signs = scene.getJSONArray("signs").let { a ->
        List(a.length()) { i -> a.getJSONArray(i).let { Rect(it.getInt(0), it.getInt(1), it.getInt(0) + it.getInt(2), it.getInt(1) + it.getInt(3)) } }
    }
    private class Door(val rect: Rect, val light: Int)
    private val doors = scene.getJSONArray("doors").let { a ->
        List(a.length()) { i ->
            val d = a.getJSONObject(i)
            val col = d.getJSONArray("color")
            val lit = d.getBoolean("lit")
            Door(Rect(d.getInt("x"), d.getInt("y"), d.getInt("x") + d.getInt("w"), d.getInt("y") + d.getInt("h")),
                if (lit) Color.rgb(col.getInt(0), col.getInt(1), col.getInt(2)) else Color.rgb(255, 190, 120))
        }
    }
    private val signOffUntil = FloatArray(signs.size)

    // ---------- bus stop (later: fast travel) ----------
    private val stop = scene.getJSONObject("bus_stop")
    private val stopX0 = stop.getInt("x0").toFloat()
    private val stopX1 = stop.getInt("x1").toFloat()
    private val stopSignX = stop.getInt("sign_x").toFloat()
    private val stopSignY = stop.getInt("sign_y").toFloat()
    private val busW = scene.getInt("bus_w")
    private val busH = scene.getInt("bus_h")
    private val busFrontDoor = scene.getInt("bus_front_door")
    private val busRearDoor = scene.getInt("bus_rear_door")
    private enum class BusState { ARRIVING, STOPPED, LEAVING }
    private class Bus(var x: Float, var v: Float, var state: BusState, var t: Float = 0f, var dropped: Boolean = false)
    private var bus: Bus? = null
    private var busTimer = 8f
    /** Where the bus parks: it runs left in the kerb lane, front door at the left end of the shelter. */
    private val busStopX get() = stopX0 + 8 - busFrontDoor
    private var toast: String? = null
    private var toastUntil = 0f

    // ---------- rooms behind the doors (the office, and whatever the case needs) ----------
    /** A side-on room: one wide strip, a walk line, and the door he came in by. Built from assets/rooms/<id>.json. */
    private class Room(val id: String, val bmp: Bitmap, val meta: JSONObject) {
        val w = meta.getInt("width")
        val feet = meta.getInt("feet_y")
        val min = meta.getInt("walk_min").toFloat()
        val max = meta.getInt("walk_max").toFloat()
        val door = meta.getJSONObject("door").let { Rect(it.getInt("x"), it.getInt("y"), it.getInt("x") + it.getInt("w"), it.getInt("y") + it.getInt("h")) }
        val doorFloor = meta.getInt("door_floor_y")
        val hall = meta.getJSONArray("hall_light").let { Color.rgb(it.getInt(0), it.getInt(1), it.getInt(2)) }
        val exitTo: String? = meta.optString("exit_to").ifEmpty { null }
        val rain = meta.optBoolean("rain", false)
        val name = meta.optString("name", id)
        val links: Map<String, Int> = meta.optJSONObject("links")?.let { l -> l.keys().asSequence().associateWith { l.getInt(it) } } ?: emptyMap()
    }
    private val rooms = HashMap<String, Room>()
    private fun roomOrNull(id: String): Room? = rooms[id] ?: try {
        val dir = if (id == "office") "" else "rooms/"
        val meta = JSONObject(context.assets.open("$dir$id.json").bufferedReader().readText())
        Room(id, load("$dir$id.png"), meta).also { rooms[id] = it }
    } catch (e: java.io.IOException) { null }
    private var room: Room = roomOrNull("office")!!
    private val officeW get() = room.w
    private val officeFeet get() = room.feet
    private val officeMin get() = room.min
    private val officeMax get() = room.max
    private val officeScale get() = DebugVars.officeSize.value     // ~1.9 m with his hat, next to a 2 m door
    private val officeDoor get() = room.door
    private val officeDoorFloor get() = room.doorFloor
    private val hallLight get() = room.hall
    private val npcBmp = load("npcs.png")
    private val npcMeta = JSONObject(context.assets.open("npcs.json").bufferedReader().readText())
    private val npcW = npcMeta.getInt("sprite_w")
    private val npcH = npcMeta.getInt("sprite_h")
    private val OFFICE_DOOR = scene.optInt("office_door", 0)    // the stairwell door of the first building
    private var offX = 0f
    private val main = Handler(Looper.getMainLooper())
    private var offTarget = 0f
    private val ARRIVE_TIME = 1.5f
    private val LEAVE_TIME = 1.5f
    private class Mote(var x: Float, var y: Float, var vx: Float, var vy: Float, var phase: Float)
    private val motes = ArrayList<Mote>()
    private var streetFade = 0f                   // black fading off after leaving the office

    // ---------- low-res frame buffer ----------
    private var buf: Bitmap? = null
    private var bc: Canvas? = null
    private var viewW = 270
    private var viewH = 600
    private var lastZoom = -1f
    private var lastCentered = false
    private var lastScreen = 0L
    private val pixelPaint = Paint().apply { isFilterBitmap = false; isAntiAlias = false; isDither = false }
    private val spritePaint = Paint().apply { isFilterBitmap = false }
    private val solid = Paint().apply { isAntiAlias = false }
    private val outline = Paint().apply { style = Paint.Style.STROKE; strokeWidth = 1f; isAntiAlias = false }
    private val glow = Paint().apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.ADD) }
    private val vignettePaint = Paint()
    private val hud = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.GREEN; typeface = Typeface.MONOSPACE }
    private val caption = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(255, 226, 244); typeface = Typeface.create(Typeface.SERIF, Typeface.BOLD)
        textAlign = Paint.Align.CENTER
    }
    private val touchPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(140, 80, 200, 255) }

    // ---------- detective ----------
    private var time = 0f
    private var camX = 0f
    private var detX = 120f
    private var targetX = 120f
    private var facingRight = true
    private var walkDist = 0f
    private var moving = false

    /** Going in and out of doors. */
    private enum class DoorState {
        NONE, WALKING, OPENING, ENTERING, CLOSING, INSIDE, OPENING_OUT, EXITING, CLOSING_OUT,
        OFFICE_ARRIVE, OFFICE, OFFICE_WALK, OFFICE_LEAVE, ROOM_SWITCH, STAKEOUT,
    }
    private val inOffice get() = doorState == DoorState.OFFICE_ARRIVE || doorState == DoorState.OFFICE ||
        doorState == DoorState.OFFICE_WALK || doorState == DoorState.OFFICE_LEAVE || doorState == DoorState.ROOM_SWITCH
    private var doorState = DoorState.NONE

    // ---------- the story (set by the activity) ----------
    @Volatile var story: CaseEngine? = null
    /** True while a dialogue or window is open: the street waits and ignores touches. */
    @Volatile var uiBusy = false
    var onHotspot: ((Hotspot) -> Unit)? = null
    var onLocation: ((String) -> Unit)? = null
    private var pendingHs: Hotspot? = null
    /** "street", or the id of the room he is in. */
    val location: String get() = if (inOffice) room.id else streetId
    private var switchTo: String? = null
    private var switchFrom = ""
    private var switchSwapped = false
    private var switchDone: (() -> Unit)? = null
    private val SWITCH_TIME = 0.9f
    private var doorT = 0f
    private var activeDoor = -1
    private val OPEN_TIME = 0.45f
    private val STEP_TIME = 1.2f

    // ---------- traffic ----------
    private class Car(var x: Float, val lane: Int, val speed: Float)
    private class Ped(var x: Float, val feet: Float, var dir: Int, val speed: Float, val look: Int, var dist: Float = 0f,
                      var waitX: Float = Float.NaN, var waiting: Boolean = false, var boarding: Boolean = false)
    private val cars = ArrayList<Car>()
    private val peds = ArrayList<Ped>()

    // ---------- weather ----------
    private class Drop(var x: Float, var y: Float, var len: Int, var speed: Float, var groundY: Float, var a: Float)
    private class Puff(var x: Float, var y: Float, var r: Float, var life: Float, var age: Float = 0f)
    private val drops = ArrayList<Drop>()
    private val splashes = ArrayList<FloatArray>()     // x, y, age
    private val puffs = ArrayList<Puff>()
    private val rnd = Random(7)

    private val touches = HashMap<Int, Pair<Float, Float>>()
    @Volatile private var pendingTap: FloatArray? = null
    @Volatile private var dragX = Float.NaN
    private var fps = 0f
    @Volatile private var screenScale = 1f
    private var camYv = 0f

    init { holder.addCallback(this) }

    override fun surfaceCreated(h: SurfaceHolder) {
        running = true
        thread = Thread(::loop, "game-loop").also { it.start() }
    }

    override fun surfaceChanged(h: SurfaceHolder, f: Int, w: Int, ht: Int) { lastZoom = -1f }

    override fun surfaceDestroyed(h: SurfaceHolder) {
        running = false
        thread?.join(500)
    }

    private fun loop() {
        var last = System.nanoTime()
        while (running) {
            val now = System.nanoTime()
            val realDt = (now - last) / 1e9f
            last = now
            fps = fps * 0.9f + (1f / realDt.coerceAtLeast(1e-4f)) * 0.1f
            val c = holder.lockCanvas() ?: continue
            try {
                ensureBuffer(c.width, c.height)
                handleInput()
                update(realDt.coerceAtMost(0.1f) * DebugVars.timeScale.value)
                render(c)
            } finally { holder.unlockCanvasAndPost(c) }
        }
    }

    private fun ensureBuffer(sw: Int, sh: Int) {
        val z = if (inOffice) DebugVars.roomZoom(room.id) else DebugVars.zoom.value
        val key = sw.toLong() shl 32 or sh.toLong()
        val ctr = inOffice && DebugVars.roomCentered(room.id)
        if (z == lastZoom && key == lastScreen && ctr == lastCentered && buf != null) return
        lastCentered = ctr; lastZoom = z; lastScreen = key
        viewH = (worldH / z).roundToInt()
        viewW = max(1, (sw.toFloat() * viewH / sh).roundToInt())
        screenScale = sw.toFloat() / viewW
        camYv = if (ctr) (worldH - viewH) / 2f else (worldH - viewH).toFloat()
        buf?.recycle()
        buf = Bitmap.createBitmap(viewW, viewH, Bitmap.Config.ARGB_8888).also { bc = Canvas(it) }
        vignettePaint.shader = RadialGradient(viewW / 2f, viewH * 0.55f, max(viewW, viewH) * 0.75f,
            intArrayOf(Color.TRANSPARENT, Color.TRANSPARENT, Color.argb(200, 0, 0, 0)),
            floatArrayOf(0f, 0.55f, 1f), Shader.TileMode.CLAMP)
        drops.clear()
    }

    // ---------------------------------------------------------------- input
    private fun doorAt(wx: Float, wy: Float): Int {
        for ((i, d) in doors.withIndex()) {
            val r = d.rect
            if (wx >= r.left - 6 && wx <= r.right + 6 && wy >= r.top - 8 && wy <= walkTop + 16) return i
        }
        return -1
    }

    private fun hotspotAt(wx: Float, wy: Float): Hotspot? =
        story?.hotspots(location)?.firstOrNull { wx >= it.x - 4 && wx <= it.x + it.w + 4 && wy >= it.y - 4 && wy <= it.y + it.h + 4 }

    private fun fireHotspot() {
        val h = pendingHs ?: return
        pendingHs = null
        uiBusy = true
        main.post { onHotspot?.invoke(h) ?: run { uiBusy = false } }
    }

    private fun handleInput() {
        if (uiBusy) { pendingTap = null; return }
        val tap = pendingTap
        if (tap != null) {
            pendingTap = null
            val wx = camX + tap[0] / screenScale
            val wy = camYv + tap[1] / screenScale
            when (doorState) {
                DoorState.NONE, DoorState.WALKING -> {
                    if (hasBus && abs(wx - stopSignX) < 14 && wy > stopSignY - 30 && wy < curbTop) {
                        toast = "Bus stop. Fast travel is coming."; toastUntil = time + 2.5f
                    }
                    pendingHs = null
                    val hs = hotspotAt(wx, wy)
                    val d = if (hs == null) doorAt(wx, wy) else -1
                    if (hs != null) {
                        doorState = DoorState.NONE
                        targetX = hs.walkX.toFloat().coerceIn(12f, worldW - 12f)
                        pendingHs = hs
                    } else if (d >= 0) {
                        activeDoor = d
                        targetX = doors[d].rect.exactCenterX()
                        doorState = DoorState.WALKING
                    } else {
                        doorState = DoorState.NONE
                        targetX = wx.coerceIn(12f, worldW - 12f)
                    }
                }
                DoorState.INSIDE -> { doorState = DoorState.OPENING_OUT; doorT = 0f }
                DoorState.OFFICE, DoorState.OFFICE_WALK -> {
                    val r = officeDoor
                    pendingHs = null
                    val hs = hotspotAt(wx, wy)
                    if (hs != null) {
                        doorState = DoorState.OFFICE
                        offTarget = hs.walkX.toFloat().coerceIn(officeMin, officeMax)
                        pendingHs = hs
                    } else if (wx >= r.left - 10 && wx <= r.right + 10 && wy >= r.top - 8 && wy <= officeFeet + 24) {
                        offTarget = r.exactCenterX().coerceIn(officeMin, officeMax)
                        doorState = DoorState.OFFICE_WALK
                    } else {
                        doorState = DoorState.OFFICE
                        offTarget = wx.coerceIn(officeMin, officeMax)
                    }
                }
                else -> Unit
            }
        }
        val dx = dragX
        // Steering with a held finger: a dead zone around him (wider while he stands still) so a finger
        // resting near him, or the camera drifting under it, can't make him twitch left-right.
        if (!dx.isNaN()) pendingHs = null
        if (!dx.isNaN() && doorState == DoorState.NONE) {
            val fx = (camX + dx / screenScale).coerceIn(12f, worldW - 12f)
            targetX = if (abs(fx - detX) > (if (moving) 4f else 14f)) fx else detX
        }
        if (!dx.isNaN() && doorState == DoorState.OFFICE) {
            val fx = (camX + dx / screenScale).coerceIn(officeMin, officeMax)
            offTarget = if (abs(fx - offX) > (if (moving) 4f else 14f) * officeScale / 2f) fx else offX
        }
    }

    // ---------------------------------------------------------------- update
    private fun update(dt: Float) {
        time += dt
        DebugVars.roomRequest?.let { id ->
            DebugVars.roomRequest = null
            roomOrNull(id)?.let { to ->
                room = to
                offX = to.door.exactCenterX(); offTarget = offX
                camX = (offX - viewW / 2f).coerceIn(0f, max(0f, (officeW - viewW).toFloat()))
                facingRight = true; moving = false
                doorState = DoorState.OFFICE; doorT = 0f
                onLocation?.let { cb -> main.post { cb(to.id) } }
            }
        }
        updateDetective(dt)
        updateSmoke(dt)
        if (inOffice) {
            val want = (offX - viewW / 2f).coerceIn(0f, max(0f, (officeW - viewW).toFloat()))
            camX += (want - camX) * min(1f, dt * 4f)
            updateMotes(dt)
            if (room.rain) updateWeather(dt)
            return
        }
        val want = if (doorState == DoorState.STAKEOUT && doors.size > 1) (doors[1].rect.exactCenterX() - viewW / 2f).coerceIn(0f, max(0f, (worldW - viewW).toFloat()))
                   else (detX - viewW / 2f).coerceIn(0f, max(0f, (worldW - viewW).toFloat()))
        camX += (want - camX) * min(1f, dt * 4f)
        streetFade = max(0f, streetFade - dt / 0.35f)
        updateTraffic(dt)
        updateWeather(dt)
        if (DebugVars.neonFlicker.value) for (i in signs.indices) {
            if (time > signOffUntil[i] && rnd.nextFloat() < dt * 0.15f) signOffUntil[i] = time + 0.04f + rnd.nextFloat() * 0.25f
        }
    }

    private fun updateDetective(dt: Float) {
        when (doorState) {
            DoorState.NONE, DoorState.WALKING -> {
                val dx = targetX - detX
                moving = abs(dx) > 1.5f
                if (moving) {
                    val step = min(abs(dx), DebugVars.walkSpeed.value * dt)
                    detX += step * Math.signum(dx)
                    walkDist += step
                    if (abs(dx) > 3f) facingRight = dx > 0
                } else if (doorState == DoorState.WALKING) {
                    detX = targetX
                    doorState = DoorState.OPENING; doorT = 0f
                } else if (pendingHs != null) fireHotspot()
                detX = detX.coerceIn(12f, worldW - 12f)
            }
            DoorState.INSIDE -> Unit
            DoorState.OFFICE, DoorState.OFFICE_WALK -> {
                val dx = offTarget - offX
                moving = abs(dx) > 2f
                if (moving) {
                    val step = min(abs(dx), DebugVars.walkSpeed.value * officeScale * dt)
                    offX += step * Math.signum(dx)
                    walkDist += step / officeScale
                    if (abs(dx) > 3f) facingRight = dx > 0
                } else if (doorState == DoorState.OFFICE_WALK) {
                    offX = offTarget
                    val back = room.exitTo
                    if (back != null) startSwitch(back, null) else { doorState = DoorState.OFFICE_LEAVE; doorT = 0f }
                } else if (pendingHs != null) fireHotspot()
            }
            DoorState.ROOM_SWITCH -> {
                moving = false
                doorT += dt
                if (!switchSwapped && doorT >= SWITCH_TIME / 2) {
                    switchSwapped = true
                    val to = roomOrNull(switchTo!!)!!
                    val x = to.links[switchFrom]?.toFloat() ?: to.door.exactCenterX()
                    room = to
                    offX = x; offTarget = x
                    camX = (offX - viewW / 2f).coerceIn(0f, max(0f, (officeW - viewW).toFloat()))
                    onLocation?.let { cb -> main.post { cb(to.id) } }
                }
                if (doorT >= SWITCH_TIME) {
                    doorState = DoorState.OFFICE; doorT = 0f
                    switchDone?.let { cb -> main.post(cb) }; switchDone = null
                }
            }
            DoorState.STAKEOUT -> { moving = false; updateStakeout(dt) }
            DoorState.OFFICE_ARRIVE, DoorState.OFFICE_LEAVE -> {
                moving = false
                doorT += dt
                if (doorState == DoorState.OFFICE_ARRIVE && doorT >= ARRIVE_TIME) {
                    doorState = DoorState.OFFICE; doorT = 0f
                } else if (doorState == DoorState.OFFICE_LEAVE && doorT >= LEAVE_TIME) {
                    // back on the street, stepping out of the first door
                    doorState = DoorState.OPENING_OUT; doorT = 0f
                    onLocation?.let { cb -> main.post { cb("street") } }
                    streetFade = 1f
                    camX = (detX - viewW / 2f).coerceIn(0f, max(0f, (worldW - viewW).toFloat()))
                }
            }
            else -> {
                moving = false
                doorT += dt
                val len = if (doorState == DoorState.ENTERING || doorState == DoorState.EXITING) STEP_TIME else OPEN_TIME
                if (doorT >= len) {
                    doorT = 0f
                    doorState = when (doorState) {
                        DoorState.OPENING -> DoorState.ENTERING
                        DoorState.ENTERING -> DoorState.CLOSING
                        DoorState.CLOSING -> roomIdForDoor(activeDoor)?.let { enterRoom(it) } ?: DoorState.INSIDE
                        DoorState.OPENING_OUT -> DoorState.EXITING
                        DoorState.EXITING -> DoorState.CLOSING_OUT
                        else -> { activeDoor = -1; DoorState.NONE }
                    }
                }
            }
        }
    }

    private fun roomIdForDoor(door: Int): String? =
        if (district.isNotEmpty()) null else if (door == OFFICE_DOOR) "office" else story?.roomForDoor(door)?.takeIf { roomOrNull(it) != null }

    private fun startSwitch(to: String, done: (() -> Unit)?) {
        switchFrom = room.id; switchTo = to; switchSwapped = false; switchDone = done
        doorState = DoorState.ROOM_SWITCH; doorT = 0f
    }

    /** Walks him through to another room (a fade out and in). [done] runs on the main thread when it's over. */
    fun goRoom(id: String, done: () -> Unit) {
        if (room.id == id || roomOrNull(id) == null) { main.post(done); return }
        startSwitch(id, done)
    }

    private fun enterRoom(id: String): DoorState {
        room = roomOrNull(id)!!
        onLocation?.let { cb -> main.post { cb(id) } }
        offX = officeDoor.exactCenterX()
        offTarget = offX
        camX = (offX - viewW / 2f).coerceIn(0f, max(0f, (officeW - viewW).toFloat()))
        facingRight = true
        return DoorState.OFFICE_ARRIVE
    }

    private fun updateMotes(dt: Float) {
        // dust hanging in the neon light from the window
        while (motes.size < 40) motes += Mote(rnd.nextFloat() * officeW, 120f + rnd.nextFloat() * 340f,
            rnd.nextFloat() * 4f - 2f, rnd.nextFloat() * 3f - 1f, rnd.nextFloat() * 6.28f)
        for (m in motes) {
            m.x += (m.vx + sin(time * 0.7f + m.phase) * 2f) * dt
            m.y += (m.vy + sin(time * 0.5f + m.phase * 2f) * 1.5f) * dt
            if (m.y < 100f || m.y > 470f || m.x < 0f || m.x > officeW) { m.x = rnd.nextFloat() * officeW; m.y = 140f + rnd.nextFloat() * 300f }
        }
    }

    /** How far the active door is open, 0..1. */
    private fun doorOpen(): Float = when (doorState) {
        DoorState.OPENING, DoorState.OPENING_OUT -> smooth(doorT / OPEN_TIME)
        DoorState.ENTERING, DoorState.EXITING -> 1f
        DoorState.CLOSING, DoorState.CLOSING_OUT -> 1f - smooth(doorT / OPEN_TIME)
        else -> 0f
    }

    private fun smooth(t: Float) = t.coerceIn(0f, 1f).let { it * it * (3 - 2 * it) }

    private fun updateBus(dt: Float) {
        if (!hasBus) return
        val b = bus
        if (b == null) {
            busTimer -= dt
            if (busTimer <= 0f) {
                busTimer = DebugVars.busEvery.value
                bus = Bus(max(camX + viewW + 40f, busStopX + 260f), DebugVars.carSpeed.value, BusState.ARRIVING)
            }
            return
        }
        when (b.state) {
            BusState.ARRIVING -> {                  // brake smoothly into the stop
                val dist = b.x - busStopX
                b.v = min(DebugVars.carSpeed.value, kotlin.math.sqrt(2f * 70f * max(0f, dist)) + 4f)
                b.x -= b.v * dt
                if (b.x <= busStopX + 0.5f) { b.x = busStopX; b.v = 0f; b.state = BusState.STOPPED; b.t = 0f
                    for (p in peds) if (p.waiting) { p.waiting = false; p.boarding = true }
                }
            }
            BusState.STOPPED -> {
                b.t += dt
                if (!b.dropped && b.t > 1.2f) {     // a few people get off at the back door
                    b.dropped = true
                    repeat(rnd.nextInt(3)) { k ->
                        val dir = if (rnd.nextBoolean()) 1 else -1
                        peds += Ped(b.x + busRearDoor + k * 6f, curbTop - 8f - rnd.nextFloat() * 10f, dir,
                            22f + rnd.nextFloat() * 14f, rnd.nextInt(pedLooks))
                    }
                }
                if (b.t > 6f && peds.none { it.boarding }) { b.state = BusState.LEAVING; b.t = 0f }
                if (b.t > 12f) { peds.removeAll { it.boarding }; b.state = BusState.LEAVING; b.t = 0f }
            }
            BusState.LEAVING -> {
                b.v = min(DebugVars.carSpeed.value, b.v + 60f * dt)
                b.x -= b.v * dt
                if (b.x + busW < camX - 200f) bus = null
            }
        }
    }

    private fun updateTraffic(dt: Float) {
        updateBus(dt)
        // now and then someone heads for the bus stop and waits there
        if (hasBus && rnd.nextFloat() < dt * DebugVars.pedsPerMin.value / 60f * 0.3f && peds.count { it.waiting || !it.waitX.isNaN() } < 4) {
            val dir = if (rnd.nextBoolean()) 1 else -1
            val x = if (dir > 0) camX - 30f else camX + viewW + 30f
            peds += Ped(x, curbTop - 6f - rnd.nextFloat() * 14f, dir, 22f + rnd.nextFloat() * 14f, rnd.nextInt(pedLooks),
                waitX = stopX0 + 6f + rnd.nextFloat() * (stopX1 - stopX0 - 12f))
        }
        // cars: the lane by the kerb (1) drives left, the outer lane (0) drives right; the bus uses the kerb lane
        if (rnd.nextFloat() < dt * DebugVars.carsPerMin.value / 60f && cars.size < 6) {
            val lane = rnd.nextInt(2)
            val sp = DebugVars.carSpeed.value * (0.8f + rnd.nextFloat() * 0.4f)
            val x = if (lane == 0) camX - carBmp.width - 30f - rnd.nextFloat() * 60f else camX + viewW + 30f + rnd.nextFloat() * 60f
            val b = bus
            val blocked = lane == 1 && b != null && x > b.x && x < b.x + busW + carBmp.width + 40
            if (!blocked && cars.none { it.lane == lane && abs(it.x - x) < carBmp.width + 30 }) cars += Car(x, lane, sp)
        }
        val ci = cars.iterator()
        while (ci.hasNext()) {
            val c = ci.next()
            val b = bus
            if (c.lane == 1 && b != null && c.x > b.x && c.x - c.speed * dt < b.x + busW + 14f) {
                c.x = max(c.x - c.speed * dt * 0.2f, b.x + busW + 14f)   // queue behind the bus
                continue
            }
            c.x += if (c.lane == 0) c.speed * dt else -c.speed * dt
            if (c.x < camX - carBmp.width - 200f || c.x > camX + viewW + 200f) ci.remove()
        }
        // pedestrians: walk across the sidewalk at different depths
        if (rnd.nextFloat() < dt * DebugVars.pedsPerMin.value / 60f && peds.size < 14) {
            val dir = if (rnd.nextBoolean()) 1 else -1
            val x = if (dir > 0) camX - 30f - rnd.nextFloat() * 40f else camX + viewW + 30f + rnd.nextFloat() * 40f
            val feet = walkTop + 18f + rnd.nextFloat() * (curbTop - walkTop - 22f)
            peds += Ped(x, feet, dir, 22f + rnd.nextFloat() * 18f, rnd.nextInt(pedLooks))
        }
        val pi = peds.iterator()
        while (pi.hasNext()) {
            val p = pi.next()
            if (p.waiting) continue
            if (!p.waitX.isNaN() && !p.boarding) {
                p.dir = if (p.waitX > p.x) 1 else -1
                if (abs(p.waitX - p.x) < 1.5f) { p.x = p.waitX; p.waitX = Float.NaN; p.waiting = true; continue }
            }
            if (p.boarding) {
                val b = bus
                if (b == null) { p.boarding = false; p.waiting = true; continue }
                val door = b.x + busFrontDoor
                p.dir = if (door > p.x) 1 else -1
                if (abs(door - p.x) < 2f) { pi.remove(); continue }
            }
            val step = p.speed * dt
            p.x += p.dir * step; p.dist += step
            if (p.waitX.isNaN() && !p.boarding &&
                (p.x < camX - 160f || p.x > camX + viewW + 160f || p.x < -60f || p.x > worldW + 60f)) pi.remove()
        }
    }

    private fun updateWeather(dt: Float) {
        val camY = camYv
        val want = (DebugVars.rain.value * 380 * (viewW * viewH) / (270f * 600f)).toInt()
        while (drops.size < want) drops += newDrop(camY, true)
        while (drops.size > want) drops.removeAt(drops.size - 1)
        val slant = DebugVars.rainAngle.value
        for (d in drops) {
            d.y += d.speed * dt
            d.x += d.speed * slant * dt
            if (d.y >= d.groundY) {
                if (d.groundY + camY > walkTop - 2 && rnd.nextFloat() < 0.5f) splashes += floatArrayOf(d.x, d.groundY, 0f)
                val n = newDrop(camY, false); d.x = n.x; d.y = n.y; d.len = n.len; d.speed = n.speed; d.groundY = n.groundY; d.a = n.a
            }
            if (d.x < -10) d.x += viewW + 20 else if (d.x > viewW + 10) d.x -= viewW + 20
        }
        splashes.removeAll { it[2] += dt; it[2] > 0.12f }
        if (DebugVars.steam.value) {
            for (mx in manholes) if (rnd.nextFloat() < dt * 14f)
                puffs += Puff(mx + rnd.nextFloat() * 20f - 10f, manholeY.toFloat(), 2f + rnd.nextFloat() * 2f, 2.5f + rnd.nextFloat() * 2f)
        }
        val it = puffs.iterator()
        while (it.hasNext()) {
            val p = it.next()
            p.age += dt
            p.y -= (16f + p.r) * dt
            p.x += (sin(time * 1.3f + p.y * 0.05f) * 6f + 3f) * dt
            p.r += 3.5f * dt
            if (p.age > p.life) it.remove()
        }
    }

    private fun newDrop(camY: Float, anywhere: Boolean): Drop {
        val ground = if (rnd.nextFloat() < 0.6f) (walkTop - camY) + rnd.nextFloat() * (worldH - walkTop)
                     else rnd.nextFloat() * viewH
        val near = rnd.nextFloat()
        return Drop(
            x = rnd.nextFloat() * (viewW + 20) - 10,
            y = if (anywhere) rnd.nextFloat() * ground else -rnd.nextFloat() * 40f,
            len = 4 + (near * 8).toInt(),
            speed = 260f + near * 260f,
            groundY = ground,
            a = 0.15f + near * 0.35f,
        )
    }

    // ---------------------------------------------------------------- render
    private val src = Rect()
    private val dst = Rect()
    private val tmpF = RectF()

    private fun render(screen: Canvas) {
        val b = buf ?: return
        val c = bc ?: return
        val cx = camX.roundToInt()
        val oy = -camYv
        c.drawColor(Color.rgb(10, 6, 20))
        if (inOffice) {
            renderOffice(c, cx, oy)
            if (room.rain) drawRain(c, b)
            if (DebugVars.vignette.value) c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), vignettePaint)
            dst.set(0, 0, screen.width, screen.height)
            screen.drawBitmap(b, null, dst, pixelPaint)
            drawHud(screen)
            return
        }

        // sky + far skyline (parallax)
        if (DebugVars.parallax.value) {
            val ratio = if (worldW > viewW) ((far.width - viewW).coerceAtLeast(0)).toFloat() / (worldW - viewW) else 0f
            c.drawBitmap(far, -(camX * ratio).roundToInt().toFloat(), oy, pixelPaint)
        } else {
            var x = -(cx % far.width).toFloat()
            while (x < viewW) { c.drawBitmap(far, x, oy, pixelPaint); x += far.width }
        }
        c.drawBitmap(near, -cx.toFloat(), oy, pixelPaint)

        if (DebugVars.neonFlicker.value) {
            solid.color = Color.argb(215, 14, 12, 18)
            for (i in signs.indices) if (time < signOffUntil[i]) {
                val r = signs[i]
                c.drawRect((r.left - cx).toFloat(), r.top + oy, (r.right - cx).toFloat(), r.bottom + oy, solid)
            }
        }

        drawDoors(c, cx, oy)

        for (p in puffs) {
            val k = 1f - p.age / p.life
            solid.color = Color.argb((38 * k * min(1f, p.age * 3f)).toInt(), 225, 200, 235)
            val r = p.r
            c.drawRect((p.x - r - cx).roundToInt().toFloat(), (p.y - r + oy).roundToInt().toFloat(),
                (p.x + r - cx).roundToInt().toFloat(), (p.y + r + oy).roundToInt().toFloat(), solid)
        }

        drawButts(c, cx, oy)
        // people, back to front by where their feet are
        val detFeet = detectiveFeet()
        var detDrawn = doorState == DoorState.STAKEOUT
        val sorted = peds.sortedBy { it.feet }
        for (p in sorted) {
            if (!detDrawn && p.feet > detFeet) { drawDetective(c, cx, oy); detDrawn = true }
            drawPed(c, p, cx, oy)
        }
        if (!detDrawn) drawDetective(c, cx, oy)
        if (doorState == DoorState.STAKEOUT) drawStakeFigure(c, cx, oy)

        drawSmokeFx(c, cx, oy)
        // lamp posts and kerb props stand in front of everyone on the sidewalk
        c.drawBitmap(front, -cx.toFloat(), oy, pixelPaint)
        drawMarkers(c, cx, oy, streetId)

        for (car in cars) if (car.lane == 1) drawCar(c, car, cx, oy)   // kerb lane, then the bus in it,
        bus?.let { drawBus(c, it, cx, oy) }                             // then the outer lane in front
        for (car in cars) if (car.lane == 0) drawCar(c, car, cx, oy)

        drawRain(c, b)
        if (DebugVars.vignette.value) c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), vignettePaint)
        if (streetFade > 0f) {
            solid.color = Color.argb((255 * streetFade).toInt(), 0, 0, 0)
            c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), solid)
        }
        if (doorState == DoorState.STAKEOUT) drawStakeFrame(c)
        if (flashT > 0f) {
            solid.color = Color.argb((255 * min(1f, flashT)).toInt(), 255, 255, 255)
            c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), solid)
        }

        dst.set(0, 0, screen.width, screen.height)
        screen.drawBitmap(b, null, dst, pixelPaint)

        if (toast != null && time < toastUntil) {
            caption.textSize = screen.height / 48f
            caption.setShadowLayer(screen.height / 100f, 0f, 0f, Color.rgb(42, 224, 255))
            screen.drawText(toast!!, screen.width / 2f, screen.height * 0.22f, caption)
            caption.setShadowLayer(0f, 0f, 0f, 0)
        }
        if (doorState == DoorState.INSIDE) {
            caption.textSize = screen.height / 34f
            caption.setShadowLayer(screen.height / 80f, 0f, 0f, Color.rgb(255, 42, 160))
            screen.drawText("Inside.", screen.width / 2f, screen.height * 0.30f, caption)
            caption.textSize = screen.height / 60f
            caption.setShadowLayer(0f, 0f, 0f, 0)
            screen.drawText("Rooms come later. Tap to step back out.", screen.width / 2f, screen.height * 0.30f + screen.height / 28f, caption)
        }
        drawHud(screen)
    }

    private fun drawHud(screen: Canvas) {
        if (DebugVars.showTouches.value) synchronized(touches) {
            for ((x, y) in touches.values) screen.drawCircle(x, y, screen.height / 30f, touchPaint)
        }
        if (DebugVars.showFps.value) {
            hud.textSize = screen.height / 60f
            screen.drawText("FPS %.0f  x%.1f  v%s  x=%d  %s".format(fps, DebugVars.timeScale.value, BuildConfig.VERSION_NAME,
                (if (inOffice) offX else detX).toInt(), doorState.name.lowercase()), 16f, hud.textSize * 2.2f, hud)
        }
    }

    // ---------------------------------------------------------------- the office
    private val officeTint = LightingColorFilter(Color.rgb(222, 200, 228), Color.rgb(10, 0, 12))

    private fun renderOffice(c: Canvas, cx: Int, oy: Float) {
        c.drawBitmap(room.bmp, -cx.toFloat(), oy, pixelPaint)
        // zoomed out past the room's walls: carry the top and bottom edge on, darker
        val rh = room.bmp.height
        if (oy > 0f || oy + rh < viewH) {
            spritePaint.colorFilter = LightingColorFilter(0x555555, 0)
            if (oy > 0f) { src.set(0, 0, room.bmp.width, 1); c.drawBitmap(room.bmp, src, RectF(-cx.toFloat(), 0f, -cx.toFloat() + room.bmp.width, oy), spritePaint) }
            if (oy + rh < viewH) { src.set(0, rh - 1, room.bmp.width, rh); c.drawBitmap(room.bmp, src, RectF(-cx.toFloat(), oy + rh, -cx.toFloat() + room.bmp.width, viewH.toFloat()), spritePaint) }
            spritePaint.colorFilter = null
        }
        val arriving = doorState == DoorState.OFFICE_ARRIVE
        val leaving = doorState == DoorState.OFFICE_LEAVE
        val t = if (arriving) doorT / ARRIVE_TIME else if (leaving) doorT / LEAVE_TIME else 0f
        // the door to the hall: open while he comes or goes
        val open = when {
            arriving -> if (t < 0.7f) 1f else 1f - smooth((t - 0.7f) / 0.25f)
            leaving -> smooth(t / 0.2f)
            else -> 0f
        }
        val r = officeDoor
        val left = (r.left - cx).toFloat()
        if (open > 0f) {
            solid.color = Color.rgb(Color.red(hallLight) * 2 / 3, Color.green(hallLight) * 2 / 3, Color.blue(hallLight) / 2)
            c.drawRect(left, r.top + oy, left + r.width(), r.bottom + oy, solid)
            solid.color = Color.argb(120, 40, 26, 14)            // the hall floor and far wall
            c.drawRect(left, r.bottom + oy - 22, left + r.width(), r.bottom + oy, solid)
            glow.shader = RadialGradient(left + r.width() / 2f, r.bottom + oy + 10f, 90f,
                Color.argb((90 * open).toInt(), Color.red(hallLight), Color.green(hallLight), Color.blue(hallLight)),
                Color.TRANSPARENT, Shader.TileMode.CLAMP)
            c.drawOval(left - 50f, r.bottom + oy - 20f, left + r.width() + 50f, r.bottom + oy + 70f, glow)
            glow.shader = null
            val w = (r.width() * (1f - open * 0.85f)).roundToInt().coerceAtLeast(1)
            src.set(r.left, r.top, r.right, r.bottom)
            dst.set(left.toInt(), (r.top + oy).toInt(), left.toInt() + w, (r.bottom + oy).toInt())
            spritePaint.colorFilter = LightingColorFilter(0x909090, 0)
            c.drawBitmap(room.bmp, src, dst, spritePaint)
            spritePaint.colorFilter = null
        } else if (doorState == DoorState.OFFICE && abs(r.exactCenterX() - offX) < 120f) {
            val a = (60 + 50 * sin(time * 4f)).toInt()
            outline.color = Color.argb(a, 42, 224, 255)
            c.drawRect(left - 1, r.top + oy - 1, left + r.width(), r.bottom + oy, outline)
        }
        if (DebugVars.showDoors.value) {
            outline.color = Color.argb(200, 255, 220, 0)
            c.drawRect(left - 10, r.top + oy - 8, left + r.width() + 10, officeFeet + oy + 24, outline)
        }

        drawNpcs(c, cx, oy)

        // the detective, twice the street size: the camera's closer in here
        val p = when {
            arriving -> smooth(((t - 0.12f) / 0.75f).coerceIn(0f, 1f))
            leaving -> 1f - smooth(((t - 0.15f) / 0.7f).coerceIn(0f, 1f))
            else -> 1f
        }
        val feet = officeDoorFloor + (officeFeet - officeDoorFloor) * p
        val depth = 0.9f + 0.1f * p
        val px = (offX - cx).roundToInt()
        val py = (feet + oy).roundToInt()
        solid.color = Color.argb((120 * p).toInt(), 0, 0, 0)
        tmpF.set(px - 8f * officeScale * depth, py - 2f, px + 8f * officeScale * depth, py + 5f)
        c.drawOval(tmpF, solid)
        val frame = when {
            arriving -> (doorT / 0.3f).toInt() % 2
            leaving -> backFrame + ((doorT / 0.25f).toInt() % 2)
            moving -> 2 + ((walkDist / 7f).toInt() % 6)
            else -> (time / 0.9f).toInt() % 2
        }
        src.set(frame * spriteW, 0, (frame + 1) * spriteW, spriteH)
        val w = (spriteW * officeScale * depth).roundToInt()
        val h = (spriteH * officeScale * depth).roundToInt()
        val top = py - (h - (officeScale * 2).roundToInt())
        dst.set(px - w / 2, top, px - w / 2 + w, top + h)
        c.save()
        if (!facingRight && moving) c.scale(-1f, 1f, px.toFloat(), 0f)
        spritePaint.colorFilter = officeTint
        c.drawBitmap(sheet, src, dst, spritePaint)
        spritePaint.colorFilter = null
        c.restore()

        drawMarkers(c, cx, oy, room.id)
        for (m in motes) {
            val a = (40 + 30 * sin(time * 1.7f + m.phase)).toInt().coerceIn(0, 255)
            solid.color = Color.argb(a, 255, 170, 220)
            val x = (m.x - cx).roundToInt().toFloat(); val y = (m.y + oy).roundToInt().toFloat()
            c.drawRect(x, y, x + 1, y + 1, solid)
        }

        // fade through black on the way in and out
        val fade = when {
            doorState == DoorState.ROOM_SWITCH -> 1f - kotlin.math.abs(2f * doorT / SWITCH_TIME - 1f)
            arriving -> 1f - (t / 0.25f).coerceIn(0f, 1f)
            leaving -> ((t - 0.75f) / 0.25f).coerceIn(0f, 1f)
            else -> 0f
        }
        if (fade > 0f) {
            solid.color = Color.argb((255 * fade).toInt(), 0, 0, 0)
            c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), solid)
        }
    }

    // ---------------------------------------------------------------- people and markers in rooms and on the street
    private fun npcRow(name: String): Int = npcMeta.getJSONArray("rows").let { a -> (0 until a.length()).firstOrNull { a.getString(it) == name } ?: 0 }

    private fun drawNpcs(c: Canvas, cx: Int, oy: Float) {
        val st = story ?: return
        val scale = officeScale
        for (n in st.npcs(room.id)) {
            val ch = st.def.characters[n.character] ?: continue
            val frame = (time / 0.9f + n.x * 0.013f).toInt() % 2
            src.set(frame * npcW, ch.sprite * npcH, (frame + 1) * npcW, (ch.sprite + 1) * npcH)
            val px = (n.x - cx)
            if (px < -npcW * scale || px > viewW + npcW * scale) continue
            val py = (officeFeet + oy).roundToInt()
            solid.color = Color.argb(120, 0, 0, 0)
            tmpF.set(px - 8f * scale, py - 2f, px + 8f * scale, py + 5f)
            c.drawOval(tmpF, solid)
            val w = (npcW * scale).roundToInt(); val h = (npcH * scale).roundToInt()
            val top = py - (h - (scale * 2).roundToInt())
            dst.set(px - w / 2, top, px - w / 2 + w, top + h)
            c.save()
            if (n.flip) c.scale(-1f, 1f, px.toFloat(), 0f)
            spritePaint.colorFilter = officeTint
            c.drawBitmap(npcBmp, src, dst, spritePaint)
            spritePaint.colorFilter = null
            c.restore()
        }
    }

    /** Small pulsing diamonds over things you can talk to, inspect or use; cyan to look, amber to talk, pink to use. */
    private fun drawMarkers(c: Canvas, cx: Int, oy: Float, loc: String) {
        val st = story ?: return
        for (h in st.hotspots(loc)) {
            if (DebugVars.showDoors.value) {
                outline.color = Color.argb(200, 255, 220, 0)
                c.drawRect((h.x - cx).toFloat(), h.y + oy, (h.x + h.w - cx).toFloat(), h.y + h.h + oy, outline)
            }
            if (h.kind == "look" || !st.markerVisible(h)) continue
            val x = (h.x + h.w / 2 - cx)
            if (x < -10 || x > viewW + 10) continue
            val y = (h.y + oy - 8f + sin(time * 3f + h.x) * 1.5f).roundToInt()
            val col = when (h.kind) { "talk" -> Color.rgb(255, 200, 90); "use" -> Color.rgb(255, 42, 160); else -> Color.rgb(42, 224, 255) }
            val a = (150 + 80 * sin(time * 4f + h.x)).toInt().coerceIn(60, 255)
            glow.shader = RadialGradient(x.toFloat(), y.toFloat(), 9f, Color.argb(a / 2, Color.red(col), Color.green(col), Color.blue(col)), Color.TRANSPARENT, Shader.TileMode.CLAMP)
            c.drawCircle(x.toFloat(), y.toFloat(), 9f, glow); glow.shader = null
            solid.color = Color.argb(a, Color.red(col), Color.green(col), Color.blue(col))
            for (i in -3..3) { val k = 3 - abs(i); c.drawRect((x - k).toFloat(), (y + i).toFloat(), (x + k + 1).toFloat(), (y + i + 1).toFloat(), solid) }
        }
    }

    // ---------------------------------------------------------------- stakeout from the office window
    private var stk: StakeoutDef? = null
    private var stkT = 0f
    private var stkMisses = 0
    private var stkEnd = -1f
    private var flashT = 0f
    private var stkListener: ((Boolean) -> Unit)? = null
    @Volatile private var photoReq = false
    @Volatile private var giveUpReq = false
    /** What the on-screen stakeout panel shows: the clock, and a note after a missed photo. */
    @Volatile var stakeoutClock = ""
    @Volatile var stakeoutNote = ""
    private var noteUntil = 0f
    private val STK_CYCLE = 16f
    private val SWAP_FROM = 9.6f
    private val SWAP_TO = 12.6f
    val stakeoutActive: Boolean get() = doorState == DoorState.STAKEOUT
    /** True while the man is at machine 7 with his arm in the drum: the photo only counts now. */
    val stakeoutSwapping: Boolean get() = doorState == DoorState.STAKEOUT && (stkT % STK_CYCLE).let { it in SWAP_FROM..SWAP_TO }

    fun startStakeout(def: StakeoutDef, done: (Boolean) -> Unit) {
        stk = def; stkT = 0f; stkMisses = 0; stkEnd = -1f; flashT = 0f; stkListener = done
        photoReq = false; giveUpReq = false; stakeoutNote = def.hint; noteUntil = 4f
        smoke = Smoke.NONE
        doorState = DoorState.STAKEOUT; doorT = 0f
    }
    fun takePhoto() { photoReq = true }
    fun giveUpStakeout() { giveUpReq = true }

    private fun finishStakeout(photo: Boolean) {
        val cb = stkListener; stkListener = null
        doorState = DoorState.OFFICE                                        // back at the window
        doorT = 0f; flashT = 0f
        camX = (offX - viewW / 2f).coerceIn(0f, max(0f, (officeW - viewW).toFloat()))
        main.post { cb?.invoke(photo) }
    }

    private fun updateStakeout(dt: Float) {
        val def = stk ?: return
        stkT += dt
        flashT = max(0f, flashT - dt * 2.5f)
        if (noteUntil > 0f && stkT > noteUntil && stkMisses == 0) { stakeoutNote = ""; noteUntil = 0f }
        val cyc = stkT % STK_CYCLE
        val mins = def.startMinutes + ((cyc / STK_CYCLE) * (def.endMinutes - def.startMinutes)).toInt()
        val h24 = (mins / 60) % 24
        stakeoutClock = "%s %d:%02d %s".format(def.clock, if (h24 % 12 == 0) 12 else h24 % 12, mins % 60, if (h24 >= 12) "PM" else "AM")
        if (giveUpReq) { giveUpReq = false; finishStakeout(false); return }
        if (stkEnd >= 0f) { if (stkT >= stkEnd) finishStakeout(true); return }
        if (photoReq) {
            photoReq = false
            if (cyc in SWAP_FROM..SWAP_TO) { flashT = 1f; stkEnd = stkT + 0.8f; stakeoutNote = "Got it." }
            else {
                flashT = 0.35f; stkMisses++
                stakeoutNote = if (stkMisses >= 2) def.hint else "Nothing but rain and an empty window."
            }
        }
    }

    private fun drawStakeFigure(c: Canvas, cx: Int, oy: Float) {
        val cyc = stkT % STK_CYCLE
        val row = npcRow("kwok_suit")
        val doorX = doors[1].rect.exactCenterX()
        val sideY = walkTop + 28f
        val winL = 47f; val winR = 135f; val winT = 332f; val winB = 398f
        fun sprite(frame: Int, x: Float, feet: Float, alpha: Int, scale: Float, flip: Boolean) {
            src.set(frame * npcW, row * npcH, (frame + 1) * npcW, (row + 1) * npcH)
            val px = (x - cx).roundToInt(); val py = (feet + oy).roundToInt()
            val w = (npcW * scale).roundToInt(); val h = (npcH * scale).roundToInt()
            dst.set(px - w / 2, py - h + 2, px - w / 2 + w, py + 2)
            spritePaint.alpha = alpha
            c.save()
            if (flip) c.scale(-1f, 1f, px.toFloat(), 0f)
            c.drawBitmap(npcBmp, src, dst, spritePaint)
            c.restore()
            spritePaint.alpha = 255
        }
        fun walk(x: Float, a: Int) = sprite(2 + ((walkDist + x) / 6f).toInt().mod(6), x, sideY, a, 1f, false)
        when {
            cyc < 5f -> Unit
            cyc < 8f -> { val x = doorX - 120f + 124f * (cyc - 5f) / 3f; walkDist = x; walk(x, 255) }
            cyc < 8.7f -> { walk(doorX, (255 * (1f - (cyc - 8f) / 0.7f)).toInt()) }
            cyc in 9f..13.4f -> {
                // inside, behind the row of machines: only his head and shoulders show above them
                val x = when {
                    cyc < 9.6f -> 120f - 24f * (cyc - 9f) / 0.6f
                    cyc <= SWAP_TO -> 96f
                    else -> 96f + 24f * (cyc - SWAP_TO) / 0.8f
                }
                c.save()
                c.clipRect(winL - cx, winT + oy, winR - cx, winB + oy)
                sprite(if (cyc in SWAP_FROM..SWAP_TO) 1 else 0, x, 438f, 235, 0.95f, false)
                c.restore()
            }
            cyc in 13.6f..16f -> { val x = doorX + 120f * (cyc - 13.6f) / 2.4f; walkDist = x; walk(x, if (cyc < 14.2f) (255 * (cyc - 13.6f) / 0.6f).toInt() else 255) }
        }
    }

    /** The view through the office blinds: dark slats across the top, dark edges, a thin neon glow. */
    private fun drawStakeFrame(c: Canvas) {
        solid.color = Color.argb(70, 4, 2, 20)
        c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), solid)
        val top = viewH * 0.17f
        solid.color = Color.argb(235, 12, 8, 20)
        var y = 0f
        while (y < top) { c.drawRect(0f, y, viewW.toFloat(), y + 4f, solid); y += 8f }
        c.drawRect(0f, top, viewW.toFloat(), top + 6f, solid)
        solid.color = Color.argb(255, 8, 4, 14)
        c.drawRect(0f, 0f, 10f, viewH.toFloat(), solid); c.drawRect(viewW - 10f, 0f, viewW.toFloat(), viewH.toFloat(), solid)
        c.drawRect(0f, viewH - 70f, viewW.toFloat(), viewH.toFloat(), solid)
        solid.color = Color.argb(180, 255, 42, 160)
        c.drawRect(10f, top + 6f, 12f, viewH - 70f, solid); c.drawRect(viewW - 12f, top + 6f, viewW - 10f, viewH - 70f, solid)
        c.drawRect(10f, viewH - 72f, viewW - 10f, viewH - 70f, solid)
    }

    private fun drawDoors(c: Canvas, cx: Int, oy: Float) {
        val open = doorOpen()
        for ((i, d) in doors.withIndex()) {
            val r = d.rect
            val left = (r.left - cx).toFloat()
            if (left > viewW || left + r.width() < 0) continue
            if (i == activeDoor && (open > 0f || doorState == DoorState.ENTERING || doorState == DoorState.EXITING)) {
                // warm room light behind the door, and its spill across the wet sidewalk
                solid.color = Color.rgb(Color.red(d.light) / 4, Color.green(d.light) / 5, Color.blue(d.light) / 5)
                c.drawRect(left, r.top + oy, left + r.width(), r.bottom + oy, solid)
                solid.color = Color.argb(150, Color.red(d.light), Color.green(d.light), Color.blue(d.light))
                c.drawRect(left + 2, r.top + oy + 2, left + r.width() - 2, r.top + oy + 6, solid)
                glow.shader = RadialGradient(left + r.width() / 2f, r.bottom + oy, 46f,
                    Color.argb((110 * open).toInt(), Color.red(d.light), Color.green(d.light), Color.blue(d.light)),
                    Color.TRANSPARENT, Shader.TileMode.CLAMP)
                c.drawOval(left - 30f, r.bottom + oy - 14f, left + r.width() + 30f, r.bottom + oy + 40f, glow)
                glow.shader = null
                // the door itself swings open on its left hinge
                val w = (r.width() * (1f - open * 0.82f)).roundToInt().coerceAtLeast(1)
                src.set(r.left, r.top, r.right, r.bottom)
                dst.set(left.toInt(), (r.top + oy).toInt(), left.toInt() + w, (r.bottom + oy).toInt())
                spritePaint.colorFilter = LightingColorFilter(0xB0B0B0.toInt(), 0)
                c.drawBitmap(near, src, dst, spritePaint)
                spritePaint.colorFilter = null
            } else if (doorState == DoorState.NONE && abs(r.exactCenterX() - detX) < 40f) {
                // a soft pulse on doors within reach, so players know they can be used
                val a = (60 + 50 * sin(time * 4f)).toInt()
                outline.color = Color.argb(a, 42, 224, 255)
                c.drawRect(left - 1, r.top + oy - 1, left + r.width(), r.bottom + oy, outline)
            }
            if (DebugVars.showDoors.value) {
                outline.color = Color.argb(200, 255, 220, 0)
                c.drawRect(left - 6, r.top + oy - 8, left + r.width() + 6, walkTop + oy + 16, outline)
            }
        }
    }

    private fun detectiveFeet(): Float = when (doorState) {
        DoorState.ENTERING -> feetY - (feetY - walkTop + 4) * smooth(doorT / STEP_TIME)
        DoorState.EXITING -> walkTop - 4 + (feetY - walkTop + 4) * smooth(doorT / STEP_TIME)
        DoorState.CLOSING, DoorState.INSIDE, DoorState.OPENING_OUT -> -1f
        else -> feetY.toFloat()
    }

    /** Where the lit end of the cigarette is right now, in world pixels, or null if it isn't in his hand. */
    private fun cigTip(): FloatArray? {
        if (smokeFrame < 0 || smokeTips == null) return null
        val i = when (smoke) { Smoke.LIGHT -> 1; Smoke.HOLD -> 2; Smoke.PUFF -> 3; else -> return null }
        val t = smokeTips.getJSONArray(i)
        if (t.getInt(0) < 0) return null
        val top = detectiveFeet() - (spriteH - 2)
        return floatArrayOf(detX - spriteW / 2 + t.getInt(0) + 0.5f, top + t.getInt(1) + 0.5f)
    }

    private fun dropCigarette(flick: Boolean) {
        val tip = cigTip() ?: return
        val dir = if (flick) 1f else (if (rnd.nextBoolean()) 1f else -1f)
        butts += Butt(tip[0], tip[1], dir * (8f + rnd.nextFloat() * 14f), -10f, detectiveFeet() - 1f + rnd.nextFloat() * 4f)
        if (butts.size > 12) butts.removeAt(0)
    }

    private fun puffSmoke(x: Float, y: Float, n: Int, spread: Float) {
        repeat(n) {
            val life = 1.6f + rnd.nextFloat() * 1.6f
            wisps += Wisp(x, y, (rnd.nextFloat() - 0.3f) * spread, -6f - rnd.nextFloat() * 6f, life, life)
        }
    }

    private fun updateSmoke(dt: Float) {
        val outside = doorState == DoorState.NONE && !inOffice
        // he moves: whatever is lit drops to the pavement
        if (moving || !outside) {
            if (smoke == Smoke.LIGHT || smoke == Smoke.HOLD || smoke == Smoke.PUFF) dropCigarette(false)
            smoke = Smoke.NONE
            idleT = 0f
        } else idleT += dt
        if (smoke == Smoke.NONE && outside && !moving && smokeFrame >= 0) {
            val chance = DebugVars.smokeChance.value / 100f
            if (DebugVars.smokeRequest || (idleT > 2f && rnd.nextFloat() < dt * chance)) {
                DebugVars.smokeRequest = false
                smoke = Smoke.REACH; smokeT = 0f; smokeLen = 0.9f; drags = 0
            }
        }
        if (smoke != Smoke.NONE) {
            smokeT += dt
            if (smokeT >= smokeLen) {
                smokeT = 0f
                when (smoke) {
                    Smoke.REACH -> { smoke = Smoke.LIGHT; smokeLen = 1.4f }
                    Smoke.LIGHT -> { smoke = Smoke.PUFF; smokeLen = 1.1f }
                    Smoke.PUFF -> {
                        drags++
                        val top = detectiveFeet() - (spriteH - 2)
                        puffSmoke(detX + 2f, top + 24f, 9, 10f)          // breathes out
                        smoke = Smoke.HOLD; smokeLen = 2.5f + rnd.nextFloat() * 2f
                    }
                    Smoke.HOLD -> if (drags >= 5) { dropCigarette(true); smoke = Smoke.NONE; idleT = -8f }
                                  else { smoke = Smoke.PUFF; smokeLen = 1.1f }
                    Smoke.NONE -> Unit
                }
            }
        }
        // a thin thread of smoke off the lit end, in his hand or on the ground
        wispT += dt
        if (wispT > 0.18f) {
            wispT = 0f
            cigTip()?.let { if (smoke != Smoke.LIGHT || smokeT > 0.9f) puffSmoke(it[0], it[1] - 1f, 1, 2f) }
            for (b in butts) if (b.age < 14f && rnd.nextFloat() < 0.5f * (1f - b.age / 14f)) puffSmoke(b.x, b.y - 1f, 1, 2f)
        }
        val wi = wisps.iterator()
        while (wi.hasNext()) {
            val w = wi.next()
            w.life -= dt
            if (w.life <= 0f) { wi.remove(); continue }
            w.x += (w.vx + kotlin.math.sin(w.life * 3f + w.y * 0.1f) * 2f) * dt
            w.y += w.vy * dt
            w.vx *= (1f - dt * 0.8f)
        }
        val bi = butts.iterator()
        while (bi.hasNext()) {
            val b = bi.next()
            b.age += dt
            if (b.y < b.floor) {                          // still falling
                b.vy += 220f * dt
                b.x += b.vx * dt; b.y = min(b.floor, b.y + b.vy * dt)
            }
            // gone out and nobody's looking: sweep it away
            if (b.age > 20f && (b.x < camX - 30f || b.x > camX + viewW + 30f)) bi.remove()
        }
    }

    private fun drawButts(c: Canvas, cx: Int, oy: Float) {
        for (b in butts) {
            val x = (b.x - cx).roundToInt().toFloat(); val y = (b.y + oy).roundToInt().toFloat()
            solid.color = Color.rgb(200, 192, 176)
            c.drawRect(x - 1f, y, x + 1f, y + 1f, solid)
            val lit = 1f - b.age / 15f                       // the ember dies down over ~15 s
            if (lit > 0f) {
                val flick = 0.75f + 0.25f * kotlin.math.sin(time * 9f + b.x)
                glow.shader = RadialGradient(x + 1.5f, y + 0.5f, 5f, Color.argb((90 * lit * flick).toInt(), 255, 120, 50), Color.TRANSPARENT, Shader.TileMode.CLAMP)
                c.drawCircle(x + 1.5f, y + 0.5f, 5f, glow); glow.shader = null
                solid.color = Color.argb((255 * lit).toInt().coerceIn(0, 255), 255, 130, 50)
                c.drawRect(x + 1f, y, x + 2f, y + 1f, solid)
            }
        }
    }

    private fun drawSmokeFx(c: Canvas, cx: Int, oy: Float) {
        cigTip()?.let { t ->
            val x = (t[0] - cx).roundToInt().toFloat(); val y = (t[1] + oy).roundToInt().toFloat()
            if (smoke == Smoke.LIGHT && smokeT > 0.35f && smokeT < 1.0f) {      // the lighter's flame
                val f = 0.8f + 0.2f * kotlin.math.sin(time * 40f)
                glow.shader = RadialGradient(x - 3f, y, 16f, Color.argb((150 * f).toInt(), 255, 190, 90), Color.TRANSPARENT, Shader.TileMode.CLAMP)
                c.drawCircle(x - 3f, y, 16f, glow); glow.shader = null
                solid.color = Color.rgb(255, 230, 150); c.drawRect(x - 4f, y - 2f, x - 2f, y, solid)
                solid.color = Color.rgb(255, 150, 50); c.drawRect(x - 4f, y, x - 2f, y + 1f, solid)
            }
            if (smoke != Smoke.LIGHT || smokeT > 0.7f) {                     // the ember: brighter on a drag
                val hot = if (smoke == Smoke.PUFF) 1f else 0.55f
                glow.shader = RadialGradient(x, y, 6f, Color.argb((110 * hot).toInt(), 255, 110, 40), Color.TRANSPARENT, Shader.TileMode.CLAMP)
                c.drawCircle(x, y, 6f, glow); glow.shader = null
                solid.color = Color.rgb(255, (120 + 100 * hot).toInt(), 60)
                c.drawRect(x, y, x + 1f, y + 1f, solid)
            }
        }
        for (w in wisps) {
            val a = (70 * (w.life / w.max)).toInt().coerceIn(0, 255)
            solid.color = Color.argb(a, 200, 196, 210)
            val x = (w.x - cx).roundToInt().toFloat(); val y = (w.y + oy).roundToInt().toFloat()
            c.drawRect(x, y, x + 1f, y + 1f, solid)
        }
    }

    private fun drawDetective(c: Canvas, cx: Int, oy: Float) {
        val feet = detectiveFeet()
        if (feet < 0f) return                     // inside the building
        val px = (detX - cx).roundToInt()
        val py = (feet + oy).roundToInt()
        val stepping = doorState == DoorState.ENTERING || doorState == DoorState.EXITING
        val p = if (stepping) smooth(doorT / STEP_TIME) else 0f
        val scale = when (doorState) {
            DoorState.ENTERING -> 1f - 0.1f * p
            DoorState.EXITING -> 0.9f + 0.1f * p
            else -> 1f
        }
        val inDoorway = stepping && feet < walkTop + 6
        if (!inDoorway) {
            solid.color = Color.argb(110, 0, 0, 0)
            tmpF.set(px - 11f, py - 1f, px + 11f, py + 3f)
            c.drawOval(tmpF, solid)
        }
        val frame = when {
            doorState == DoorState.ENTERING -> backFrame + ((doorT / 0.2f).toInt() % 2)
            doorState == DoorState.EXITING -> (doorT / 0.3f).toInt() % 2
            moving -> 2 + ((walkDist / 7f).toInt() % 6)
            smoke != Smoke.NONE && smokeFrame >= 0 -> smokeFrame + smoke.ordinal - 1
            else -> (time / 0.9f).toInt() % 2
        }
        src.set(frame * spriteW, 0, (frame + 1) * spriteW, spriteH)
        val w = (spriteW * scale).roundToInt()
        val h = (spriteH * scale).roundToInt()
        val top = py - (h - (2 * scale).roundToInt())
        dst.set(px - w / 2, top, px - w / 2 + w, top + h)
        c.save()
        if (inDoorway) {
            // once he's over the threshold only the doorway shows him, and the room's dark swallows him
            val r = doors[activeDoor].rect
            c.clipRect((r.left - cx).toFloat(), r.top + oy, (r.right - cx).toFloat(), r.bottom + oy)
            val k = if (doorState == DoorState.ENTERING) 1f - 0.65f * ((p - 0.6f) / 0.4f).coerceIn(0f, 1f)
                    else 0.35f + 0.65f * (p / 0.4f).coerceIn(0f, 1f)
            val v = (255 * k).toInt().coerceIn(0, 255)
            spritePaint.colorFilter = LightingColorFilter(Color.rgb(v, v, v), 0)
        }
        if (!facingRight && moving) c.scale(-1f, 1f, px.toFloat(), 0f)
        c.drawBitmap(sheet, src, dst, spritePaint)
        spritePaint.colorFilter = null
        c.restore()
    }

    private fun drawPed(c: Canvas, p: Ped, cx: Int, oy: Float) {
        val px = (p.x - cx).roundToInt()
        if (px < -pedW || px > viewW + pedW) return
        val py = (p.feet + oy).roundToInt()
        solid.color = Color.argb(90, 0, 0, 0)
        tmpF.set(px - 9f, py - 1f, px + 9f, py + 2f)
        c.drawOval(tmpF, solid)
        val frame = if (p.waiting) 0 else (p.dist / 6f).toInt() % 6
        src.set(frame * pedW, p.look * pedH, (frame + 1) * pedW, (p.look + 1) * pedH)
        val top = py - (pedH - 2)
        dst.set(px - pedW / 2, top, px + pedW / 2, top + pedH)
        if (p.dir < 0) { c.save(); c.scale(-1f, 1f, px.toFloat(), 0f) }
        c.drawBitmap(pedSheet, src, dst, spritePaint)
        if (p.dir < 0) c.restore()
    }

    private fun drawCar(c: Canvas, car: Car, cx: Int, oy: Float) {
        val x = (car.x - cx).roundToInt().toFloat()
        if (x > viewW + 140 || x + carBmp.width < -140) return
        val bottom = if (car.lane == 0) carBottom else carBottom - 34
        val y = bottom + oy - carBmp.height
        val hy = y + carBmp.height - 21
        if (car.lane == 1) {
            c.drawBitmap(carBmp, x, y, pixelPaint)
            headlight(c, x, hy, -1)
            tail(c, x + carBmp.width, hy)
        } else {
            c.save(); c.scale(-1f, 1f, x + carBmp.width / 2f, 0f)
            c.drawBitmap(carBmp, x, y, pixelPaint)
            c.restore()
            headlight(c, x + carBmp.width, hy, 1)
            tail(c, x, hy)
        }
    }

    private fun drawBus(c: Canvas, b: Bus, cx: Int, oy: Float) {
        val x = (b.x - cx).roundToInt().toFloat()
        if (x > viewW + 160 || x + busW < -160) return
        val y = carBottom - 44 + oy - busH + 4                 // pulled in toward the kerb, clear of the lane lines
        val open = b.state == BusState.STOPPED && b.t > 0.5f && b.t < 6.5f
        src.set(if (open) busW else 0, 0, if (open) busW * 2 else busW, busH)
        if (open) {                                  // doors open on the kerb side: their light spills onto the pavement behind
            for (d in intArrayOf(busFrontDoor, busRearDoor)) {
                glow.shader = RadialGradient(x + d, y + 2f, 26f, Color.argb(60, 255, 210, 150), Color.TRANSPARENT, Shader.TileMode.CLAMP)
                c.drawOval(x + d - 26f, y - 8f, x + d + 26f, y + 8f, glow)
            }
            glow.shader = null
        }
        dst.set(x.toInt(), y.toInt(), x.toInt() + busW, y.toInt() + busH)
        c.drawBitmap(busBmp, src, dst, pixelPaint)
        headlight(c, x, y + busH - 27, -1)
        tail(c, x + busW, y + busH - 30)
    }

    private fun headlight(c: Canvas, x: Float, y: Float, dir: Int) {
        // beam fades from the lamp outward, flattened onto the wet road
        c.save()
        c.scale(1f, 0.3f, x, y + 4f)
        glow.shader = RadialGradient(x, y + 4f, 105f, intArrayOf(Color.argb(130, 255, 240, 200), Color.argb(40, 255, 240, 200), Color.TRANSPARENT),
            floatArrayOf(0f, 0.5f, 1f), Shader.TileMode.CLAMP)
        if (dir < 0) c.drawRect(x - 106f, y - 106f, x, y + 110f, glow) else c.drawRect(x, y - 106f, x + 106f, y + 110f, glow)
        c.restore()
        glow.shader = null
    }

    private fun tail(c: Canvas, x: Float, y: Float) {
        glow.shader = RadialGradient(x, y, 26f, Color.argb(110, 255, 30, 40), Color.TRANSPARENT, Shader.TileMode.CLAMP)
        c.drawCircle(x, y, 26f, glow)
        glow.shader = null
    }

    private fun drawRain(c: Canvas, b: Bitmap) {
        solid.strokeWidth = 1f
        val slant = DebugVars.rainAngle.value
        for (d in drops) {
            val sx = d.x.toInt(); val sy = d.y.toInt()
            var lum = 0.25f
            var pr = 160; var pg = 170; var pb = 210
            if (sx in 0 until viewW && sy in 0 until viewH) {
                val p = b.getPixel(sx, sy)
                pr = Color.red(p); pg = Color.green(p); pb = Color.blue(p)
                lum = (pr + pg + pb) / 765f
            }
            val boost = 0.55f + lum * 2.2f
            solid.color = Color.argb((d.a * 255).toInt().coerceAtMost(255),
                min(255, ((150 + pr) * 0.5f * boost).toInt()),
                min(255, ((165 + pg) * 0.5f * boost).toInt()),
                min(255, ((215 + pb) * 0.5f * boost).toInt()))
            c.drawLine(d.x, d.y, d.x - d.len * slant, d.y - d.len, solid)
        }
        solid.color = Color.argb(120, 200, 210, 240)
        for (s in splashes) {
            val x = s[0].roundToInt().toFloat(); val y = s[1].roundToInt().toFloat()
            c.drawRect(x - 1, y, x, y + 1, solid); c.drawRect(x + 1, y, x + 2, y + 1, solid)
            c.drawRect(x, y - 1, x + 1, y, solid)
        }
    }

    /** Renders a frame off-screen (used by tests and previews): simulate [seconds], optionally tapping first. */
    fun snapshot(w: Int, h: Int, seconds: Float, tapAt: FloatArray? = null, dt: Float = 1f / 30f): Bitmap {
        ensureBuffer(w, h)
        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        if (tapAt != null) pendingTap = tapAt
        var t = 0f
        while (t < seconds) { handleInput(); update(dt); t += dt }
        render(Canvas(out))
        return out
    }

    /** Tap at a spot in the world (street or room pixels), wherever the camera happens to be; for tests. */
    fun tapWorld(wx: Float, wy: Float) { pendingTap = floatArrayOf((wx - camX) * screenScale, (wy - camYv) * screenScale) }

    /** Tap in screen pixels, as if the player touched there. */
    fun tap(x: Float, y: Float) { pendingTap = floatArrayOf(x, y) }

    /** Screen position of a door's centre, for tests. */
    fun doorScreenPos(i: Int): FloatArray {
        val r = doors[i].rect
        return floatArrayOf((r.exactCenterX() - camX) * screenScale, (r.exactCenterY() - camYv) * screenScale)
    }

    val doorStateName: String get() = doorState.name
    val currentRoomId: String get() = room.id
    val roomName: String get() = room.name

    /** Screen position of a hotspot's centre in the current place, for tests. */
    fun hotspotScreenPos(id: String): FloatArray? {
        val h = story?.hotspots(location)?.firstOrNull { it.id == id } ?: return null
        return floatArrayOf((h.x + h.w / 2f - camX) * screenScale, (h.y + h.h / 2f - camYv) * screenScale)
    }
    val officeDoorIndex: Int get() = OFFICE_DOOR

    /** Moves the camera and detective to the bus stop and brings the next bus in now, for tests. */
    fun callBus() { detX = stopX0 + 80f; targetX = detX; busTimer = 0f; bus = null
        camX = (detX - viewW / 2f).coerceIn(0f, max(0f, (worldW - viewW).toFloat())) }
    val busStateName: String get() = bus?.state?.name ?: "NONE"
    val smokeStateName: String get() = smoke.name
    val buttCount: Int get() = butts.size
    /** Test hook: walk him a little way to the right, as a tap would. */
    fun walkBy(dx: Float) { targetX = (detX + dx).coerceIn(12f, worldW - 12f) }

    /** Screen position of the office's own door (the way back out), for tests. */
    fun officeDoorScreenPos(): FloatArray =
        floatArrayOf((officeDoor.exactCenterX() - camX) * screenScale, (officeDoor.exactCenterY() - camYv) * screenScale)

    // ---------------------------------------------------------------- touch
    private var downX = 0f
    private var downY = 0f
    private var downTime = 0L
    private var dragging = false

    override fun onTouchEvent(e: MotionEvent): Boolean {
        synchronized(touches) {
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN, MotionEvent.ACTION_MOVE ->
                    for (i in 0 until e.pointerCount) touches[e.getPointerId(i)] = e.getX(i) to e.getY(i)
                MotionEvent.ACTION_POINTER_UP -> touches.remove(e.getPointerId(e.actionIndex))
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> touches.clear()
            }
        }
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> { downX = e.x; downY = e.y; downTime = e.eventTime; dragging = false }
            MotionEvent.ACTION_MOVE -> {
                if (dragging || abs(e.x - downX) + abs(e.y - downY) > 24f || e.eventTime - downTime > 250) {
                    dragging = true; dragX = e.x
                }
            }
            MotionEvent.ACTION_UP -> {
                // a quick tap is a command (walk here / use that door); a hold-and-drag steers him
                if (!dragging) pendingTap = floatArrayOf(e.x, e.y)
                dragX = Float.NaN; dragging = false
            }
            MotionEvent.ACTION_CANCEL -> { dragX = Float.NaN; dragging = false }
        }
        return true
    }
}
