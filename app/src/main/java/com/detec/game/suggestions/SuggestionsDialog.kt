package com.detec.game.suggestions

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.view.Gravity
import android.view.KeyEvent
import android.view.ViewGroup
import android.view.inputmethod.EditorInfo
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.detec.game.BuildConfig
import com.detec.game.ui.Noir
import com.detec.game.ui.Noir.dpi
import com.detec.game.ui.Noir.px
import com.detec.game.ui.NoirWindow
import org.json.JSONArray

/** A case notebook for ideas while playtesting. "Copy all" formats the list for pasting to Claude. */
object SuggestionsDialog {
    private fun load(c: Context): MutableList<String> {
        val raw = c.getSharedPreferences("suggestions", Context.MODE_PRIVATE).getString("list", "[]")
        val arr = JSONArray(raw)
        return MutableList(arr.length()) { arr.getString(it) }
    }

    private fun save(c: Context, items: List<String>) =
        c.getSharedPreferences("suggestions", Context.MODE_PRIVATE).edit()
            .putString("list", JSONArray(items).toString()).apply()

    fun formatForClaude(items: List<String>) = buildString {
        append("Casefile suggestions (from build ${BuildConfig.VERSION_CODE}):\n")
        items.forEachIndexed { i, s -> append("${i + 1}. $s\n") }
    }

    fun show(a: Activity) {
        val items = load(a)
        val win = NoirWindow(a, "Suggestions", "Jot it down, then copy the list to Claude", Noir.PINK)
        val body = win.body

        val input = Noir.input(a, "What should change?").apply {
            imeOptions = EditorInfo.IME_ACTION_DONE
            maxLines = 4
        }
        val list = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
        val count = Noir.text(a, "", 12f, Noir.MUTED)

        fun render() {
            list.removeAllViews()
            count.text = if (items.isEmpty()) "" else "${items.size} on the list"
            if (items.isEmpty()) {
                list.addView(Noir.text(a, "Nothing on the list yet.", 14f, Noir.MUTED).apply {
                    gravity = Gravity.CENTER; setPadding(0, a.dpi(18), 0, a.dpi(18))
                })
            }
            items.forEachIndexed { i, s ->
                val row = LinearLayout(a).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    background = Noir.rounded(Noir.CARD, a.px(12f), Color.argb(50, 255, 255, 255), a.dpi(1))
                    setPadding(a.dpi(10), a.dpi(8), a.dpi(4), a.dpi(8))
                }
                row.addView(TextView(a).apply {
                    text = "${i + 1}"; textSize = 13f; setTextColor(Noir.INK); gravity = Gravity.CENTER
                    typeface = Typeface.DEFAULT_BOLD
                    background = Noir.rounded(Noir.PINK, a.px(12f))
                }, LinearLayout.LayoutParams(a.dpi(24), a.dpi(24)).apply { marginEnd = a.dpi(10) })
                row.addView(Noir.text(a, s, 15f), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
                row.addView(Noir.text(a, "✕", 16f, Noir.MUTED).apply {
                    gravity = Gravity.CENTER
                    setPadding(a.dpi(12), a.dpi(6), a.dpi(12), a.dpi(6))
                    setOnClickListener { items.removeAt(i); save(a, items); render() }
                })
                list.addView(row, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    topMargin = a.dpi(8)
                })
            }
        }

        fun add() {
            val t = input.text.toString().trim()
            if (t.isNotEmpty()) { items += t; save(a, items); input.setText(""); render() }
        }
        input.setOnEditorActionListener { _, action, ev ->
            if (action == EditorInfo.IME_ACTION_DONE || ev?.keyCode == KeyEvent.KEYCODE_ENTER) { add(); true } else false
        }

        val addRow = LinearLayout(a).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, a.dpi(12), 0, a.dpi(4))
        }
        addRow.addView(input, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = a.dpi(8) })
        addRow.addView(Noir.button(a, "Add", Noir.PINK, filled = true) { add() })
        body.addView(addRow)
        body.addView(count.apply { setPadding(0, a.dpi(8), 0, 0) })
        body.addView(list)
        render()

        win.addFooterButton(Noir.button(a, "Clear", Noir.MUTED) {
            if (items.isEmpty()) return@button
            val confirm = NoirWindow(a, "Clear the list?", "This deletes all ${items.size} suggestions.", Noir.PINK)
            confirm.addFooterButton(Noir.button(a, "Keep", Noir.MUTED) { confirm.close() })
            confirm.addFooterButton(Noir.button(a, "Delete all", Noir.PINK, filled = true) {
                items.clear(); save(a, items); render(); confirm.close()
            })
            confirm.show()
        })
        win.addFooterButton(Noir.button(a, "Copy all", Noir.CYAN, filled = true) {
            add()
            if (items.isEmpty()) {
                Toast.makeText(a, "Nothing to copy yet.", Toast.LENGTH_SHORT).show()
            } else {
                val cm = a.getSystemService(ClipboardManager::class.java)
                cm.setPrimaryClip(ClipData.newPlainText("Casefile suggestions", formatForClaude(items)))
                Toast.makeText(a, "Copied ${items.size} suggestions. Paste them to Claude.", Toast.LENGTH_LONG).show()
            }
        })
        win.onClose = { add() }
        win.show()
    }
}
