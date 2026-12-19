package com.detec.game.story

import android.content.Context

/**
 * Knows every case in assets/cases/index.json, which one is being played, and what has carried over
 * between them. To add a case: drop `<id>.json` into assets/cases, point its entry in index.json at it
 * (`"file": "<id>.json"`). Nothing else in the app needs to change.
 */
class CaseManager(private val context: Context) {
    private val prefs = context.getSharedPreferences("story", Context.MODE_PRIVATE)
    val listings: List<CaseListing> = CaseEngine.loadListings(context)
    val progress = Progress { prefs.edit().putString("progress", it).apply() }.also { it.load(prefs.getString("progress", null)) }

    var engine: CaseEngine = open(prefs.getString("active", null)?.let { id -> listings.firstOrNull { it.id == id && it.file != null } }
        ?: listings.first { it.file != null }, StubPort)
        private set

    val activeListing: CaseListing get() = listings.first { it.id == engine.def.id }

    fun isPlayable(l: CaseListing) = l.file != null
    fun isUnlocked(l: CaseListing) = isPlayable(l) && l.needs.all { progress.endings.containsKey(it) }
    fun lockReason(l: CaseListing): String? = when {
        !isPlayable(l) -> "Coming soon"
        !isUnlocked(l) -> "Solve " + (listings.firstOrNull { it.id == l.needs.first { n -> !progress.endings.containsKey(n) } }?.title ?: "the earlier cases") + " first"
        else -> null
    }

    private fun open(l: CaseListing, port: StoryPort): CaseEngine {
        val state = CaseState { prefs.edit().putString("state_${l.id}", it).apply() }
        state.load(prefs.getString("state_${l.id}", null))
        return CaseEngine(CaseEngine.loadDef(context, l.file!!), state, progress, port)
    }

    /** Switches to another case (its saved progress is kept). Returns the new engine. */
    fun activate(l: CaseListing, port: StoryPort): CaseEngine {
        prefs.edit().putString("active", l.id).apply()
        engine = open(l, port)
        return engine
    }

    /** Wipes one case's progress and what it carried over; other cases keep theirs. */
    fun restartActive() {
        engine.restart()
        progress.forget(engine.def.id)
    }

    private object StubPort : StoryPort {
        override fun say(who: Character?, text: String, next: () -> Unit) = next()
        override fun toast(text: String) {}
        override fun choose(prompt: String, labels: List<String>, enabled: List<Boolean>, hints: List<String?>, onPick: (Int) -> Unit) = onPick(0)
        override fun interview(who: Character, questions: List<String>, asked: List<Boolean>, onPick: (Int) -> Unit) = onPick(-1)
        override fun stakeout(def: StakeoutDef, onResult: (Boolean) -> Unit) = onResult(false)
        override fun go(room: String, next: () -> Unit) = next()
        override fun ending(def: EndingDef, next: () -> Unit) = next()
        override fun caseFile(next: () -> Unit) = next()
    }
}
