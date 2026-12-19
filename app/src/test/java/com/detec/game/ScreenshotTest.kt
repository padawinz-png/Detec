package com.detec.game

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import com.detec.game.debug.DebugMenu
import com.detec.game.debug.DebugVars
import com.detec.game.suggestions.SuggestionsDialog
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowDialog
import org.robolectric.shadows.ShadowLooper
import java.io.File

/** Renders real frames and windows off-device, and checks the door sequence runs end to end. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h914dp-port-xxhdpi")
class ScreenshotTest {
    private val out = File(System.getProperty("screenshots.dir") ?: "build/screenshots").apply { mkdirs() }

    private fun save(b: Bitmap, name: String) = File(out, name).outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

    private fun capture(v: View): Bitmap {
        val b = Bitmap.createBitmap(v.width.coerceAtLeast(1), v.height.coerceAtLeast(1), Bitmap.Config.ARGB_8888)
        v.draw(Canvas(b))
        return b
    }

    @Test
    fun streetAndDoor() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        DebugVars.pedsPerMin.value = 60f
        DebugVars.carsPerMin.value = 30f
        val g = GameView(act)
        save(g.snapshot(1080, 2400, 6f), "street.png")
        // tap the nearest door, then let the whole sequence play
        val p = g.doorScreenPos(1)
        g.tap(p[0], p[1])
        var frames = 0
        val seen = LinkedHashSet<String>()
        while (frames < 30 * 12) {
            val shot = g.snapshot(1080, 2400, 1f / 30f)
            seen += g.doorStateName
            if (g.doorStateName == "ENTERING" && !File(out, "entering.png").exists() && frames % 3 == 0 && seen.size > 3) save(shot, "entering.png")
            if (g.doorStateName == "INSIDE") { save(shot, "inside.png"); break }
            frames++
        }
        assertEquals("INSIDE", g.doorStateName)
        g.tap(500f, 1200f)
        repeat(30 * 4) { g.snapshot(1080, 2400, 1f / 30f) }
        assertEquals("NONE", g.doorStateName)
        println("door states: $seen")
    }

    @Test
    fun windows() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugMenu.show(act)
        ShadowLooper.idleMainLooper()
        save(capture(ShadowDialog.getLatestDialog().window!!.decorView), "debug.png")
        ShadowDialog.getLatestDialog().dismiss()
        act.getSharedPreferences("suggestions", 0).edit()
            .putString("list", "[\"Make the rain heavier near the docks\",\"Add a newspaper stand\"]").apply()
        SuggestionsDialog.show(act)
        ShadowLooper.idleMainLooper()
        save(capture(ShadowDialog.getLatestDialog().window!!.decorView), "suggestions.png")
    }
}
