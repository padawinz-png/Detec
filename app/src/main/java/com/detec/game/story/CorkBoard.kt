package com.detec.game.story

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.graphics.*
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.detec.game.ui.Noir
import com.detec.game.ui.Noir.dpi
import com.detec.game.ui.Noir.px
import java.util.Random
import kotlin.math.max
import kotlin.math.min

// ---------------------------------------------------------------- what the board shows (pure data)

class BoardPerson(val name: String, val role: String, val sprite: Int, val unknown: Boolean)
class BoardClue(val id: String, val title: String, val text: String, val isNew: Boolean)
class BoardEntry(val at: String, val text: String)

/** Everything on the board, worked out from the case file and what the player has found. Works for any case. */
class BoardModel(
    val number: Int, val title: String, val kind: String, val closed: Boolean, val endingName: String?,
    val cluesFound: Int, val cluesTotal: Int,
    val people: List<BoardPerson>, val clues: List<BoardClue>, val timelineTitle: String, val timeline: List<BoardEntry>,
)

fun CaseEngine.boardModel(): BoardModel {
    val f = visibleFlags()
    val people = metPeople().filter { it.id != "you" }.map { BoardPerson(it.name, it.role, it.sprite, false) } +
        def.board.unknowns.filter { it.requires.met(f) && !(!it.until.isEmpty && it.until.met(f)) }.map { BoardPerson(it.name, "Who is he?", 0, true) }
    val found = clues()
    return BoardModel(
        def.number, def.title, def.kind, state.has("ended"), def.endings[state.endingId]?.name,
        found.size, def.clues.size, people,
        found.map { BoardClue(it.id, it.title, it.text, !state.has("seen:${it.id}")) },
        def.board.timelineTitle, def.board.events.filter { it.requires.met(f) }.map { BoardEntry(it.at, it.text) },
    )
}

// ---------------------------------------------------------------- the dialog

object CorkBoard {
    fun show(a: Activity, model: BoardModel, buttons: List<View>, onClose: () -> Unit): Dialog {
        val d = Dialog(a, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        d.requestWindowFeature(Window.FEATURE_NO_TITLE)
        val root = FrameLayout(a)
        val board = CorkBoardView(a, model)
        root.addView(ScrollView(a).apply { isFillViewport = true; isVerticalScrollBarEnabled = false; addView(board, ViewGroup.LayoutParams(-1, -2)) }, FrameLayout.LayoutParams(-1, -1))
        root.addView(BoardLight(a), FrameLayout.LayoutParams(-1, -1))
        val bar = LinearLayout(a).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.END
            setPadding(a.dpi(18), a.dpi(26), a.dpi(18), a.dpi(20))
            background = android.graphics.drawable.GradientDrawable(android.graphics.drawable.GradientDrawable.Orientation.BOTTOM_TOP,
                intArrayOf(Color.argb(235, 12, 8, 16), Color.TRANSPARENT))
        }
        buttons.forEach { bar.addView(it, LinearLayout.LayoutParams(-2, -2).apply { marginStart = a.dpi(10) }) }
        root.addView(bar, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM))
        root.addView(TextView(a).apply {
            text = "✕"; setTextColor(Color.rgb(232, 216, 176)); textSize = 20f; gravity = Gravity.CENTER; typeface = Typeface.DEFAULT_BOLD
            background = Noir.rounded(Color.rgb(36, 22, 8), a.px(4f), Color.rgb(107, 74, 42), a.dpi(2))
            setOnClickListener { d.dismiss() }
        }, FrameLayout.LayoutParams(a.dpi(40), a.dpi(40), Gravity.TOP or Gravity.END).apply { setMargins(0, a.dpi(20), a.dpi(20), 0) })
        d.setContentView(root)
        d.setOnDismissListener { onClose() }
        d.show()
        d.window?.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        return d
    }

}

