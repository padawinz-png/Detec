package com.detec.game

import java.io.File
import com.detec.game.story.*
import org.junit.Assert.*
import org.junit.Test

/** Plays Spin Cycle through the engine with a scripted player: no screen needed. */
class StoryTest {
    private val assets = File("src/main/assets")
    private fun read(path: String) = File(assets, path).readText()

    private class Bot : StoryPort {
        val said = ArrayList<String>()
        val toasts = ArrayList<String>()
        val want = ArrayList<String>()          // interview questions to ask, by a bit of their text
        var choice = ""                         // which choice to take, by a bit of its text
        var photo = true
        var lastEnabled: List<Boolean> = emptyList()
        var ending: EndingDef? = null
        val rooms = ArrayList<String>()
        override fun say(who: Character?, text: String, next: () -> Unit) { said += text; next() }
        override fun toast(text: String) { toasts += text }
        override fun choose(prompt: String, labels: List<String>, enabled: List<Boolean>, hints: List<String?>, onPick: (Int) -> Unit) {
            lastEnabled = enabled
            val i = labels.indexOfFirst { choice.isNotEmpty() && it.contains(choice) }
            onPick(if (i >= 0 && enabled[i]) i else labels.indexOfFirst { it == "Not yet" })
        }
        override fun interview(who: Character, questions: List<String>, asked: List<Boolean>, onPick: (Int) -> Unit) {
            val i = questions.indices.firstOrNull { !asked[it] && want.any { w -> questions[it].contains(w) } }
            if (i != null) want.removeAll { questions[i].contains(it) }
            onPick(i ?: -1)
        }
        override fun stakeout(def: StakeoutDef, onResult: (Boolean) -> Unit) = onResult(photo)
        override fun go(room: String, next: () -> Unit) { rooms += room; next() }
        override fun ending(def: EndingDef, next: () -> Unit) { ending = def; next() }
        override fun caseFile(next: () -> Unit) = next()
    }

    private fun engine(bot: Bot): CaseEngine {
        val l = CaseParser.listings(read("cases/index.json")).first { it.file != null }
        return CaseEngine(CaseParser.parse(read("cases/${l.file}")), CaseState(), Progress(), bot)
    }

    private fun CaseEngine.tap(loc: String, id: String) = interact(hotspots(loc).first { it.id == id })

    @Test fun caseFileHasNoTypos() {
        val l = CaseParser.listings(read("cases/index.json"))
        assertEquals(10, l.size)
        for (listing in l.filter { it.file != null }) {
            val def = CaseParser.parse(read("cases/${listing.file}"))
            val problems = def.validate { id -> File(assets, if (id == "office") "office.json" else "rooms/$id.json").exists() }
            assertEquals(problems.joinToString("\n"), 0, problems.size)
        }
    }

    @Test fun cleanSweep() {
        val bot = Bot(); val e = engine(bot)
        e.start()
        assertEquals("family", e.objective()?.id)
        bot.want += listOf("What exactly", "Who has keys", "your nephew"); e.tap("laundromat", "tam")
        bot.want += listOf("Where were you", "mahjong", "back door every night"); e.tap("laundromat", "danny")
        assertEquals("machine", e.objective()?.id)
        e.tap("laundromat", "bins".let { "machine7" })
        assertEquals("lane", e.objective()?.id)
        // the bins are locked until the clean lock is found; the back door leads out to the lane
        e.tap("laundromat", "back_door"); assertEquals(listOf("back_lane"), bot.rooms)
        e.tap("back_lane", "bins")
        assertTrue(e.state.has("matchbook") && e.state.has("betting_slip"))
        assertEquals("rosa", e.objective()?.id)
        bot.want += listOf("torn slip"); e.tap("laundromat", "danny")
        assertTrue(e.state.has("danny_door"))
        bot.want += listOf("matchbook", "Anyone else"); e.tap("golden_lotus", "rosa")
        assertTrue(e.state.has("grey_suit_tuesday") && e.state.has("brennan_envelope"))
        assertEquals("watch", e.objective()?.id)
        bot.choice = "Make my call"
        e.tap("office", "office_window")
        assertTrue(e.state.has("kwok_swap"))
        // the final call was offered after the photo
        bot.choice = "Brennan's sergeant"
        e.run(listOf(Action.CloseCase))
        assertEquals("clean_sweep", bot.ending?.id)
        assertTrue(e.canCloseCase().not())
        assertTrue(e.progress.world.contains("jade_lantern_knows_you"))
        assertEquals("clean_sweep", e.progress.endings["spin-cycle"])
        assertNull(e.objective()?.takeIf { it.id != "call" })
    }

    @Test fun lockedThingsStayLockedAndWrongBoyIsAlwaysAvailable() {
        val bot = Bot(); val e = engine(bot)
        e.start()
        // machine 7 and the bins refuse until the story gets there
        e.tap("laundromat", "machine7"); assertFalse(e.state.has("no_forced_locks"))
        e.tap("back_lane", "bins"); assertFalse(e.state.has("matchbook"))
        assertFalse(e.canCloseCase())
        bot.want += listOf("What exactly"); e.tap("laundromat", "tam")
        bot.want += listOf("Where were you"); e.tap("laundromat", "danny")
        assertTrue(e.canCloseCase())
        bot.choice = "Brennan's sergeant"
        e.run(listOf(Action.CloseCase))
        assertEquals(listOf(false, false, true, true), bot.lastEnabled)
        assertNull(bot.ending)
        bot.choice = "Tell Mrs. Tam"
        e.run(listOf(Action.CloseCase))
        assertEquals("wrong_boy", bot.ending?.id)
    }

    @Test fun progressSurvivesARestartOfTheApp() {
        val bot = Bot(); val e = engine(bot)
        e.start(); bot.want += listOf("What exactly"); e.tap("laundromat", "tam")
        val saved = e.state.toJson()
        val again = CaseState().also { it.load(saved) }
        assertTrue(again.has("theft_pattern") && again.has("met_tam"))
        assertEquals(e.state.clueOrder, again.clueOrder)
    }
}
