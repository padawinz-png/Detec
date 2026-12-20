package com.detec.game.story

import org.json.JSONArray
import org.json.JSONObject

/**
 * A case is plain data (assets/cases/<id>.json). Nothing about Spin Cycle is hard-coded in the engine:
 * a new case is a new JSON file plus an entry in assets/cases/index.json.
 *
 * Everything the player has learned or done is a *flag* (a string). Clues are flags too, so a hotspot can
 * simply say `"requires": ["no_forced_locks"]`. A leading `!` means "must not be set".
 */
class Condition(private val items: List<String>) {
    fun met(flags: Set<String>) = items.all { if (it.startsWith("!")) it.substring(1) !in flags else it in flags }
    val isEmpty get() = items.isEmpty()
    companion object {
        val NONE = Condition(emptyList())
        fun of(a: JSONArray?) = if (a == null) NONE else Condition(List(a.length()) { a.getString(it) })
    }
}

/** One thing a script can do. Built from JSON like `{"say":"..."}`, `{"clue":"id"}`, `{"talk":"tam"}`. */
sealed class Action {
    data class Say(val text: String, val who: String?) : Action()
    data class Clue(val id: String) : Action()
    data class Set(val flag: String) : Action()
    data class Unset(val flag: String) : Action()
    data class Talk(val interview: String) : Action()
    data class Stakeout(val id: String) : Action()
    data class Choice(val prompt: String, val options: List<Option>) : Action()
    data class Go(val room: String) : Action()
    data class If(val cond: Condition, val then: List<Action>, val otherwise: List<Action>) : Action()
    data class Ending(val id: String) : Action()
    data class Banner(val text: String) : Action()
    data class Carry(val flag: String) : Action()
    object CaseFile : Action()
    object CloseCase : Action()
}

class Option(val text: String, val requires: Condition, val lockedHint: String?, val actions: List<Action>)

class Hotspot(
    val id: String, val label: String, val x: Int, val y: Int, val w: Int, val h: Int, val walkX: Int,
    val requires: Condition, val locked: String?, val once: Boolean, val again: List<Action>, val actions: List<Action>,
    val kind: String,
)

class NpcSpot(val character: String, val x: Int, val requires: Condition, val flip: Boolean)

class Location(val id: String, val name: String, val hotspots: List<Hotspot>, val npcs: List<NpcSpot>)

class Character(val id: String, val name: String, val role: String, val sprite: Int, val color: Int)

class ClueDef(val id: String, val title: String, val text: String)

class Question(val id: String, val ask: String, val requires: Condition, val once: Boolean, val actions: List<Action>)

class Interview(val id: String, val character: String, val greeting: List<Action>, val questions: List<Question>)

class StakeoutDef(
    val id: String, val title: String, val clock: String, val startMinutes: Int, val endMinutes: Int,
    val intro: List<Action>, val onPhoto: List<Action>, val onGiveUp: List<Action>, val hint: String,
)

class Objective(val id: String, val text: String, val done: Condition)

class EndingDef(val id: String, val kind: String, val name: String, val text: String, val carry: List<String>)

/** What the cork board shows beyond clues and people: a timeline that fills in as clues are found, and people you know exist but haven't identified. */
class BoardEvent(val at: String, val text: String, val requires: Condition)
class BoardUnknown(val name: String, val requires: Condition, val until: Condition)
class BoardDef(val timelineTitle: String, val events: List<BoardEvent>, val unknowns: List<BoardUnknown>) {
    companion object { val NONE = BoardDef("", emptyList(), emptyList()) }
}

class CaseDef(
    val id: String, val number: Int, val title: String, val kind: String, val hook: String, val length: String,
    val intro: List<Action>, val start: String,
    val characters: Map<String, Character>, val clues: Map<String, ClueDef>, val doors: Map<Int, String>,
    val locations: Map<String, Location>, val interviews: Map<String, Interview>, val stakeouts: Map<String, StakeoutDef>,
    val objectives: List<Objective>, val endings: Map<String, EndingDef>, val finale: List<Action>, val finaleReady: Condition,
    val callable: Condition, val board: BoardDef = BoardDef.NONE,
)

/** One line of assets/cases/index.json: the list of cases, playable or not yet. */
class CaseListing(val id: String, val number: Int, val title: String, val kind: String, val hook: String,
                  val hue: Int, val file: String?, val needs: List<String>)

object CaseParser {
    /** "#rrggbb" to an ARGB int (kept free of android.graphics so cases can be tested on a plain JVM). */
    fun hex(s: String): Int = (0xFF000000L or s.removePrefix("#").toLong(16)).toInt()

