package com.detec.game.ui

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.StateListDrawable
import android.text.InputType
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.Switch
import android.widget.TextView

/** The game's look for tool windows: smoky glass, neon edges, serif titles. */
object Noir {
    val PINK = Color.rgb(255, 42, 160)
    val CYAN = Color.rgb(42, 224, 255)
    val AMBER = Color.rgb(255, 200, 90)
    val INK = Color.rgb(16, 12, 24)
    val PANEL = Color.argb(245, 20, 15, 30)
    val CARD = Color.rgb(30, 23, 42)
    val TEXT = Color.rgb(236, 226, 240)
    val MUTED = Color.rgb(150, 136, 165)

    fun Context.px(dp: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, dp, resources.displayMetrics)
    fun Context.dpi(dp: Int) = px(dp.toFloat()).toInt()

    fun rounded(fill: Int, radius: Float, stroke: Int = 0, strokeW: Int = 0) = GradientDrawable().apply {
        setColor(fill); cornerRadius = radius
        if (strokeW > 0) setStroke(strokeW, stroke)
    }

    fun text(c: Context, s: String, size: Float = 15f, color: Int = TEXT, bold: Boolean = false, serif: Boolean = false) =
        TextView(c).apply {
            text = s; textSize = size; setTextColor(color)
            typeface = Typeface.create(if (serif) Typeface.SERIF else Typeface.SANS_SERIF, if (bold) Typeface.BOLD else Typeface.NORMAL)
        }

    /** Outlined neon button; fills with its colour while pressed. */
    fun button(c: Context, label: String, color: Int = CYAN, filled: Boolean = false, onClick: (View) -> Unit): TextView =
        with(c) {
            text(c, label, 14f, if (filled) INK else color, bold = true).apply {
                gravity = Gravity.CENTER
                letterSpacing = 0.06f
                setPadding(dpi(14), dpi(10), dpi(14), dpi(10))
                val r = px(10f)
                background = StateListDrawable().apply {
                    addState(intArrayOf(android.R.attr.state_pressed),
                        rounded(color, r, color, dpi(2)))
                    addState(intArrayOf(-android.R.attr.state_enabled),
                        rounded(Color.TRANSPARENT, r, Color.argb(70, 255, 255, 255), dpi(1)))
                    addState(intArrayOf(),
                        rounded(if (filled) color else Color.argb(28, Color.red(color), Color.green(color), Color.blue(color)), r, color, dpi(2)))
                }
                isClickable = true
                setOnClickListener(onClick)
            }
        }

    fun section(c: Context, title: String): View = with(c) {
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dpi(18), 0, dpi(6))
            addView(text(c, title.uppercase(), 12f, CYAN, bold = true).apply { letterSpacing = 0.2f })
            addView(View(c).apply {
                background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(Color.argb(140, 42, 224, 255), Color.TRANSPARENT))
            }, LinearLayout.LayoutParams(0, dpi(1), 1f).apply { marginStart = dpi(10) })
        }
    }

    private val collapsed = HashSet<String>()

    /** A section heading that folds its content away when tapped. Remembers which are folded. */
    fun collapsible(c: Context, title: String, content: View): View = with(c) {
        val box = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL }
        val arrow = text(c, "", 12f, CYAN, bold = true)
        val head = section(c, title) as LinearLayout
        head.addView(arrow, 0, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { marginEnd = dpi(8) })
        fun apply() {
            val shut = title in collapsed
            content.visibility = if (shut) View.GONE else View.VISIBLE
            arrow.text = if (shut) "▸" else "▾"
        }
        apply()
        head.setOnClickListener { if (!collapsed.remove(title)) collapsed.add(title); apply() }
        box.addView(head); box.addView(content)
        box
    }

    fun card(c: Context): LinearLayout = with(c) {
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded(CARD, px(12f), Color.argb(50, 255, 255, 255), dpi(1))
            setPadding(dpi(14), dpi(10), dpi(14), dpi(10))
        }
    }

    fun toggle(c: Context, label: String, checked: Boolean, onChange: (Boolean) -> Unit): View = with(c) {
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dpi(6), 0, dpi(6))
            addView(text(c, label, 15f), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            val sw = Switch(c).apply {
                isChecked = checked
                val states = arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf())
                thumbTintList = ColorStateList(states, intArrayOf(PINK, MUTED))
                trackTintList = ColorStateList(states, intArrayOf(Color.argb(140, 255, 42, 160), Color.argb(90, 150, 136, 165)))
                setOnCheckedChangeListener { _, v -> onChange(v) }
            }
            addView(sw)
            setOnClickListener { sw.toggle() }
        }
    }

    fun slider(c: Context, label: String, steps: Int, progress: Int, valueText: (Int) -> String, onChange: (Int) -> Unit): View =
        with(c) {
            LinearLayout(c).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(0, dpi(6), 0, dpi(2))
                val top = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL }
                val value = text(c, valueText(progress), 14f, AMBER, bold = true).apply { typeface = Typeface.MONOSPACE }
                top.addView(text(c, label, 15f), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
                top.addView(value)
                addView(top)
                addView(SeekBar(c).apply {
                    max = steps; this.progress = progress
                    progressTintList = ColorStateList.valueOf(PINK)
                    thumbTintList = ColorStateList.valueOf(CYAN)
                    progressBackgroundTintList = ColorStateList.valueOf(Color.argb(90, 150, 136, 165))
                    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                        override fun onProgressChanged(s: SeekBar, p: Int, fromUser: Boolean) {
                            if (fromUser) { onChange(p); value.text = valueText(p) }
                        }
                        override fun onStartTrackingTouch(s: SeekBar) {}
                        override fun onStopTrackingTouch(s: SeekBar) {}
                    })
                })
            }
        }

    fun input(c: Context, hint: String, password: Boolean = false): EditText = with(c) {
        EditText(c).apply {
            this.hint = hint
            setHintTextColor(MUTED); setTextColor(TEXT); textSize = 15f
            background = rounded(INK, px(10f), Color.argb(120, 42, 224, 255), dpi(1))
            setPadding(dpi(12), dpi(10), dpi(12), dpi(10))
            inputType = if (password) InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                        else InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
        }
    }

    /** ScrollView that never grows past a given height, so the window keeps its header and footer on screen. */
    class CappedScroll(c: Context, private val maxH: Int) : ScrollView(c) {
        override fun onMeasure(w: Int, h: Int) =
            super.onMeasure(w, MeasureSpec.makeMeasureSpec(maxH, MeasureSpec.AT_MOST))
    }
}

