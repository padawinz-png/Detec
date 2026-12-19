package com.detec.game.story

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.ConcurrentHashMap

/** What the player has done in one case. Saved after every change so closing the app never loses progress. */
class CaseState(private val save: (String) -> Unit = {}) {
    val flags: MutableSet<String> = ConcurrentHashMap.newKeySet()
    val clueOrder = ArrayList<String>()
    @Volatile var endingId: String? = null

    fun has(f: String) = f in flags
    fun set(f: String) { if (flags.add(f)) save(toJson()) }
    fun unset(f: String) { if (flags.remove(f)) save(toJson()) }
    fun addClue(id: String): Boolean {
        if (!flags.add(id)) return false
        clueOrder += id; save(toJson()); return true
    }
    fun finish(id: String) { endingId = id; flags.add("ended"); save(toJson()) }
    fun reset() { flags.clear(); clueOrder.clear(); endingId = null; save(toJson()) }

    fun toJson(): String = JSONObject().put("flags", JSONArray(flags.toList())).put("clues", JSONArray(clueOrder))
        .put("ending", endingId ?: JSONObject.NULL).toString()

    fun load(json: String?) {
        if (json == null) return
        val o = JSONObject(json)
        flags.clear(); clueOrder.clear()
        o.getJSONArray("flags").let { for (i in 0 until it.length()) flags += it.getString(i) }
        o.getJSONArray("clues").let { for (i in 0 until it.length()) clueOrder += it.getString(i) }
        endingId = if (o.isNull("ending")) null else o.getString("ending")
    }
}

/**
 * Things that carry between cases: how each one ended, and the "world flags" its ending leaves behind
 * (for example `jade_lantern_knows_you`). Later cases can test these like any other flag, through `world:<flag>`.
 */
class Progress(private val save: (String) -> Unit = {}) {
    val endings = HashMap<String, String>()
    private val carried = HashMap<String, MutableSet<String>>()
    val world: Set<String> get() = carried.values.flatten().toSet()

    fun record(caseId: String, endingId: String, carry: List<String>) {
        endings[caseId] = endingId; carried.getOrPut(caseId) { HashSet() } += carry; save(toJson())
    }
    fun addWorld(caseId: String, flag: String) { carried.getOrPut(caseId) { HashSet() } += flag; save(toJson()) }
    fun forget(caseId: String) { endings.remove(caseId); carried.remove(caseId); save(toJson()) }
    fun reset() { endings.clear(); carried.clear(); save(toJson()) }
    fun toJson(): String = JSONObject().put("endings", JSONObject(endings as Map<*, *>))
        .put("carried", JSONObject().also { o -> carried.forEach { (k, v) -> o.put(k, JSONArray(v.toList())) } }).toString()
    fun load(json: String?) {
        if (json == null) return
        val o = JSONObject(json)
        endings.clear(); carried.clear()
        o.getJSONObject("endings").let { e -> e.keys().forEach { endings[it] = e.getString(it) } }
        o.optJSONObject("carried")?.let { c -> c.keys().forEach { k -> c.getJSONArray(k).let { a -> carried[k] = HashSet<String>().also { s -> for (i in 0 until a.length()) s += a.getString(i) } } } }
    }
}

/** Everything the engine needs from the screen. The Android overlay implements it; tests use a scripted one. */
interface StoryPort {
    fun say(who: Character?, text: String, next: () -> Unit)
    fun toast(text: String)
    fun choose(prompt: String, labels: List<String>, enabled: List<Boolean>, hints: List<String?>, onPick: (Int) -> Unit)
    /** [asked] marks questions already put to them; pick -1 to walk away. */
    fun interview(who: Character, questions: List<String>, asked: List<Boolean>, onPick: (Int) -> Unit)
    fun stakeout(def: StakeoutDef, onResult: (photoTaken: Boolean) -> Unit)
    fun go(room: String, next: () -> Unit)
    fun ending(def: EndingDef, next: () -> Unit)
    fun caseFile(next: () -> Unit)
}

/** Runs a case: turns taps on hotspots into scripted beats and keeps flags, clues and objectives up to date. */
class CaseEngine(val def: CaseDef, val state: CaseState, val progress: Progress, var port: StoryPort) {
    val flags: Set<String> get() = state.flags

    // ---- what is where ----
    fun hotspots(location: String): List<Hotspot> = def.locations[location]?.hotspots.orEmpty()
    fun npcs(location: String): List<NpcSpot> = def.locations[location]?.npcs.orEmpty().filter { it.requires.met(visibleFlags()) }
    fun roomForDoor(door: Int): String? = def.doors[door]