    fun listings(json: String): List<CaseListing> {
        val a = JSONObject(json).getJSONArray("cases")
        return List(a.length()) { i ->
            val o = a.getJSONObject(i)
            CaseListing(o.getString("id"), o.getInt("number"), o.getString("title"), o.optString("kind"), o.optString("hook"),
                hex(o.optString("hue", "#3fc1c9")), o.optString("file").ifEmpty { null },
                o.optJSONArray("needs")?.let { n -> List(n.length()) { n.getString(it) } } ?: emptyList())
        }
    }

    fun parse(json: String): CaseDef {
        val o = JSONObject(json)
        val chars = obj(o, "characters").let { m ->
            m.keys().asSequence().associateWith { k ->
                val c = m.getJSONObject(k)
                Character(k, c.getString("name"), c.optString("role"), c.optInt("sprite", 0),
                    hex(c.optString("color", "#ffc85a")))
            }
        }
        val clues = obj(o, "clues").let { m ->
            m.keys().asSequence().associateWith { k -> m.getJSONObject(k).let { ClueDef(k, it.getString("title"), it.getString("text")) } }
        }
        val doors = obj(o, "doors").let { m -> m.keys().asSequence().associate { it.toInt() to m.getString(it) } }
        val locs = obj(o, "locations").let { m ->
            m.keys().asSequence().associateWith { k -> location(k, m.getJSONObject(k)) }
        }
        val interviews = obj(o, "interviews").let { m ->
            m.keys().asSequence().associateWith { k ->
                val i = m.getJSONObject(k)
                Interview(k, i.getString("character"), actions(i.optJSONArray("greeting")),
                    i.getJSONArray("questions").let { q ->
                        List(q.length()) { n ->
                            val qq = q.getJSONObject(n)
                            Question(qq.optString("id", "$k.$n"), qq.getString("ask"), Condition.of(qq.optJSONArray("requires")),
                                qq.optBoolean("once", true), actions(qq.optJSONArray("do")))
                        }
                    })
            }
        }
        val stakeouts = obj(o, "stakeouts").let { m ->
            m.keys().asSequence().associateWith { k ->
                val s = m.getJSONObject(k)
                StakeoutDef(k, s.getString("title"), s.optString("clock", "TUE"), s.optInt("start", 22 * 60), s.optInt("end", 23 * 60 + 50),
                    actions(s.optJSONArray("intro")), actions(s.optJSONArray("on_photo")), actions(s.optJSONArray("on_give_up")),
                    s.optString("hint", "Wait for the moment, then press the camera."))
            }
        }
        val objectives = o.getJSONArray("objectives").let { a ->
            List(a.length()) { i -> a.getJSONObject(i).let { Objective(it.getString("id"), it.getString("text"), Condition.of(it.optJSONArray("done"))) } }
        }
        val endings = obj(o, "endings").let { m ->
            m.keys().asSequence().associateWith { k ->
                val e = m.getJSONObject(k)
                EndingDef(k, e.getString("kind"), e.getString("name"), e.getString("text"),
                    e.optJSONArray("carry")?.let { c -> List(c.length()) { c.getString(it) } } ?: emptyList())
            }
        }
        return CaseDef(
            o.getString("id"), o.getInt("number"), o.getString("title"), o.optString("kind"), o.optString("hook"), o.optString("length"),
            actions(o.optJSONArray("intro")), o.optString("start", "street"),
            chars, clues, doors, locs, interviews, stakeouts, objectives, endings,
            actions(o.optJSONArray("finale")), Condition.of(o.optJSONArray("finale_ready")), Condition.of(o.optJSONArray("callable")),
            board(o.optJSONObject("board")),
        )
    }

    private fun board(b: JSONObject?): BoardDef {
        if (b == null) return BoardDef.NONE
        val t = b.optJSONObject("timeline")
        val ev = t?.optJSONArray("events")
        val events = List(ev?.length() ?: 0) { i -> ev!!.getJSONObject(i).let { BoardEvent(it.getString("at"), it.getString("text"), Condition.of(it.optJSONArray("requires"))) } }
        val un = b.optJSONArray("unknowns")
        val unknowns = List(un?.length() ?: 0) { i -> un!!.getJSONObject(i).let { BoardUnknown(it.getString("name"), Condition.of(it.optJSONArray("requires")), Condition.of(it.optJSONArray("until"))) } }
        return BoardDef(t?.optString("title", "Timeline") ?: "", events, unknowns)
    }

    private fun obj(o: JSONObject, k: String) = o.optJSONObject(k) ?: JSONObject()

