package com.detec.game

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import com.detec.game.debug.DebugMenu
import com.detec.game.debug.DebugVars
import com.detec.game.story.CaseManager
import com.detec.game.story.CorkBoard
import com.detec.game.story.boardModel
import com.detec.game.suggestions.SuggestionsDialog
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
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
    fun industrialStreet() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        val g = GameView(act, "industrial")
        repeat(30 * 3) { g.snapshot(1080, 2400, 1f / 30f) }
        save(g.snapshot(1080, 2400, 1f / 30f), "industrial.png")
        // walking along it works and nothing from the neon street's story shows up
        g.tap(900f, 1500f)
        repeat(30 * 3) { g.snapshot(1080, 2400, 1f / 30f) }
        assertEquals("industrial", g.location)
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
    fun officeVisit() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        val g = GameView(act)
        g.snapshot(1080, 2400, 1f)
        // the first door on the street leads into the office
        val p = g.doorScreenPos(g.officeDoorIndex)
        g.tap(p[0], p[1])
        val seen = LinkedHashSet<String>()
        var frames = 0
        while (frames < 30 * 15 && g.doorStateName != "OFFICE") {
            val shot = g.snapshot(1080, 2400, 1f / 30f)
            seen += g.doorStateName
            if (g.doorStateName == "OFFICE_ARRIVE" && !File(out, "office-arrive.png").exists() && seen.size > 4) {
                repeat(20) { g.snapshot(1080, 2400, 1f / 30f) }
                save(g.snapshot(1080, 2400, 1f / 30f), "office-arrive.png")
            }
            frames++
        }
        assertEquals("OFFICE", g.doorStateName)
        save(g.snapshot(1080, 2400, 0.5f), "office.png")
        // walk over to the desk
        g.tap(1000f, 1900f)
        save(g.snapshot(1080, 2400, 4f), "office-desk.png")
        // and back out through the office door
        g.tap(1000f, 1900f)
        repeat(30 * 2) { g.snapshot(1080, 2400, 1f / 30f) }
        g.tap(60f, 1900f)
        g.snapshot(1080, 2400, 6f)
        val d = g.officeDoorScreenPos()
        g.tap(d[0], d[1])
        frames = 0
        while (frames < 30 * 20 && g.doorStateName != "NONE") { seen += g.doorStateName; g.snapshot(1080, 2400, 1f / 30f); frames++ }
        assertEquals("NONE", g.doorStateName)
        save(g.snapshot(1080, 2400, 0.1f), "office-back-out.png")
        println("office states: $seen")
    }

    @Test
    fun busComes() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        DebugVars.pedsPerMin.value = 60f
        val g = GameView(act)
        g.snapshot(1080, 2400, 20f)               // let people gather at the stop
        g.callBus()
        val seen = LinkedHashSet<String>()
        var frames = 0
        while (frames < 30 * 40) {
            val shot = g.snapshot(1080, 2400, 1f / 30f)
            seen += g.busStateName
            if (g.busStateName == "STOPPED" && !File(out, "bus.png").exists()) {
                repeat(30) { g.snapshot(1080, 2400, 1f / 30f) }
                save(g.snapshot(1080, 2400, 1f / 30f), "bus.png")
            }
            if (seen.contains("LEAVING") && g.busStateName == "NONE") break
            frames++
        }
        println("bus states: $seen")
        assertTrue("bus went $seen", seen.containsAll(listOf("ARRIVING", "STOPPED", "LEAVING")))
    }

    @Test
    fun smokeBreak() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        DebugVars.smokeChance.value = 0f
        val g = GameView(act)
        g.snapshot(1080, 2400, 1f)
        DebugVars.smokeRequest = true                 // the Debug button
        val seen = LinkedHashSet<String>()
        var frames = 0
        while (frames < 30 * 12) {
            val shot = g.snapshot(1080, 2400, 1f / 30f)
            seen += g.smokeStateName
            if (g.smokeStateName == "LIGHT" && !File(out, "smoke-light.png").exists() && frames % 10 == 9) save(shot, "smoke-light.png")
            if (g.smokeStateName == "HOLD" && !File(out, "smoke-hold.png").exists()) {
                repeat(20) { g.snapshot(1080, 2400, 1f / 30f) }
                save(g.snapshot(1080, 2400, 1f / 30f), "smoke-hold.png")
                break
            }
            frames++
        }
        assertTrue("smoke went $seen", seen.containsAll(listOf("REACH", "LIGHT", "PUFF", "HOLD")))
        g.walkBy(60f)                                  // moving drops it
        repeat(30 * 2) { g.snapshot(1080, 2400, 1f / 30f) }
        assertEquals("NONE", g.smokeStateName)
        assertEquals(1, g.buttCount)
        save(g.snapshot(1080, 2400, 1f / 30f), "smoke-dropped.png")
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

    /** The cork board case view, partway through Spin Cycle. */
    @Test
    fun corkBoard() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        val e = CaseManager(act).engine
        listOf("theft_pattern", "keys", "no_forced_locks", "danny_gap", "door_unlocked", "betting_slip", "matchbook", "grey_suit_tuesday", "brennan_envelope", "kwok_scar")
            .forEach { e.state.addClue(it) }
        listOf("tam", "danny", "brennan", "kwok").forEach { e.state.set("met_$it") }
        listOf("theft_pattern", "keys", "no_forced_locks").forEach { e.state.set("seen:$it") }
        val model = e.boardModel()
        assertEquals(10, model.cluesFound)
        assertEquals(5, model.timeline.size)
        assertTrue(model.people.any { it.unknown })
        val d = CorkBoard.show(act, model, emptyList()) {}
        ShadowLooper.idleMainLooper()
        val v = d.window!!.decorView
        v.measure(View.MeasureSpec.makeMeasureSpec(1080, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(2400, View.MeasureSpec.EXACTLY))
        v.layout(0, 0, 1080, 2400)
        save(capture(v), "corkboard.png")
        d.dismiss()
        val full = com.detec.game.story.CorkBoardView(act, model)
        full.measure(View.MeasureSpec.makeMeasureSpec(1080, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
        full.layout(0, 0, full.measuredWidth, full.measuredHeight)
        save(capture(full), "corkboard-full.png")
    }
}