/** Fixed on top of the scrolling board: the wooden frame and the dim, warm office light. */
private class BoardLight(c: Context) : View(c) {
    private val p = Paint(Paint.ANTI_ALIAS_FLAG)
    init { isClickable = false; isFocusable = false }
    override fun onDraw(c: Canvas) {
        val w = width.toFloat(); val h = height.toFloat()
        p.shader = RadialGradient(w * 0.45f, h * 0.18f, max(w, h) * 0.85f, intArrayOf(Color.argb(40, 255, 190, 110), Color.argb(70, 14, 12, 22), Color.argb(175, 6, 5, 9)), floatArrayOf(0f, 0.45f, 1f), Shader.TileMode.CLAMP)
        c.drawRect(0f, 0f, w, h, p); p.shader = null
        val t = context.dpi(12).toFloat()
        p.style = Paint.Style.STROKE; p.strokeWidth = t * 2; p.color = Color.rgb(59, 36, 19)
        c.drawRect(0f, 0f, w, h, p)
        p.strokeWidth = context.dpi(2).toFloat(); p.color = Color.rgb(30, 18, 9)
        c.drawRect(t * 2, t * 2, w - t * 2, h - t * 2, p)
        p.style = Paint.Style.FILL
    }
}

// ---------------------------------------------------------------- the board itself

private enum class PaperKind { LINED, INDEX, TORN, SLIP, FOLD, PLAIN }
private enum class Fix { PIN_RED, PIN_BLUE, PIN_YELLOW, CORNERS_MASK, CORNERS_CLEAR, CORNERS_YELLOW, DIAG_YELLOW, TOP_GREY, CLIP }
private enum class TapeKind { MASK, CLEAR, YELLOW, GREY }

