package com.detec.game

import android.graphics.Bitmap
import com.detec.game.debug.DebugVars
import com.detec.game.story.*
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowLooper
import java.io.File

/** Walks the real game view through the first case: doors, rooms, hotspots, a back-door trip and the stakeout. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h914dp-port-xxhdpi")
class StoryFlowTest {
    private val out = File(System.getProperty("screenshots.dir") ?: "build/screenshots").apply { mkdirs() }
    private fun save(b: Bitmap, name: String) = File(out, name).outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

    /** Answers dialogue instantly, picks interview questions from [want], and runs the stakeout on the real view. */
    private class Port(val g: GameView) : StoryPort {
        val want = ArrayList<String>()
        override fun say(who: Character?, text: String, next: () -> Unit) = next()
        override fun toast(text: String) {}
        override fun choose(prompt: String, labels: List<String>, enabled: List<Boolean>, hints: List<String?>, onPick: (Int) -> Unit) =
            onPick(labels.indexOfFirst { it == "Not yet" }.coerceAtLeast(0))
        override fun interview(who: Character, questions: List<String>, asked: List<Boolean>, onPick: (Int) -> Unit) {
            val i = questions.indices.firstOrNull { !asked[it] && want.any { w -> questions[it].contains(w) } }
            if (i != null) want.removeAll { questions[i].contains(it) }
            onPick(i ?: -1)
        }
        override fun stakeout(def: StakeoutDef, onResult: (Boolean) -> Unit) = g.startStakeout(def, onResult)
        override fun go(room: String, next: () -> Unit) = g.goRoom(room, next)
        override fun ending(def: EndingDef, next: () -> Unit) = next()
        override fun caseFile(next: () -> Unit) = next()
    }

    private fun GameView.run(seconds: Float) {
        var t = 0f
        while (t < seconds) { snapshot(1080, 2400, 0.2f); ShadowLooper.idleMainLooper(); t += 0.2f }
    }

    @Test
    fun firstCaseInTheRealGame() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        DebugVars.rain.value = 0.3f
        val g = GameView(act)
        val manager = CaseManager(act)
        val engine = manager.engine
        val port = Port(g).also { engine.port = it }
        g.story = engine
        g.onHotspot = { h -> engine.interact(h) { g.uiBusy = false } }
        g.run(1f)

        // the second door on the street is the laundromat
        val p = g.doorScreenPos(1)
        g.tap(p[0], p[1])
        var frames = 0
        while (frames < 30 * 15 && g.doorStateName != "OFFICE") { g.snapshot(1080, 2400, 1f / 30f); frames++ }
        ShadowLooper.idleMainLooper()
        assertEquals("OFFICE", g.doorStateName)
        assertEquals("laundromat", g.currentRoomId)
        g.run(1f)
        save(g.snapshot(1080, 2400, 0.1f), "laundromat.png")

        // walk to Mrs. Tam at the far end and talk to her
        port.want += listOf("What exactly", "Who has keys")
        g.tapWorld(1290f, 360f)
        g.run(20f)
        assertTrue("tam talked", engine.state.has("theft_pattern") && engine.state.has("keys"))
        assertEquals(false, g.uiBusy)
        save(g.snapshot(1080, 2400, 0.1f), "laundromat-tam.png")

        // out the back door and into the lane, then back in again
        engine.state.set("no_forced_locks")
        g.tapWorld(1450f, 330f)
        g.run(8f)
        assertEquals("back_lane", g.currentRoomId)
        g.run(1f)
        save(g.snapshot(1080, 2400, 0.1f), "back-lane.png")
        g.tapWorld(590f, 380f)
        g.run(15f)
        assertTrue("bins searched", engine.state.has("matchbook"))
        // the door on the left leads back to the laundromat
        g.tapWorld(145f, 330f)
        g.run(20f)
        assertEquals("laundromat", g.currentRoomId)
    }

    @Test
    fun stakeoutFromTheOfficeWindow() {
        val act = Robolectric.buildActivity(MainActivity::class.java).setup().get()
        DebugVars.init(act)
        val g = GameView(act)
        val engine = CaseManager(act).engine
        Port(g).also { engine.port = it }
        g.story = engine
        g.onHotspot = { h -> engine.interact(h) { g.uiBusy = false } }
        g.run(1f)
        val p = g.doorScreenPos(g.officeDoorIndex)
        g.tap(p[0], p[1])
        var frames = 0
        while (frames < 30 * 15 && g.doorStateName != "OFFICE") { g.snapshot(1080, 2400, 1f / 30f); frames++ }
        assertEquals("office", g.currentRoomId)

        engine.state.set("grey_suit_tuesday")
        g.tapWorld(620f, 250f)
        frames = 0
        while (frames < 30 * 20 && !g.stakeoutActive) { g.snapshot(1080, 2400, 0.1f); ShadowLooper.idleMainLooper(); frames++ }
        assertTrue("stakeout started", g.stakeoutActive)

        // a photo too early is a miss
        g.run(1f)
        g.takePhoto(); g.run(0.5f)
        assertTrue(g.stakeoutActive && !engine.state.has("kwok_swap"))
        // wait for him to reach machine 7, then shoot
        frames = 0
        while (!g.stakeoutSwapping && frames < 30 * 60) { g.snapshot(1080, 2400, 0.1f); frames++ }
        assertTrue("he turned up", g.stakeoutSwapping)
        save(g.snapshot(1080, 2400, 0.3f), "stakeout.png")
        g.takePhoto()
        g.run(2f)
        ShadowLooper.idleMainLooper()
        assertTrue("photo taken", engine.state.has("kwok_swap"))
        assertEquals("OFFICE", g.doorStateName)
    }
}
