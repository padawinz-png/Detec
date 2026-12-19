package com.detec.game.story

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.detec.game.GameView
import com.detec.game.ui.Noir
import com.detec.game.ui.Noir.dpi
import com.detec.game.ui.Noir.px
import com.detec.game.ui.NoirWindow

/**
 * Everything the player sees of the story, laid over the game: dialogue, interviews, choices, clue toasts,
 * the objective chip, the stakeout panel, the case file and the ending card. Implements [StoryPort], so the
 * engine never touches a View.
 */
class StoryUi(private val a: Activity, private val root: FrameLayout, private val game: GameView, private val manager: CaseManager) : StoryPort {
    private val h = Handler(Looper.getMainLooper())
    private val engine get() = manager.engine

    /** Taps on the dim layer that carries a modal: dialogue advances, others ignore. */
    private val layer = FrameLayout(a).apply { visibility = View.GONE; setBackgroundColor(Color.argb(0, 0, 0, 0)); isClickable = true }
    private val objective = Noir.text(a, "", 12f, Noir.TEXT).apply {
        setPadding(a.dpi(12), a.dpi(7), a.dpi(12), a.dpi(7))
        background = Noir.rounded(Color.argb(200, 16, 12, 24), a.px(10f), Color.argb(160, 42, 224, 255), a.dpi(1))
        setOnClickListener { if (!game.uiBusy) openCaseFile() }
    }
    private val toastView = Noir.text(a, "", 14f, Noir.AMBER, bold = true).apply {
        gravity = Gravity.CENTER; visibility = View.GONE
        setPadding(a.dpi(16), a.dpi(9), a.dpi(16), a.dpi(9))
        background = Noir.rounded(Color.argb(225, 20, 15, 30), a.px(12f), Noir.AMBER, a.dpi(1))
    }
    private val banner = Noir.text(a, "", 22f, Color.rgb(255, 226, 244), bold = true, serif = true).apply {
        gravity = Gravity.CENTER; visibility = View.GONE; letterSpacing = 0.12f
        setShadowLayer(a.px(12f), 0f, 0f, Noir.PINK)
    }

