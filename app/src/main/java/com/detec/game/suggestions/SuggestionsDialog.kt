package com.detec.game.suggestions

import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.text.InputType
import android.view.inputmethod.EditorInfo
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Toast
import com.detec.game.BuildConfig
import com.detec.game.button
import com.detec.game.dp
import com.detec.game.hbox
import com.detec.game.label
import com.detec.game.vbox
import com.detec.game.weighted
import org.json.JSONArray

/** A notepad for ideas while playtesting. "Copy all" formats the list for pasting to Claude. */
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
        val root = a.vbox()
        val list = a.vbox(0)

        fun render() {
            list.removeAllViews()
            if (items.isEmpty()) list.addView(a.label("No suggestions yet.", 14f))
            items.forEachIndexed { i, s ->
                val row = a.hbox()
                row.addView(a.label("${i + 1}. $s", 15f).apply { setPadding(0, a.dp(8), a.dp(8), a.dp(8)) }, weighted())
                row.addView(a.button("✕") {
                    items.removeAt(i); save(a, items); render()
                }, LinearLayout.LayoutParams(a.dp(48), LinearLayout.LayoutParams.WRAP_CONTENT))
                list.addView(row)
            }
        }

        val input = EditText(a).apply {
            hint = "Type a suggestion…"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            imeOptions = EditorInfo.IME_ACTION_DONE
        }
        fun add() {
            val t = input.text.toString().trim()
            if (t.isNotEmpty()) { items += t; save(a, items); input.setText(""); render() }
        }
        val addRow = a.hbox()
        addRow.addView(input, weighted())
        addRow.addView(a.button("Add") { add() })
        root.addView(addRow)
        root.addView(list)
        render()

        AlertDialog.Builder(a)
            .setTitle("Suggestions")
            .setView(ScrollView(a).apply { addView(root) })
            .setPositiveButton("Copy all") { _, _ ->
                add() // include anything still typed in the box
                if (items.isEmpty()) {
                    Toast.makeText(a, "Nothing to copy yet.", Toast.LENGTH_SHORT).show()
                } else {
                    val cm = a.getSystemService(ClipboardManager::class.java)
                    cm.setPrimaryClip(ClipData.newPlainText("Casefile suggestions", formatForClaude(items)))
                    Toast.makeText(a, "Copied ${items.size} suggestions. Paste them to Claude.", Toast.LENGTH_LONG).show()
                }
            }
            .setNeutralButton("Clear all") { _, _ ->
                AlertDialog.Builder(a).setMessage("Delete all ${items.size} suggestions?")
                    .setPositiveButton("Delete") { _, _ -> save(a, emptyList()) }
                    .setNegativeButton("Keep", null).show()
            }
            .setNegativeButton("Close") { _, _ -> add() }
            .show()
    }
}
