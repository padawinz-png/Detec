package com.detec.game

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import com.detec.game.debug.DebugVars

/**
 * Empty game surface with a running game loop. The visual theme comes later,
 * once a concept is picked; for now it only draws debug overlays.
 */
class GameView(context: Context) : SurfaceView(context), SurfaceHolder.Callback {
    @Volatile private var running = false
    private var thread: Thread? = null

    private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(216, 200, 168); typeface = Typeface.SERIF; textAlign = Paint.Align.CENTER
    }
    private val sub = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(110, 110, 115); textAlign = Paint.Align.CENTER
    }
    private val hud = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.GREEN; typeface = Typeface.MONOSPACE }
    private val boxPaint = Paint().apply { color = Color.rgb(200, 40, 40) }
    private val touchPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(140, 80, 200, 255) }

    private val touches = HashMap<Int, Pair<Float, Float>>()
    private var boxX = 100f; private var boxY = 100f
    private var boxDx = 1f; private var boxDy = 0.7f
    private var fps = 0f

    init { holder.addCallback(this) }

    override fun surfaceCreated(h: SurfaceHolder) {
        running = true
        thread = Thread(::loop, "game-loop").also { it.start() }
    }

    override fun surfaceChanged(h: SurfaceHolder, f: Int, w: Int, ht: Int) {}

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
            update(realDt.coerceAtMost(0.1f) * DebugVars.timeScale.value)
            val c = holder.lockCanvas() ?: continue
            try { drawGame(c) } finally { holder.unlockCanvasAndPost(c) }
        }
    }

    private fun update(dt: Float) {
        if (DebugVars.testBox.value) {
            val s = DebugVars.testBoxSpeed.value * dt
            boxX += boxDx * s; boxY += boxDy * s
            val size = height / 12f
            if (boxX < 0 || boxX + size > width) { boxDx = -boxDx; boxX = boxX.coerceIn(0f, width - size) }
            if (boxY < 0 || boxY + size > height) { boxDy = -boxDy; boxY = boxY.coerceIn(0f, height - size) }
        }
    }

    private fun drawGame(c: Canvas) {
        c.drawColor(Color.BLACK)
        val h = height.toFloat()
        text.textSize = h / 7f
        sub.textSize = h / 26f
        c.drawText("DETEC", width / 2f, h / 2f, text)
        c.drawText("Theme pending: pick a concept", width / 2f, h / 2f + h / 12f, sub)
        if (DebugVars.testBox.value) {
            val size = h / 12f
            c.drawRect(boxX, boxY, boxX + size, boxY + size, boxPaint)
        }
        if (DebugVars.showTouches.value) synchronized(touches) {
            for ((x, y) in touches.values) c.drawCircle(x, y, h / 14f, touchPaint)
        }
        if (DebugVars.showFps.value) {
            hud.textSize = h / 30f
            c.drawText("FPS %.0f  x%.1f  v%s".format(fps, DebugVars.timeScale.value, BuildConfig.VERSION_NAME),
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
        return true
    }
}