    init {
        engine.port = this
        root.addView(layer, FrameLayout.LayoutParams(-1, -1))
        root.addView(objective, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.START).apply { setMargins(a.dpi(12), a.dpi(14), a.dpi(12), 0) })
        root.addView(toastView, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply { topMargin = a.dpi(70) })
        root.addView(banner, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply { topMargin = a.dpi(130) })
        game.story = engine
        game.onHotspot = { hs -> engine.interact(hs) { finishScript() } }
        game.onLocation = { id -> showBanner(engine.def.locations[id]?.name ?: id) }
        refresh()
    }

    // ------------------------------------------------------------ entry points
    fun begin() { game.uiBusy = true; engine.start { finishScript() } }

    fun openCaseFile() { game.uiBusy = true; caseFile { finishScript() } }

    /** Switch to a different case: rewires the game and the overlay. */
    fun switchCase(l: CaseListing) {
        manager.activate(l, this)
        game.story = manager.engine
        refresh()
        begin()
    }

    // ------------------------------------------------------------ debug menu hooks
    fun debugRestart() { manager.restartActive(); refresh(); begin() }

    fun debugGrant(includeFinal: Boolean) {
        engine.def.clues.keys.filter { includeFinal || it != "kwok_swap" }.forEach { engine.state.addClue(it) }
        engine.def.characters.keys.forEach { engine.state.set("met_$it") }
        refresh()
        if (includeFinal) openCaseFile()
    }

    fun debugWipe() { manager.progress.reset(); manager.restartActive(); refresh(); begin() }

    private fun finishScript() { game.uiBusy = false; refresh() }

    fun refresh() {
        val o = engine.objective()
        objective.text = if (engine.state.has("ended")) "▸ Case closed: ${engine.def.endings[engine.state.endingId]?.name ?: ""}"
            else "▸ ${o?.text ?: "Make your call from the case file"}"
        objective.visibility = View.VISIBLE
    }

    // ------------------------------------------------------------ small things
    private var toastRun: Runnable? = null
    override fun toast(text: String) {
        toastView.text = text; toastView.visibility = View.VISIBLE; toastView.alpha = 1f
        toastRun?.let { h.removeCallbacks(it) }
        toastRun = Runnable { toastView.animate().alpha(0f).setDuration(400).withEndAction { toastView.visibility = View.GONE }.start() }
        h.postDelayed(toastRun!!, 2600)
        refresh()
    }

    private var bannerRun: Runnable? = null
    private fun showBanner(text: String) {
        banner.text = text.uppercase(); banner.visibility = View.VISIBLE; banner.alpha = 0f
        banner.animate().alpha(1f).setDuration(300).start()
        bannerRun?.let { h.removeCallbacks(it) }
        bannerRun = Runnable { banner.animate().alpha(0f).setDuration(600).withEndAction { banner.visibility = View.GONE }.start() }
        h.postDelayed(bannerRun!!, 2200)
    }

    private fun modal(v: View, gravity: Int, bottom: Int = 76, tapToClose: (() -> Unit)? = null) {
        layer.removeAllViews()
        layer.visibility = View.VISIBLE
        layer.setOnClickListener { tapToClose?.invoke() }
        layer.addView(v, FrameLayout.LayoutParams(-1, -2, gravity).apply { setMargins(a.dpi(10), a.dpi(10), a.dpi(10), a.dpi(bottom)) })
    }

    private fun closeModal() { layer.removeAllViews(); layer.visibility = View.GONE; layer.setOnClickListener(null) }

    private fun panel(accent: Int) = LinearLayout(a).apply {
        orientation = LinearLayout.VERTICAL
        background = Noir.rounded(Noir.PANEL, a.px(16f), accent, a.dpi(2))
        setPadding(a.dpi(16), a.dpi(12), a.dpi(16), a.dpi(14))
        elevation = a.px(12f)
    }

    // ------------------------------------------------------------ dialogue
    private var typer: Runnable? = null

    override fun say(who: Character?, text: String, next: () -> Unit) {
        game.uiBusy = true
        val accent = who?.color ?: Noir.CYAN
        val box = panel(accent)
        if (who != null) box.addView(Noir.text(a, who.name.uppercase(), 12f, accent, bold = true).apply { letterSpacing = 0.15f })
        val body = Noir.text(a, "", 16f, Noir.TEXT, serif = who == null).apply {
            setLineSpacing(0f, 1.15f); if (who == null) setTypeface(typeface, Typeface.ITALIC)
            minLines = 3
            setPadding(0, a.dpi(4), 0, 0)
        }
        box.addView(body)
        box.addView(Noir.text(a, "tap to continue ▾", 11f, Noir.MUTED).apply { gravity = Gravity.END; setPadding(0, a.dpi(6), 0, 0) })
        var shown = 0
        val tick = object : Runnable {
            override fun run() {
                shown = (shown + 2).coerceAtMost(text.length)
                body.text = text.substring(0, shown)
                if (shown < text.length) h.postDelayed(this, 16) else typer = null
            }
        }
        typer = tick
        h.post(tick)
        modal(box, Gravity.BOTTOM) {
            if (typer != null) { h.removeCallbacks(typer!!); typer = null; shown = text.length; body.text = text }
            else { closeModal(); next() }
        }
    }

    // ------------------------------------------------------------ choices and interviews
    override fun choose(prompt: String, labels: List<String>, enabled: List<Boolean>, hints: List<String?>, onPick: (Int) -> Unit) {
        game.uiBusy = true
        val box = panel(Noir.PINK)
        if (prompt.isNotEmpty()) box.addView(Noir.text(a, prompt, 15f, Noir.TEXT, bold = true, serif = true).apply { setPadding(0, 0, 0, a.dpi(8)) })
        labels.forEachIndexed { i, l ->
            val b = Noir.button(a, l, if (enabled[i]) Noir.CYAN else Noir.MUTED) { if (enabled[i]) { closeModal(); onPick(i) } else toast(hints[i] ?: "Not yet.") }
            if (!enabled[i]) b.alpha = 0.55f
            box.addView(b, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(6) })
            if (!enabled[i] && hints[i] != null) box.addView(Noir.text(a, "🔒 " + hints[i], 11f, Noir.MUTED).apply { setPadding(a.dpi(6), a.dpi(2), 0, 0) })
        }
        modal(box, Gravity.BOTTOM)
    }

    override fun interview(who: Character, questions: List<String>, asked: List<Boolean>, onPick: (Int) -> Unit) {
        game.uiBusy = true
        val box = panel(who.color)
        box.addView(Noir.text(a, who.name.uppercase(), 13f, who.color, bold = true).apply { letterSpacing = 0.15f })
        box.addView(Noir.text(a, who.role, 12f, Noir.MUTED).apply { setPadding(0, 0, 0, a.dpi(6)) })
        questions.forEachIndexed { i, q ->
            val done = asked[i]
            val b = Noir.button(a, (if (done) "✓ " else "") + q, if (done) Noir.MUTED else who.color) {
                if (!done) { closeModal(); onPick(i) }
            }
            b.gravity = Gravity.START or Gravity.CENTER_VERTICAL
            b.isAllCaps = false; b.letterSpacing = 0f
            if (done) b.alpha = 0.55f
            box.addView(b, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(6) })
        }
        box.addView(Noir.button(a, "Leave", Noir.MUTED) { closeModal(); onPick(-1) }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(10) })
        modal(box, Gravity.BOTTOM)
    }

    // ------------------------------------------------------------ rooms and the stakeout
    override fun go(room: String, next: () -> Unit) {
        closeModal()
        game.uiBusy = true
        game.goRoom(room) { next() }
    }

    private var stakeView: View? = null

    override fun stakeout(def: StakeoutDef, onResult: (Boolean) -> Unit) {
        closeModal()
        game.uiBusy = true
        val clock = Noir.text(a, "", 20f, Color.rgb(255, 226, 244), bold = true, serif = true).apply { gravity = Gravity.CENTER; setShadowLayer(a.px(8f), 0f, 0f, Noir.PINK) }
        val note = Noir.text(a, "", 13f, Noir.AMBER).apply { gravity = Gravity.CENTER }
        val photo = Noir.button(a, "📷  Take photo", Noir.PINK, filled = true) { game.takePhoto() }.apply { textSize = 17f }
        val giveUp = Noir.button(a, "Give up", Noir.MUTED) { game.giveUpStakeout() }
        val top = LinearLayout(a).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER
            addView(Noir.text(a, def.title.uppercase(), 12f, Noir.CYAN, bold = true).apply { letterSpacing = 0.2f; gravity = Gravity.CENTER })
            addView(clock); addView(note)
        }
        val bottom = LinearLayout(a).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER
            addView(photo, LinearLayout.LayoutParams(a.dpi(240), -2)); addView(giveUp, LinearLayout.LayoutParams(a.dpi(140), -2).apply { topMargin = a.dpi(8) })
        }
        val view = FrameLayout(a).apply {
            addView(top, FrameLayout.LayoutParams(-1, -2, Gravity.TOP).apply { topMargin = a.dpi(16) })
            addView(bottom, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM).apply { bottomMargin = a.dpi(90) })
        }
        root.addView(view, FrameLayout.LayoutParams(-1, -1))
        stakeView = view
        objective.visibility = View.GONE
        game.startStakeout(def) { photo ->
            h.removeCallbacksAndMessages(view)
            root.removeView(view); stakeView = null
            objective.visibility = View.VISIBLE
            onResult(photo)
        }
        val poll = object : Runnable {
            override fun run() {
                if (stakeView !== view) return
                clock.text = game.stakeoutClock; note.text = game.stakeoutNote
                h.postAtTime(this, view, android.os.SystemClock.uptimeMillis() + 100)
            }
        }
        h.postAtTime(poll, view, android.os.SystemClock.uptimeMillis() + 50)
    }

    // ------------------------------------------------------------ case file and the ending
    override fun caseFile(next: () -> Unit) {
        val def = engine.def
        val win = NoirWindow(a, "Case ${def.number}: ${def.title}", def.kind, Noir.CYAN)
        val body = win.body
        body.addView(Noir.section(a, "Objective"))
        body.addView(Noir.card(a).apply {
            val o = engine.objective()
            addView(Noir.text(a, if (engine.state.has("ended")) "Case closed: ${def.endings[engine.state.endingId]?.name}" else o?.text ?: "Make your call.", 15f, Noir.AMBER, bold = true))
        })
        body.addView(Noir.section(a, "Clues (${engine.clues().size})"))
        val clues = engine.clues()
        if (clues.isEmpty()) body.addView(Noir.text(a, "Nothing yet. Look around, talk to people.", 14f, Noir.MUTED))
        clues.forEach { c ->
            body.addView(Noir.card(a).apply {
                addView(Noir.text(a, c.title, 15f, Noir.TEXT, bold = true))
                addView(Noir.text(a, c.text, 13f, Noir.MUTED).apply { setPadding(0, a.dpi(3), 0, 0) })
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(6) })
        }
        body.addView(Noir.section(a, "People"))
        val people = engine.metPeople().filter { it.id != "you" }
        if (people.isEmpty()) body.addView(Noir.text(a, "You haven't met anyone yet.", 14f, Noir.MUTED))
        people.forEach { p ->
            body.addView(Noir.card(a).apply {
                addView(Noir.text(a, p.name, 15f, p.color, bold = true)); addView(Noir.text(a, p.role, 13f, Noir.MUTED))
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(6) })
        }
        var closing = false
        win.addFooterButton(Noir.button(a, "All cases", Noir.MUTED) { closing = true; win.close(); casesList(next) })
        if (engine.canCloseCase()) win.addFooterButton(Noir.button(a, "Close the case", Noir.PINK) {
            closing = true; win.close(); engine.run(listOf(Action.CloseCase)) { finishScript() }
        })
        win.addFooterButton(Noir.button(a, "Done", Noir.CYAN, filled = true) { win.close() })
        win.onClose = { if (!closing && !switching) next() }
        win.show()
    }

    private var switching = false

    private fun casesList(next: () -> Unit) {
        val win = NoirWindow(a, "Cases", "Each case ends one of three ways, and carries into the next", Noir.PINK)
        manager.listings.forEach { l ->
            val reason = manager.lockReason(l)
            val ending = manager.progress.endings[l.id]?.let { id -> if (l.id == engine.def.id) engine.def.endings[id]?.let { "Solved: ${it.name} (${it.kind})" } else "Solved" }
            win.body.addView(Noir.card(a).apply {
                addView(Noir.text(a, "${l.number}. ${l.title}", 16f, if (reason == null) Color.rgb(255, 226, 244) else Noir.MUTED, bold = true, serif = true))
                addView(Noir.text(a, l.kind, 12f, l.hue))
                addView(Noir.text(a, l.hook, 13f, Noir.MUTED).apply { setPadding(0, a.dpi(4), 0, 0) })
                addView(Noir.text(a, ending ?: reason ?: if (l.id == engine.def.id) "In progress" else "Ready", 12f, Noir.AMBER, bold = true).apply { setPadding(0, a.dpi(6), 0, 0) })
                if (reason == null && l.id != engine.def.id) addView(Noir.button(a, "Start this case", Noir.CYAN) {
                    switching = true; win.close(); h.post { switching = false; switchCase(l) }
                }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(8) })
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = a.dpi(8) })
        }
        win.addFooterButton(Noir.button(a, "Back", Noir.CYAN, filled = true) { win.close() })
        win.onClose = { if (!switching) next() }
        win.show()
    }

    private var endingHost: View? = null

    override fun ending(def: EndingDef, next: () -> Unit) {
        closeModal()
        game.uiBusy = true
        val kindColor = when (def.kind) { "Justice" -> Color.rgb(127, 209, 160); "Compromise" -> Color.rgb(233, 196, 106); else -> Color.rgb(224, 54, 44) }
        fun dismiss(after: () -> Unit) { endingHost?.let { root.removeView(it) }; endingHost = null; next(); after() }
        val card = LinearLayout(a).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL
            setPadding(a.dpi(28), a.dpi(40), a.dpi(28), a.dpi(40))
            addView(Noir.text(a, "CASE ${engine.def.number} · ${engine.def.title.uppercase()}", 12f, Noir.MUTED, bold = true).apply { letterSpacing = 0.2f })
            addView(Noir.text(a, def.kind.uppercase(), 14f, kindColor, bold = true).apply { letterSpacing = 0.3f; setPadding(0, a.dpi(26), 0, 0) })
            addView(Noir.text(a, def.name, 34f, Color.rgb(255, 226, 244), bold = true, serif = true).apply { gravity = Gravity.CENTER; setShadowLayer(a.px(14f), 0f, 0f, kindColor) })
            addView(Noir.text(a, def.text, 16f, Noir.TEXT, serif = true).apply { gravity = Gravity.CENTER; setLineSpacing(0f, 1.2f); setPadding(0, a.dpi(22), 0, a.dpi(30)) })
            addView(Noir.button(a, "Back to the street", Noir.CYAN, filled = true) { dismiss {} }, LinearLayout.LayoutParams(a.dpi(260), -2))
            addView(Noir.button(a, "Replay this case", Noir.MUTED) { manager.restartActive(); dismiss { begin() } }, LinearLayout.LayoutParams(a.dpi(260), -2).apply { topMargin = a.dpi(10) })
            addView(Noir.button(a, "All cases", Noir.PINK) { dismiss { game.uiBusy = true; casesList { finishScript() } } }, LinearLayout.LayoutParams(a.dpi(260), -2).apply { topMargin = a.dpi(10) })
        }
        val host = ScrollView(a).apply { isFillViewport = true; isClickable = true; setBackgroundColor(Color.argb(240, 6, 4, 10)); addView(card, FrameLayout.LayoutParams(-1, -2, Gravity.CENTER)) }
        endingHost = host
        root.addView(host, FrameLayout.LayoutParams(-1, -1))
    }
}