    private fun location(id: String, o: JSONObject): Location {
        val hs = o.optJSONArray("hotspots")
        val hotspots = List(hs?.length() ?: 0) { i ->
            val h = hs!!.getJSONObject(i)
            val x = h.getInt("x"); val w = h.getInt("w")
            Hotspot(h.getString("id"), h.optString("label"), x, h.getInt("y"), w, h.getInt("h"), h.optInt("walk", x + w / 2),
                Condition.of(h.optJSONArray("requires")), h.optString("locked").ifEmpty { null }, h.optBoolean("once", false),
                actions(h.optJSONArray("again")), actions(h.optJSONArray("do")), h.optString("kind", "inspect"))
        }
        val ns = o.optJSONArray("npcs")
        val npcs = List(ns?.length() ?: 0) { i ->
            val n = ns!!.getJSONObject(i)
            NpcSpot(n.getString("char"), n.getInt("x"), Condition.of(n.optJSONArray("requires")), n.optBoolean("flip", false))
        }
        return Location(id, o.optString("name", id), hotspots, npcs)
    }

    fun actions(a: JSONArray?): List<Action> = if (a == null) emptyList() else List(a.length()) { action(a.getJSONObject(it)) }

    private fun action(o: JSONObject): Action = when {
        o.has("say") -> Action.Say(o.getString("say"), o.optString("who").ifEmpty { null })
        o.has("clue") -> Action.Clue(o.getString("clue"))
        o.has("set") -> Action.Set(o.getString("set"))
        o.has("unset") -> Action.Unset(o.getString("unset"))
        o.has("talk") -> Action.Talk(o.getString("talk"))
        o.has("stakeout") -> Action.Stakeout(o.getString("stakeout"))
        o.has("go") -> Action.Go(o.getString("go"))
        o.has("ending") -> Action.Ending(o.getString("ending"))
        o.has("banner") -> Action.Banner(o.getString("banner"))
        o.has("carry") -> Action.Carry(o.getString("carry"))
        o.has("casefile") -> Action.CaseFile
        o.has("close_case") -> Action.CloseCase
        o.has("if") -> Action.If(Condition.of(o.getJSONArray("if")), actions(o.optJSONArray("then")), actions(o.optJSONArray("else")))
        o.has("choice") -> o.getJSONObject("choice").let { c ->
            val opts = c.getJSONArray("options")
            Action.Choice(c.optString("prompt"), List(opts.length()) { i ->
                val p = opts.getJSONObject(i)
                Option(p.getString("text"), Condition.of(p.optJSONArray("requires")), p.optString("locked").ifEmpty { null }, actions(p.optJSONArray("do")))
            })
        }
        else -> error("Unknown action in case file: $o")
    }
}

/** Checks a case file for typos before the player finds them: unknown clues, rooms, people, interviews. Returns problems. */
fun CaseDef.validate(roomExists: (String) -> Boolean): List<String> {
    val bad = ArrayList<String>()
    fun conds(c: Condition, where: String) = Unit
    fun walk(list: List<Action>, where: String) {
        for (a in list) when (a) {
            is Action.Clue -> if (a.id !in clues) bad += "$where: unknown clue '${a.id}'"
            is Action.Talk -> if (a.interview !in interviews) bad += "$where: unknown interview '${a.interview}'"
            is Action.Stakeout -> if (a.id !in stakeouts) bad += "$where: unknown stakeout '${a.id}'"
            is Action.Go -> if (!roomExists(a.room)) bad += "$where: unknown room '${a.room}'"
            is Action.Say -> if (a.who != null && a.who !in characters) bad += "$where: unknown speaker '${a.who}'"
            is Action.Ending -> if (a.id !in endings) bad += "$where: unknown ending '${a.id}'"
            is Action.If -> { walk(a.then, where); walk(a.otherwise, where) }
            is Action.Choice -> a.options.forEach { walk(it.actions, where) }
            else -> Unit
        }
    }
    walk(intro, "intro"); walk(finale, "finale")
    for (l in locations.values) {
        if (l.id != "street" && l.id != "office" && !roomExists(l.id)) bad += "location '${l.id}' has no room art"
        l.npcs.forEach { if (it.character !in characters) bad += "${l.id}: unknown npc '${it.character}'" }
        l.hotspots.forEach { walk(it.actions, "${l.id}/${it.id}"); walk(it.again, "${l.id}/${it.id}") }
    }
    interviews.values.forEach { iv ->
        if (iv.character !in characters) bad += "interview ${iv.id}: unknown character"
        walk(iv.greeting, "interview ${iv.id}"); iv.questions.forEach { walk(it.actions, "interview ${iv.id}/${it.id}") }
    }
    stakeouts.values.forEach { walk(it.onPhoto, "stakeout ${it.id}"); walk(it.onGiveUp, "stakeout ${it.id}") }
    doors.values.forEach { if (!roomExists(it)) bad += "door leads to unknown room '$it'" }
    return bad
}
