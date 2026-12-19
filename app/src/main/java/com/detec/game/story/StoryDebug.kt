package com.detec.game.story

/** Lets the debug menu reach the running story without the menu knowing about the activity. */
object StoryDebug {
    @Volatile var ui: StoryUi? = null
}