    /** Flags plus the carried-over world flags, which are written `world:<flag>` in case files. */
    private fun visibleFlags(): Set<String> = if (progress.world.isEmpty()) state.flags else state.flags + progress.world.map { "world:$it" }

    /** A hotspot's marker is shown while it can be used and hasn't been used up. */
    fun markerVisible(h: Hotspot) = h.requires.met(visibleFlags()) && !(h.once && state.has("hs:${h.id}")) &&
        !(h.kind == "inspect" && state.has("hs:${h.id}"))

    // ---- objectives ----
    fun objective(): Objective? = def.objectives.firstOrNull { !it.done.met(visibleFlags()) }
    fun canCloseCase() = !state.has("ended") && def.callable.met(visibleFlags())
    fun clues(): List<ClueDef> = state.clueOrder.mapNotNull { def.clues[it] }
    fun metPeople(): List<Character> = def.characters.values.filter { state.has("met_${it.id}") }

    // ---- running scripts ----
    fun interact(h: Hotspot, done: () -> Unit = {}) {
        val f = visibleFlags()
        if (!h.requires.met(f)) { run(listOf(Action.Say(h.locked ?: "Not yet. You need to know more first.", null)), done); return }
        val used = state.has("hs:${h.id}")
        state.set("hs:${h.id}")
        if (used && (h.once || h.kind == "inspect")) {
            run(h.again.ifEmpty { listOf(Action.Say("You've already been over this. Nothing more.", null)) }, done)
        } else run(h.actions, done)
    }

    fun start(done: () -> Unit = {}) {
        if (state.has("started")) { done(); return }
        state.set("started")
        run(def.intro, done)
    }

    fun run(actions: List<Action>, done: () -> Unit = {}) {
        fun step(i: Int) {
            if (i >= actions.size) { done(); return }
            val next = { step(i + 1) }
            when (val a = actions[i]) {
                is Action.Say -> port.say(a.who?.let { def.characters[it] }, a.text, next)
                is Action.Clue -> { giveClue(a.id); next() }
                is Action.Set -> { state.set(a.flag); next() }
                is Action.Unset -> { state.unset(a.flag); next() }
                is Action.Banner -> { port.toast(a.text); next() }
                is Action.Carry -> { progress.addWorld(def.id, a.flag); next() }
                is Action.Talk -> interview(a.interview, next)
                is Action.Stakeout -> port.stakeout(def.stakeouts.getValue(a.id)) { photo ->
                    if (photo) run(def.stakeouts.getValue(a.id).onPhoto, next) else run(def.stakeouts.getValue(a.id).onGiveUp, next)
                }
                is Action.Go -> port.go(a.room, next)
                is Action.CaseFile -> port.caseFile(next)
                is Action.If -> run(if (a.cond.met(visibleFlags())) a.then else a.otherwise, next)
                is Action.Choice -> {
                    val f = visibleFlags()
                    port.choose(a.prompt, a.options.map { it.text }, a.options.map { it.requires.met(f) },
                        a.options.map { if (it.requires.met(f)) null else it.lockedHint }) { pick -> run(a.options[pick].actions, next) }
                }
                is Action.Ending -> finish(a.id, next)
                is Action.CloseCase -> if (canCloseCase()) run(def.finale, next) else next()
            }
        }
        step(0)
    }

    private fun giveClue(id: String) {
        if (state.addClue(id)) port.toast("New clue: " + (def.clues[id]?.title ?: id))
    }

    fun interview(id: String, done: () -> Unit) {
        val iv = def.interviews.getValue(id)
        val who = def.characters.getValue(iv.character)
        fun menu() {
            val f = visibleFlags()
            val qs = iv.questions.filter { it.requires.met(f) }
            port.interview(who, qs.map { it.ask }, qs.map { it.once && state.has("q:${it.id}") }) { pick ->
                if (pick < 0) { done(); return@interview }
                val q = qs[pick]
                state.set("q:${q.id}")
                run(q.actions) { menu() }
            }
        }
        if (!state.has("iv:$id")) { state.set("iv:$id"); state.set("met_${who.id}"); run(iv.greeting) { menu() } } else menu()
    }

    private fun finish(id: String, done: () -> Unit) {
        val e = def.endings.getValue(id)
        state.finish(id)
        progress.record(def.id, id, e.carry)
        port.ending(e, done)
    }

    fun restart() { state.reset() }

    companion object {
        fun loadListings(c: Context): List<CaseListing> =
            CaseParser.listings(c.assets.open("cases/index.json").bufferedReader().readText())

        fun loadDef(c: Context, file: String): CaseDef =
            CaseParser.parse(c.assets.open("cases/$file").bufferedReader().readText())
    }
}