class CorkBoardView(c: Context, private val m: BoardModel) : View(c) {
    private val d = resources.displayMetrics.density
    private fun dp(v: Float) = v * d
    private val npcs: Bitmap? = try { c.assets.open("npcs.png").use { BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inScaled = false }) } } catch (e: Exception) { null }
    private val sprW = 32; private val sprH = 80

    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val sprite = Paint().apply { isFilterBitmap = false; isAntiAlias = false }
    private fun tp(size: Float, color: Int, bold: Boolean = false, serif: Boolean = false) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        textSize = size * d; this.color = color
        typeface = if (serif) Typeface.create(Typeface.SERIF, if (bold) Typeface.BOLD else Typeface.NORMAL)
        else Typeface.create(Typeface.MONOSPACE, if (bold) Typeface.BOLD else Typeface.NORMAL)
    }
    private val ink = Color.rgb(43, 36, 24)
    private val red = Color.rgb(179, 23, 13)

    private val cork: Paint = run {
        val s = 160
        val b = Bitmap.createBitmap(s, s, Bitmap.Config.ARGB_8888)
        val cv = Canvas(b); val r = Random(7); val p = Paint(Paint.ANTI_ALIAS_FLAG)
        cv.drawColor(Color.rgb(168, 118, 64))
        repeat(420) {
            val x = r.nextFloat() * s; val y = r.nextFloat() * s; val rad = 0.8f + r.nextFloat() * 2.4f
            p.color = if (r.nextBoolean()) Color.argb(70 + r.nextInt(60), 70, 38, 14) else Color.argb(50 + r.nextInt(50), 232, 190, 130)
            for (ox in intArrayOf(-s, 0, s)) for (oy in intArrayOf(-s, 0, s)) cv.drawCircle(x + ox, y + oy, rad, p)
        }
        Paint().apply { shader = BitmapShader(b, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT) }
    }

    /** One thing laid out on the board, drawn around its own centre so it can be tilted. */
    private class Item(val x: Float, val y: Float, val w: Float, val h: Float, val rot: Float, val draw: Canvas.(Item) -> Unit)
    private var items: List<Item> = emptyList()
    private var laidOutWidth = -1
    private var totalH = 0f

    private fun hash(s: String) = (s.hashCode() and 0x7fffffff)

    override fun onMeasure(wSpec: Int, hSpec: Int) {
        val w = MeasureSpec.getSize(wSpec)
        if (w != laidOutWidth) layout(w.toFloat())
        val minH = MeasureSpec.getSize(hSpec)
        setMeasuredDimension(w, max(totalH.toInt(), if (MeasureSpec.getMode(hSpec) == MeasureSpec.UNSPECIFIED) 0 else minH))
    }

    override fun onDraw(c: Canvas) {
        c.drawRect(0f, 0f, width.toFloat(), height.toFloat(), cork)
        for (it in items) {
            c.save(); c.rotate(it.rot, it.x + it.w / 2, it.y + it.h / 2)
            it.draw(c, it); c.restore()
        }
    }

    // ------------------------------------------------------------ layout
    private fun layout(w: Float) {
        laidOutWidth = w.toInt()
        val out = ArrayList<Item>()
        val mg = dp(20f)
        var y = dp(34f)

        // header: notebook page with the case name, and an OPEN / CLOSED slip taped on it
        val hw = min(w - mg * 2 - dp(56f), dp(340f))
        val tTitle = text("CASE ${"%02d".format(m.number)} · ${m.title.uppercase()}", tp(15f, ink, true), hw - dp(66f))
        val tKind = text(m.kind + if (m.closed && m.endingName != null) " · ${m.endingName}" else "", tp(12f, ink), hw - dp(66f))
        val tCount = text("Clues pinned: ${m.cluesFound} of ${m.cluesTotal}", tp(12f, ink), hw - dp(66f))
        val hh = dp(22f) + tTitle.height + tKind.height + tCount.height + dp(10f)
        out += Item(mg, y, hw, hh, -1f) { paper(this, it, PaperKind.LINED, Color.rgb(244, 240, 226), "case"); textAt(this, tTitle, it.x + dp(58f), it.y + dp(10f)); textAt(this, tKind, it.x + dp(58f), it.y + dp(10f) + tTitle.height); textAt(this, tCount, it.x + dp(58f), it.y + dp(10f) + tTitle.height + tKind.height); fixing(this, it, Fix.PIN_RED, "case") }
        val label = if (m.closed) "CLOSED" else "OPEN"
        val lp = tp(20f, red, true).apply { letterSpacing = 0.15f }
        val lw = lp.measureText(label) + dp(24f)
        val sx = mg + hw - lw - dp(8f); val sy = y + hh - dp(8f)
        out += Item(sx, sy, lw, dp(40f), -5f) { paper(this, it, PaperKind.PLAIN, Color.rgb(244, 239, 224), "status"); drawText(label, it.x + dp(12f), it.y + dp(27f), lp); tape(this, it.x + it.w * 0.2f, it.y - dp(6f), dp(58f), dp(18f), -4f, TapeKind.MASK, 3) }
        y += hh + dp(56f)

        // people: a polaroid with a note under it
        if (m.people.isNotEmpty()) {
            val cols = (w / dp(112f)).toInt().coerceIn(2, 6)
            val cell = (w - mg * 2) / cols
            val pw = min(cell - dp(14f), dp(126f))
            var col = 0; var rowH = 0f
            for (p in m.people) {
                val photoW = pw - dp(14f); val photoH = photoW * 1.18f
                val nameP = tp(13f, ink, true, true)
                val ph = dp(8f) + photoH + dp(30f)
                val note = text(p.role, tp(11.5f, ink), pw - dp(18f))
                val nh = note.height + dp(38f)
                val cx = mg + col * cell + (cell - pw) / 2
                val r = rnd(p.name)
                val tilt = (r.nextFloat() - 0.5f) * 6f
                val fix = pickFix(p.name, photo = true)
                out += Item(cx, y + r.nextFloat() * dp(10f), pw, ph, tilt) { photo(this, it, p, photoW, photoH, nameP); fixing(this, it, fix, p.name) }
                out += Item(cx + dp(2f), y + ph + dp(12f), pw, nh, -tilt * 0.6f) { paper(this, it, PaperKind.INDEX, Color.rgb(228, 220, 194), p.name + "n"); textAt(this, note, it.x + dp(9f), it.y + dp(26f)); if (fix == Fix.PIN_RED || fix == Fix.PIN_BLUE) fixing(this, it, Fix.PIN_YELLOW, p.name + "n") }
                rowH = max(rowH, ph + dp(12f) + nh + dp(22f))
                if (++col == cols) { col = 0; y += rowH; rowH = 0f }
            }
            if (col != 0) y += rowH
            y += dp(14f)
        }

        // clues: masonry of paper notes
        val ccols = if (w < dp(560f)) 2 else (w / dp(250f)).toInt().coerceIn(3, 5)
        val cw = (w - mg * 2) / ccols
        val colY = FloatArray(ccols) { y }
        if (m.clues.isEmpty()) {
            val t = text("Nothing pinned yet. Look around, talk to people. Whatever you learn goes up here.", tp(13f, ink), min(w - mg * 2, dp(280f)) - dp(24f))
            out += Item(mg + dp(10f), y, min(w - mg * 2, dp(280f)), t.height + dp(30f), -1.5f) { paper(this, it, PaperKind.TORN, Color.rgb(241, 231, 200), "empty"); textAt(this, t, it.x + dp(12f), it.y + dp(18f)); fixing(this, it, Fix.PIN_YELLOW, "empty") }
            colY[0] = y + t.height + dp(60f)
        }
        for (cl in m.clues) {
            val k = hash(cl.id); val r = rnd(cl.id)
            val kind = listOf(PaperKind.INDEX, PaperKind.TORN, PaperKind.SLIP, PaperKind.FOLD, PaperKind.INDEX, PaperKind.PLAIN)[k % 6]
            val color = if (kind == PaperKind.SLIP) Color.rgb(232, 220, 176) else if (k % 7 == 3) Color.rgb(207, 224, 208) else Color.rgb(241, 231, 200)
            val itemW = cw - dp(16f)
            val tTitle2 = text(cl.title.uppercase(), tp(12f, ink, true), itemW - dp(24f))
            val tText = text(cl.text, tp(12f, ink), itemW - dp(24f))
            val top = if (kind == PaperKind.INDEX) dp(30f) else dp(14f)
            val h = top + tTitle2.height + dp(8f) + tText.height + dp(20f)
            val ci = colY.indices.minByOrNull { colY[it] }!!
            val x = mg + ci * cw + dp(8f) + (r.nextFloat() - 0.5f) * dp(8f)
            val tilt = (r.nextFloat() - 0.5f) * 5f
            val fix = pickFix(cl.id, photo = false)
            out += Item(x, colY[ci] + dp(10f), itemW, h, tilt) {
                paper(this, it, kind, color, cl.id)
                val ty = it.y + top
                textAt(this, tTitle2, it.x + dp(12f), ty)
                fill.color = Color.argb(110, 90, 70, 30); drawRect(it.x + dp(12f), ty + tTitle2.height + dp(3f), it.x + it.w - dp(12f), ty + tTitle2.height + dp(4f), fill)
                textAt(this, tText, it.x + dp(12f), ty + tTitle2.height + dp(8f))
                fixing(this, it, fix, cl.id)
                if (cl.isNew) newTag(this, it)
            }
            colY[ci] += h + dp(34f)
        }
        y = colY.max() + dp(10f)

        // timeline: a long page of notebook paper
        if (m.timeline.isNotEmpty()) {
            val tw = w - mg * 2
            val rowH = dp(42f)
            val th = dp(52f) + rowH * m.timeline.size + dp(14f)
            val dots = intArrayOf(Color.rgb(176, 24, 14), Color.rgb(166, 124, 0), Color.rgb(166, 124, 0), Color.rgb(176, 24, 14), Color.rgb(42, 98, 192))
            out += Item(mg, y, tw, th, 0.4f) {
                paper(this, it, PaperKind.LINED, Color.rgb(241, 231, 200), "timeline")
                drawText(m.timelineTitle.uppercase(), it.x + dp(60f), it.y + dp(32f), tp(13f, ink, true))
                val tx = it.x + dp(62f)
                stroke.color = Color.rgb(138, 122, 80); stroke.strokeWidth = dp(2.5f)
                drawLine(tx, it.y + dp(58f), tx, it.y + dp(52f) + rowH * m.timeline.size - dp(10f), stroke)
                m.timeline.forEachIndexed { i, e ->
                    val cy = it.y + dp(58f) + rowH * i
                    fill.color = Color.argb(70, 0, 0, 0); drawCircle(tx + dp(1.5f), cy + dp(2f), dp(7f), fill)
                    fill.color = dots[i % dots.size]; drawCircle(tx, cy, dp(7f), fill)
                    val at = tp(13f, dots[i % dots.size], true)
                    drawText(e.at, tx + dp(18f), cy + dp(5f), at)
                    val ex = tx + dp(18f) + at.measureText("Wed AM") + dp(12f); val ep = tp(13f, ink)
                    val room = it.x + it.w - dp(14f) - ex
                    if (ep.measureText(e.text) > room) ep.textSize *= room / ep.measureText(e.text)
                    drawText(e.text, ex, cy + dp(5f), ep)
                }
                fixing(this, it, Fix.PIN_RED, "timeline")
            }
            y += th
        }
        totalH = y + dp(110f)   // room under the last note for the buttons
        items = out
    }

    // ------------------------------------------------------------ pieces
    private fun rnd(key: String) = Random(hash(key).toLong())
    private fun text(s: String, p: TextPaint, width: Float): StaticLayout =
        StaticLayout.Builder.obtain(s, 0, s.length, p, max(width.toInt(), 10)).setAlignment(Layout.Alignment.ALIGN_NORMAL).setLineSpacing(0f, 1.1f).build()
    private fun textAt(c: Canvas, l: StaticLayout, x: Float, y: Float) { c.save(); c.translate(x, y); l.draw(c); c.restore() }

    private fun pickFix(key: String, photo: Boolean): Fix {
        val opts = if (photo) listOf(Fix.PIN_RED, Fix.PIN_RED, Fix.CORNERS_MASK, Fix.PIN_BLUE, Fix.CORNERS_CLEAR)
        else listOf(Fix.PIN_RED, Fix.DIAG_YELLOW, Fix.PIN_BLUE, Fix.TOP_GREY, Fix.CORNERS_CLEAR, Fix.CLIP, Fix.PIN_RED, Fix.CORNERS_MASK, Fix.PIN_YELLOW)
        return opts[hash("fix$key") % opts.size]
    }

    /** Soft shadow made from a few stacked, offset, translucent copies so no software layer is needed. */
    private fun shadow(c: Canvas, path: Path) {
        for (i in 1..4) { fill.color = Color.argb(34, 0, 0, 0); c.save(); c.translate(dp(1.2f) * i, dp(2.4f) * i); c.drawPath(path, fill); c.restore() }
    }

    private fun paperPath(it: Item, kind: PaperKind, key: String): Path {
        val r = rnd("edge$key")
        val x = it.x; val y = it.y; val w = it.w; val h = it.h
        val p = Path()
        fun jitter(a: Float) = (r.nextFloat() - 0.5f) * a
        when (kind) {
            PaperKind.TORN -> {
                p.moveTo(x, y + dp(3f))
                var cx = x
                while (cx < x + w) { cx += dp(10f) + r.nextFloat() * dp(10f); p.lineTo(min(cx, x + w), y + jitter(dp(5f)) + dp(2f)) }
                p.lineTo(x + w, y + h); p.lineTo(x, y + h); p.close()
            }
            PaperKind.SLIP -> {
                p.moveTo(x, y); p.lineTo(x + w, y); p.lineTo(x + w, y + h - dp(8f))
                var cx = x + w; var up = false
                while (cx > x) { cx = max(cx - dp(9f), x); p.lineTo(cx, y + h - if (up) dp(8f) else 0f); up = !up }
                p.close()
            }
            PaperKind.LINED -> {
                p.moveTo(x, y + dp(2f)); p.lineTo(x + dp(18f), y); p.lineTo(x + w, y + dp(2f)); p.lineTo(x + w - dp(2f), y + h); p.lineTo(x + w * 0.5f, y + h - dp(2f)); p.lineTo(x, y + h); p.close()
            }
            PaperKind.FOLD -> {
                val f = dp(20f)
                p.moveTo(x, y); p.lineTo(x + w, y); p.lineTo(x + w, y + h - f); p.lineTo(x + w - f, y + h); p.lineTo(x, y + h); p.close()
            }
            else -> p.addRect(x, y, x + w, y + h, Path.Direction.CW)
        }
        return p
    }

    private fun paper(c: Canvas, it: Item, kind: PaperKind, color: Int, key: String) {
        val path = paperPath(it, kind, key)
        shadow(c, path)
        fill.color = color; c.drawPath(path, fill)
        // paper grain and a faint age gradient
        fill.shader = LinearGradient(it.x, it.y, it.x + it.w, it.y + it.h, Color.argb(70, 255, 255, 255), Color.argb(45, 90, 60, 20), Shader.TileMode.CLAMP)
        c.drawPath(path, fill); fill.shader = null
        c.save(); c.clipPath(path)
        when (kind) {
            PaperKind.LINED -> {
                stroke.strokeWidth = dp(1f); stroke.color = Color.argb(115, 70, 110, 180)
                var ly = it.y + dp(22f); while (ly < it.y + it.h) { c.drawLine(it.x, ly, it.x + it.w, ly, stroke); ly += dp(21f) }
                stroke.strokeWidth = dp(1.5f); stroke.color = Color.argb(150, 200, 40, 40); c.drawLine(it.x + dp(50f), it.y, it.x + dp(50f), it.y + it.h, stroke)
            }
            PaperKind.INDEX -> {
                stroke.strokeWidth = dp(1f); stroke.color = Color.argb(100, 70, 110, 180)
                var ly = it.y + dp(40f); while (ly < it.y + it.h) { c.drawLine(it.x, ly, it.x + it.w, ly, stroke); ly += dp(17f) }
                stroke.strokeWidth = dp(1.5f); stroke.color = Color.argb(180, 200, 40, 40); c.drawLine(it.x, it.y + dp(22f), it.x + it.w, it.y + dp(22f), stroke)
            }
            else -> {}
        }
        c.restore()
        if (kind == PaperKind.FOLD) {
            val f = dp(20f)
            val tri = Path().apply { moveTo(it.x + it.w, it.y + it.h - f); lineTo(it.x + it.w - f, it.y + it.h); lineTo(it.x + it.w - f, it.y + it.h - f); close() }
            fill.color = Color.argb(120, 0, 0, 0); c.save(); c.translate(-dp(1f), -dp(1f)); c.drawPath(tri, fill); c.restore()
            fill.color = Color.rgb(205, 190, 150); c.drawPath(tri, fill)
        }
    }

    private fun photo(c: Canvas, it: Item, p: BoardPerson, photoW: Float, photoH: Float, nameP: TextPaint) {
        val path = paperPath(it, PaperKind.PLAIN, p.name)
        shadow(c, path)
        fill.color = Color.rgb(238, 232, 214); c.drawPath(path, fill)
        fill.shader = LinearGradient(it.x, it.y, it.x + it.w, it.y + it.h, Color.argb(60, 255, 255, 255), Color.argb(60, 90, 60, 20), Shader.TileMode.CLAMP)
        c.drawPath(path, fill); fill.shader = null
        val px = it.x + (it.w - photoW) / 2; val py = it.y + dp(8f)
        val box = RectF(px, py, px + photoW, py + photoH)
        fill.color = Color.rgb(91, 100, 112); c.drawRect(box, fill)
        if (p.unknown) {
            val q = tp(46f, Color.rgb(40, 40, 52), true, true)
            c.drawText("?", box.centerX() - q.measureText("?") / 2, box.centerY() + dp(16f), q)
        } else if (npcs != null) {
            val rows = (photoH / photoW * sprW).toInt()
            val src = Rect(0, p.sprite * sprH, sprW, p.sprite * sprH + rows)
            sprite.colorFilter = ColorMatrixColorFilter(ColorMatrix().apply { setSaturation(0.8f) })
            c.drawBitmap(npcs, src, box, sprite)
        }
        fill.shader = RadialGradient(box.centerX(), box.centerY(), photoW * 0.9f, Color.TRANSPARENT, Color.argb(90, 0, 0, 0), Shader.TileMode.CLAMP)
        c.drawRect(box, fill); fill.shader = null
        fill.color = Color.argb(30, 255, 255, 255); c.drawRect(box.left, box.top, box.right, box.top + photoH * 0.4f, fill)
        val nw = nameP.measureText(p.name)
        if (nw > it.w - dp(8f)) nameP.textSize *= (it.w - dp(8f)) / nw
        c.drawText(p.name, it.x + (it.w - nameP.measureText(p.name)) / 2, py + photoH + dp(20f), nameP)
    }

    private fun newTag(c: Canvas, it: Item) {
        val p = tp(10f, Color.WHITE, true)
        val w = p.measureText("NEW") + dp(10f)
        val r = RectF(it.x + it.w - w + dp(8f), it.y - dp(9f), it.x + it.w + dp(8f), it.y + dp(9f))
        fill.color = Color.argb(90, 0, 0, 0); c.drawRoundRect(RectF(r).apply { offset(dp(1f), dp(2f)) }, dp(9f), dp(9f), fill)
        fill.color = Color.rgb(192, 38, 27); c.drawRoundRect(r, dp(9f), dp(9f), fill)
        c.drawText("NEW", r.left + dp(5f), r.bottom - dp(5.5f), p)
    }

    // ------------------------------------------------------------ pins and tape
    private fun fixing(c: Canvas, it: Item, f: Fix, key: String) {
        val r = rnd("fx$key")
        when (f) {
            Fix.PIN_RED -> pin(c, it.x + it.w / 2 + (r.nextFloat() - 0.5f) * it.w * 0.3f, it.y + dp(4f), Color.rgb(192, 38, 27))
            Fix.PIN_BLUE -> pin(c, it.x + it.w / 2 + (r.nextFloat() - 0.5f) * it.w * 0.3f, it.y + dp(4f), Color.rgb(42, 98, 192))
            Fix.PIN_YELLOW -> pin(c, it.x + it.w / 2, it.y + dp(4f), Color.rgb(211, 164, 0))
            Fix.CORNERS_MASK -> { tape(c, it.x - dp(16f), it.y - dp(4f), dp(70f), dp(21f), -38f, TapeKind.MASK, 1); tape(c, it.x + it.w - dp(50f), it.y - dp(3f), dp(58f), dp(20f), 34f, TapeKind.MASK, 2) }
            Fix.CORNERS_CLEAR -> { tape(c, it.x - dp(12f), it.y - dp(6f), dp(54f), dp(24f), -25f, TapeKind.CLEAR, 1); tape(c, it.x + it.w - dp(40f), it.y - dp(8f), dp(54f), dp(24f), 50f, TapeKind.CLEAR, 2) }
            Fix.CORNERS_YELLOW -> { tape(c, it.x - dp(14f), it.y - dp(4f), dp(60f), dp(20f), -40f, TapeKind.YELLOW, 3); tape(c, it.x + it.w - dp(46f), it.y - dp(4f), dp(60f), dp(20f), 40f, TapeKind.YELLOW, 1) }
            Fix.DIAG_YELLOW -> { tape(c, it.x - dp(16f), it.y - dp(4f), dp(66f), dp(20f), -42f, TapeKind.YELLOW, 3); tape(c, it.x + it.w - dp(48f), it.y + it.h - dp(14f), dp(66f), dp(20f), -40f, TapeKind.YELLOW, 1) }
            Fix.TOP_GREY -> tape(c, it.x + it.w * 0.18f, it.y - dp(9f), dp(86f), dp(22f), 3f, TapeKind.GREY, 1)
            Fix.CLIP -> { stroke.color = Color.rgb(154, 160, 168); stroke.strokeWidth = dp(2.4f); val cx = it.x + it.w * 0.72f
                c.drawRoundRect(RectF(cx, it.y - dp(14f), cx + dp(12f), it.y + dp(26f)), dp(6f), dp(6f), stroke)
                c.drawRoundRect(RectF(cx + dp(3f), it.y - dp(8f), cx + dp(9f), it.y + dp(18f)), dp(3f), dp(3f), stroke) }
        }
    }

    private fun pin(c: Canvas, x: Float, y: Float, color: Int) {
        fill.color = Color.argb(110, 0, 0, 0); c.drawCircle(x + dp(2.5f), y + dp(3.5f), dp(7.5f), fill)
        fill.shader = RadialGradient(x - dp(2.5f), y - dp(3f), dp(10f), intArrayOf(Color.argb(255, 255, 255, 255), color, Color.rgb(Color.red(color) / 3, Color.green(color) / 3, Color.blue(color) / 3)), floatArrayOf(0f, 0.45f, 1f), Shader.TileMode.CLAMP)
        c.drawCircle(x, y, dp(8f), fill); fill.shader = null
    }

    /** A strip of tape with ripped left and right ends; [variant] changes how it is torn. */
    private fun tape(c: Canvas, x: Float, y: Float, w: Float, h: Float, rot: Float, kind: TapeKind, variant: Int) {
        c.save(); c.rotate(rot, x + w / 2, y + h / 2)
        val r = Random((variant * 977 + (x * 13).toInt()).toLong())
        val path = Path()
        val steps = 4
        path.moveTo(x + r.nextFloat() * dp(5f), y)
        path.lineTo(x + w - r.nextFloat() * dp(6f), y)
        for (i in 1..steps) path.lineTo(x + w - (if (i % 2 == 0) 0f else dp(2f) + r.nextFloat() * dp(5f)), y + h * i / (steps + 1))
        path.lineTo(x + w - r.nextFloat() * dp(5f), y + h)
        path.lineTo(x + r.nextFloat() * dp(5f), y + h)
        for (i in steps downTo 1) path.lineTo(x + (if (i % 2 == 0) 0f else dp(2f) + r.nextFloat() * dp(5f)), y + h * i / (steps + 1))
        path.close()
        fill.color = Color.argb(80, 0, 0, 0); c.save(); c.translate(0f, dp(1.5f)); c.drawPath(path, fill); c.restore()
        when (kind) {
            TapeKind.MASK -> fill.color = Color.argb(225, 214, 192, 135)
            TapeKind.CLEAR -> fill.color = Color.argb(110, 235, 242, 248)
            TapeKind.YELLOW -> fill.color = Color.argb(212, 232, 200, 56)
            TapeKind.GREY -> fill.color = Color.argb(235, 122, 127, 132)
        }
        c.drawPath(path, fill)
        if (kind == TapeKind.GREY) { c.save(); c.clipPath(path); stroke.color = Color.argb(70, 0, 0, 0); stroke.strokeWidth = dp(1.5f); var tx = x; while (tx < x + w) { c.drawLine(tx, y, tx, y + h, stroke); tx += dp(4f) }; c.restore() }
        c.restore()
    }
}
