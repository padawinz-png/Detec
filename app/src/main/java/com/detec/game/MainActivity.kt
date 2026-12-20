package com.detec.game

import android.app.Activity
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.widget.FrameLayout
import com.detec.game.debug.DebugMenu
import com.detec.game.debug.DebugVars
import com.detec.game.story.CaseManager
import com.detec.game.story.StoryDebug
import com.detec.game.story.StoryUi
import com.detec.game.suggestions.SuggestionsDialog

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        DebugVars.init(this)

        val root = FrameLayout(this)
        val game = GameView(this, if (DebugVars.industrialStreet.value) "industrial" else "")
        root.addView(game)

        val tools = hbox().apply { gravity = Gravity.END }
        fun toolButton(label: String, color: Int, onClick: () -> Unit) =
            com.detec.game.ui.Noir.button(this, label, color) { onClick() }.apply {
                textSize = 13f
                setPadding(dp(12), dp(7), dp(12), dp(7))
                background.alpha = 255
                setShadowLayer(dp(6).toFloat(), 0f, 0f, color)
            }
        var story: StoryUi? = null
        tools.addView(toolButton("📁 Case", com.detec.game.ui.Noir.AMBER) { story?.takeIf { !game.uiBusy }?.openCaseFile() }, wrapW.apply { marginEnd = dp(8) })
        tools.addView(toolButton("💡 Suggestions", com.detec.game.ui.Noir.PINK) { SuggestionsDialog.show(this) }, wrapW.apply { marginEnd = dp(8) })
        tools.addView(toolButton("🐞 Debug", com.detec.game.ui.Noir.CYAN) { DebugMenu.show(this) }, wrapW)
        root.addView(tools, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM or Gravity.END
        ).apply { setMargins(dp(12), dp(12), dp(12), dp(20)) })

        story = StoryUi(this, root, game, CaseManager(this)).also { StoryDebug.ui = it }
        setContentView(root)
        story?.begin()
        hideSystemBars(root)
        DebugMenu.autoCheck(this)
    }

    private fun hideSystemBars(v: View) {
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            window.insetsController?.let {
                it.hide(WindowInsets.Type.systemBars())
                it.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            }
        } else {
            @Suppress("DEPRECATION")
            v.systemUiVisibility = View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_LAYOUT_STABLE
        }
    }
}