/**
 * A full game-styled window: title bar with a close button, scrolling body, and a footer for buttons.
 */
class NoirWindow(private val a: Activity, title: String, subtitle: String? = null, accent: Int = Noir.PINK) {
    val dialog = Dialog(a)
    val body: LinearLayout
    val footer: LinearLayout
    var onClose: (() -> Unit)? = null

    init {
        with(Noir) {
            dialog.requestWindowFeature(Window.FEATURE_NO_TITLE)
            val panel = LinearLayout(a).apply {
                orientation = LinearLayout.VERTICAL
                background = rounded(PANEL, a.px(18f), accent, a.dpi(2))
                elevation = a.px(16f)
            }
            // title bar
            val bar = LinearLayout(a).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(a.dpi(20), a.dpi(16), a.dpi(10), a.dpi(12))
            }
            val titles = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
            titles.addView(text(a, title, 22f, Color.rgb(255, 226, 244), bold = true, serif = true).apply {
                letterSpacing = 0.08f
                setShadowLayer(a.px(10f), 0f, 0f, accent)
            })
            if (subtitle != null) titles.addView(text(a, subtitle, 12f, MUTED).apply { letterSpacing = 0.05f })
            bar.addView(titles, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            bar.addView(text(a, "✕", 20f, MUTED).apply {
                gravity = Gravity.CENTER
                setPadding(a.dpi(12), a.dpi(6), a.dpi(12), a.dpi(6))
                setOnClickListener { close() }
            })
            panel.addView(bar)
            panel.addView(View(a).apply {
                background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(accent, CYAN, Color.TRANSPARENT))
            }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, a.dpi(2)))

            body = LinearLayout(a).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(a.dpi(20), a.dpi(4), a.dpi(20), a.dpi(12))
            }
            val maxH = (a.resources.displayMetrics.heightPixels * 0.62f).toInt()
            panel.addView(Noir.CappedScroll(a, maxH).apply { addView(body); isVerticalFadingEdgeEnabled = true })

            footer = LinearLayout(a).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.END
                setPadding(a.dpi(16), a.dpi(10), a.dpi(16), a.dpi(16))
            }
            panel.addView(footer)

            val frame = FrameLayout(a).apply { addView(panel) }
            dialog.setContentView(frame)
            dialog.window?.apply {
                setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
                setLayout((a.resources.displayMetrics.widthPixels * 0.92f).toInt(), ViewGroup.LayoutParams.WRAP_CONTENT)
                setDimAmount(0.72f)
            }
            dialog.setOnDismissListener { onClose?.invoke() }
        }
    }

    fun addFooterButton(v: View) {
        footer.addView(v, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            marginStart = with(Noir) { a.dpi(10) }
        })
    }

    fun show() {
        dialog.show()
        dialog.window?.setLayout((a.resources.displayMetrics.widthPixels * 0.92f).toInt(), ViewGroup.LayoutParams.WRAP_CONTENT)
    }
    fun close() = dialog.dismiss()
}
