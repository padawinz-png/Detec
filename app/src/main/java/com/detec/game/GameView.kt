package com.detec.game

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RadialGradient
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import com.detec.game.debug.DebugVars
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.random.Random

/**
 * The street. Everything is drawn at "game pixel" resolution (600 px tall) into a small
 * bitmap, then blown up to the screen without smoothing so it stays crisp pixel art.
 * Bottom up: road, sidewalk, buildings, sky. Tap or drag to walk the detective.
 */
class GameView(context: Context) : SurfaceView(context), SurfaceHolder.Callback {
    @Volatile private var running = false
    private var thread: Thread? = null

    // ---------- assets ----------
    private fun load(name: String): Bitmap = context.assets.open(name).use {
        BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply {
            inScaled = false; inPreferredConfig = Bitmap.Config.ARGB_8888
        })!!
    }

    private val near = load("near.png")
    private val far = load("far.png")
    private val sheet = load("detective.png")
    private val carBmp = load("car.png")
    private val scene = JSONObject(context.assets.open("scene.json").bufferedReader().readText())
    private val worldW = scene.getInt("world_w")
    private val worldH = scene.getInt("height")
    private val feetY = scene.getInt("feet_y")
    private val walkTop = scene.getInt("walk_top")
    private val spriteW = scene.getInt("sprite_w")
    private val spriteH = scene.getInt("sprite_h")
    private val carBottom = scene.getInt("car_bottom_y")
    private val manholeY = scene.getInt("manhole_y")
    private val manholes = scene.getJSONArray("manholes").let { a -> IntArray(a.length()) { a.getInt(it) } }
    private val signs = scene.getJSONArray("signs").let { a ->
        List(a.length()) { i -> a.getJSONArray(i).let { Rect(it.getInt(0), it.getInt(1), it.getInt(0) + it.getInt(2), it.getInt(1) + it.getInt(3)) } }
    }
    private val signOffUntil = FloatArray(signs.size)

    // ---------- low-res frame buffer ----------
    private var buf: Bitmap? = null
    private var bc: Canvas? = null
    private var viewW = 270
    private var viewH = 600
    private var lastZoom = -1f
    private val pixelPaint = Paint().apply { isFilterBitmap = false; isAntiAlias = false; isDither = false }
    private val solid = Paint().apply { isAntiAlias = false }
    private val glow = Paint().apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.ADD) }
    private val vignettePaint = Paint()
    private val hud = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.GREEN; typeface = Typeface.MONOSPACE }
    private val touchPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(140, 80, 200, 255) }

    // ---------- state ----------
    private var time = 0f
    private var camX = 0f
    private var detX = 120f
    private var targetX = 120f
    private var facingRight = true
    private var walkDist = 0f
    private var moving = false

    private var carX = Float.NaN
    private var carTimer = 4f

    private class Drop(var x: Float, var y: Float, var len: Int, var speed: Float, var groundY: Float, var a: Float)
    private class Puff(var x: Float, var y: Float, var r: Float, var life: Float, var age: Float = 0f)
    private val drops = ArrayList<Drop>()
    private val splashes = ArrayList<FloatArray>()     // x, y, age
    private val puffs = ArrayList<Puff>()
    private val rnd = Random(7)

    private val touches = HashMap<Int, Pair<Float, Float>>()
    private var fps = 0f
    private var screenScale = 1f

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
                update(realDt.coerceAtMost(0.1f) * DebugVars.timeScale.value)
                render(c)
            } finally { holder.unlockCanvasAndPost(c) }
        }
    }

    private fun ensureBuffer(sw: Int, sh: Int) {
        val z = DebugVars.zoom.value
        if (z == lastZoom && buf != null) return
        lastZoom = z
        viewH = (worldH / z).roundToInt()
        viewW = max(1, (sw.toFloat() * viewH / sh).roundToInt())
        screenScale = sw.toFloat() / viewW
        buf?.recycle()
        buf = Bitmap.createBitmap(viewW, viewH, Bitmap.Config.ARGB_8888).also { bc = Canvas(it) }
        vignettePaint.shader = RadialGradient(viewW / 2f, viewH * 0.55f, max(viewW, viewH) * 0.75f,
            intArrayOf(Color.TRANSPARENT, Color.TRANSPARENT, Color.argb(200, 0, 0, 0)),
            floatArrayOf(0f, 0.55f, 1f), Shader.TileMode.CLAMP)
        drops.clear()
    }

    // ---------------------------------------------------------------- update
    private fun update(dt: Float) {
        time += dt
        // detective walks toward the target
        val dx = targetX - detX
        moving = abs(dx) > 1.5f
        if (moving) {
            val step = min(abs(dx), DebugVars.walkSpeed.value * dt)
            detX += step * Math.signum(dx)
            walkDist += step
            facingRight = dx > 0
        }
        detX = detX.coerceIn(12f, worldW - 12f)
        // camera follows, clamped to the street
        val want = (detX - viewW / 2f).coerceIn(0f, max(0f, (worldW - viewW).toFloat()))
        camX += (want - camX) * min(1f, dt * 4f)

        // traffic: a car crosses right to left now and then
        if (DebugVars.traffic.value) {
            if (carX.isNaN()) {
                carTimer -= dt
                if (carTimer <= 0f) carX = camX + viewW + 40f
            } else {
                carX -= 95f * dt
                if (carX + carBmp.width < camX - 120f) { carX = Float.NaN; carTimer = DebugVars.carEvery.value }
            }
        } else carX = Float.NaN

        // rain
        val camY = (worldH - viewH).toFloat()
        val want2 = (DebugVars.rain.value * 380 * (viewW * viewH) / (270f * 600f)).toInt()
        while (drops.size < want2) drops += newDrop(camY, true)
        while (drops.size > want2) drops.removeAt(drops.size - 1)
        val slant = DebugVars.rainAngle.value
        for (d in drops) {
            d.y += d.speed * dt
            d.x += d.speed * slant * dt
            if (d.y >= d.groundY) {
                if (d.groundY - camY > walkTop - 2 && rnd.nextFloat() < 0.5f) splashes += floatArrayOf(d.x, d.groundY, 0f)
                val n = newDrop(camY, false); d.x = n.x; d.y = n.y; d.len = n.len; d.speed = n.speed; d.groundY = n.groundY; d.a = n.a
            }
            if (d.x < -10) d.x += viewW + 20 else if (d.x > viewW + 10) d.x -= viewW + 20
        }
        splashes.removeAll { it[2] += dt; it[2] > 0.12f }

        // steam from manholes
        if (DebugVars.steam.value) {
            for (mx in manholes) if (rnd.nextFloat() < dt * 14f)
                puffs += Puff(mx + rnd.nextFloat() * 20f - 10f, manholeY.toFloat(), 2f + rnd.nextFloat() * 2f, 2.5f + rnd.nextFloat() * 2f)
        }
        val it = puffs.iterator()
        while (it.hasNext()) {
            val p = it.next()
            p.age += dt
            p.y -= (16f + p.r) * dt
            p.x += (kotlin.math.sin(time * 1.3f + p.y * 0.05f) * 6f + 3f) * dt
            p.r += 3.5f * dt
            if (p.age > p.life) it.remove()
        }

        // neon: mostly on, sometimes stutters
        if (DebugVars.neonFlicker.value) for (i in signs.indices) {
            if (time > signOffUntil[i] && rnd.nextFloat() < dt * 0.15f) signOffUntil[i] = time + 0.04f + rnd.nextFloat() * 0.25f
        }
    }

    private fun newDrop(camY: Float, anywhere: Boolean): Drop {
        // ground: where the drop lands, in view coords (sidewalk/road), or "behind" (falls past buildings)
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
    private val dstF = RectF()

    private fun render(screen: Canvas) {
        val b = buf ?: return
        val c = bc ?: return
        val camY = (worldH - viewH).toFloat()
        val cx = camX.roundToInt()
        val oy = -camY
        c.drawColor(Color.rgb(10, 6, 20))

        // sky + far skyline (parallax)
        if (DebugVars.parallax.value) {
            val ratio = if (worldW > viewW) ((far.width - viewW).coerceAtLeast(0)).toFloat() / (worldW - viewW) else 0f
            c.drawBitmap(far, -(camX * ratio).roundToInt().toFloat(), oy, pixelPaint)
        } else {
            var x = -(cx % far.width).toFloat()
            while (x < viewW) { c.drawBitmap(far, x, oy, pixelPaint); x += far.width }
        }
        // the street
        c.drawBitmap(near, -cx.toFloat(), oy, pixelPaint)

        // neon signs that are flickering off
        if (DebugVars.neonFlicker.value) {
            solid.color = Color.argb(215, 14, 12, 18)
            for (i in signs.indices) if (time < signOffUntil[i]) {
                val r = signs[i]
                c.drawRect((r.left - cx).toFloat(), r.top + oy, (r.right - cx).toFloat(), r.bottom + oy, solid)
            }
        }

        // steam (behind the detective, in front of the street)
        for (p in puffs) {
            val k = 1f - p.age / p.life
            solid.color = Color.argb((38 * k * min(1f, p.age * 3f)).toInt(), 225, 200, 235)
            val r = p.r
            c.drawRect((p.x - r - cx).roundToInt().toFloat(), (p.y - r + oy).roundToInt().toFloat(),
                (p.x + r - cx).roundToInt().toFloat(), (p.y + r + oy).roundToInt().toFloat(), solid)
        }

        // detective: shadow, then the solid sprite
        val px = (detX - cx).roundToInt()
        val py = (feetY + oy).roundToInt()
        solid.color = Color.argb(110, 0, 0, 0)
        c.drawOval(RectF(px - 11f, py - 1f, px + 11f, py + 3f), solid)
        val frame = if (moving) 2 + ((walkDist / 7f).toInt() % 6) else ((time / 0.9f).toInt() % 2)
        src.set(frame * spriteW, 0, (frame + 1) * spriteW, spriteH)
        val top = py - (spriteH - 2)
        dst.set(px - spriteW / 2, top, px + spriteW / 2, top + spriteH)
        if (!facingRight && moving) {
            c.save(); c.scale(-1f, 1f, px.toFloat(), 0f)
            c.drawBitmap(sheet, src, dst, pixelPaint)
            c.restore()
        } else c.drawBitmap(sheet, src, dst, pixelPaint)

        // car + headlight
        if (!carX.isNaN()) {
            val x = (carX - cx).roundToInt().toFloat()
            val y = carBottom + oy - carBmp.height
            c.drawBitmap(carBmp, x, y, pixelPaint)
            val hy = y + carBmp.height - 21
            glow.shader = RadialGradient(x - 30f, hy, 70f, Color.argb(120, 255, 240, 200), Color.TRANSPARENT, Shader.TileMode.CLAMP)
            c.drawOval(x - 110f, hy - 14f, x + 4f, hy + 20f, glow)
            glow.shader = RadialGradient(x + carBmp.width, hy, 26f, Color.argb(110, 255, 30, 40), Color.TRANSPARENT, Shader.TileMode.CLAMP)
            c.drawCircle(x + carBmp.width, hy, 26f, glow)
            glow.shader = null
        }

        // rain catches the light behind it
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

        if (DebugVars.vignette.value) c.drawRect(0f, 0f, viewW.toFloat(), viewH.toFloat(), vignettePaint)

        // blow it up to the screen
        dst.set(0, 0, screen.width, screen.height)
        screen.drawBitmap(b, null, dst, pixelPaint)

        if (DebugVars.showTouches.value) synchronized(touches) {
            for ((x, y) in touches.values) screen.drawCircle(x, y, screen.height / 30f, touchPaint)
        }
        if (DebugVars.showFps.value) {
            hud.textSize = screen.height / 60f
            screen.drawText("FPS %.0f  x%.1f  v%s  x=%d".format(fps, DebugVars.timeScale.value, BuildConfig.VERSION_NAME, detX.toInt()),
                16f, hud.textSize + 12f, hud)
        }
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        synchronized(touches) {
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN, MotionEvent.ACTION_MOVE ->
                    for (i in 0 until e.pointerCount) touches[e.getPointerId(i)] = e.getX(i) to e.getY(i)
                MotionEvent.ACTION_POINTER_UP -> touches.remove(e.getPointerId(e.actionIndex))
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> touches.clear()
            }
        }
        if (e.actionMasked == MotionEvent.ACTION_DOWN || e.actionMasked == MotionEvent.ACTION_MOVE) {
            targetX = (camX + e.x / screenScale).coerceIn(12f, worldW - 12f)
        }
        return true
    }
}
