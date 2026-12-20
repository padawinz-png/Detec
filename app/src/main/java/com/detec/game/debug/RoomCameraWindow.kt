package com.detec.game.debug

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.Toast
import com.detec.game.BuildConfig
import com.detec.game.ui.Noir
import com.detec.game.ui.NoirWindow
import org.json.JSONObject
import kotlin.math.roundToInt

/** Debug window: camera zoom and vertical placement for each room, with a button that copies the settings. */
object RoomCameraWindow {
    private const val STEP = 0.05f

    private class Entry(val id: String, val name: String)

    private fun rooms(a: Activity): List<Entry> {
        val list = ArrayList<Entry>()
        fun name(path: String, fallback: String) = try {
            JSONObject(a.assets.open(path).bufferedReader().readText()).optString("name", fallback)
        } catch (e: Exception) { fallback }
        list += Entry("office", name("office.json", "The office").ifBlank { "The office" })
        for (f in (a.assets.list("rooms") ?: emptyArray()).filter { it.endsWith(".json") }.sorted()) {
            val id = f.removeSuffix(".json")
            list += Entry(id, name("rooms/$f", id))
        }
        return list
    }

    fun show(a: Activity, onGo: () -> Unit = {}) {
        val win = NoirWindow(a, "Room cameras", "Lower zoom = further away. 1.00 is the old view.", Noir.CYAN)
        val steps = ((DebugVars.ROOM_ZOOM_MAX - DebugVars.ROOM_ZOOM_MIN) / STEP).roundToInt()
        val list = rooms(a)
        fun build() {
            win.body.removeAllViews()
            for (r in list) {
                win.body.addView(Noir.collapsible(a, r.name, Noir.card(a).apply {
                    addView(Noir.button(a, "Go to this room", Noir.PINK) {
                        DebugVars.roomRequest = r.id
                        win.close(); onGo()
                    }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
                    addView(Noir.slider(a, "Zoom", steps,
                        ((DebugVars.roomZoom(r.id) - DebugVars.ROOM_ZOOM_MIN) / STEP).roundToInt(),
                        { p -> "%.2f".format(DebugVars.ROOM_ZOOM_MIN + p * STEP) }) { p ->
                        DebugVars.setRoomZoom(r.id, DebugVars.ROOM_ZOOM_MIN + p * STEP)
                    })
                    addView(Noir.toggle(a, "Centred (off = stays at the bottom)", DebugVars.roomCentered(r.id)) {
                        DebugVars.setRoomCentered(r.id, it)
                    })
                }))
            }
        }
        build()
        win.addFooterButton(Noir.button(a, "Reset", Noir.MUTED) {
            for (r in list) { DebugVars.setRoomZoom(r.id, 1f); DebugVars.setRoomCentered(r.id, false) }
            build()
        })
        win.addFooterButton(Noir.button(a, "Copy settings", Noir.CYAN) {
            val sb = StringBuilder("Casefile room cameras (build ${BuildConfig.VERSION_CODE}). Zoom: lower = further away, 1.00 = old view.\n")
            for (r in list) sb.append("- ${r.name} (${r.id}): zoom %.2f, %s\n".format(DebugVars.roomZoom(r.id),
                if (DebugVars.roomCentered(r.id)) "centred" else "bottom"))
            a.getSystemService(ClipboardManager::class.java)
                .setPrimaryClip(ClipData.newPlainText("Casefile room cameras", sb.toString()))
            Toast.makeText(a, "Copied. Paste it to Claude.", Toast.LENGTH_LONG).show()
        })
        win.addFooterButton(Noir.button(a, "Done", Noir.CYAN, filled = true) { win.close() })
        win.show()
    }
}
