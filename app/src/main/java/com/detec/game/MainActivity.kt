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
import com.detec.game.suggestions.SuggestionsDialog

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        DebugVars.init(this)

        val root = FrameLayout(this)
        root.addView(GameView(this))

        val tools = hbox().apply { gravity = Gravity.END }
        fun toolButton(label: String, onClick: () -> Unit) = button(label) { onClick() }.apply {
            setTextColor(Color.rgb(220, 210, 190)); textSize = 13f
            background = GradientDrawable().apply {
                setColor(Color.argb(150, 30, 30, 36)); cornerRadius = dp(8).toFloat()
                setStroke(dp(1), Color.argb(120, 216, 170, 90))
            }
            minHeight = 0; minimumHeight = 0
            setPadding(dp(12), dp(6), dp(12), dp(6))
        }
        tools.addView(toolButton("💡 Suggestions") { SuggestionsDialog.show(this) }, wrapW.apply { marginEnd = dp(8) })
        tools.addView(toolButton("🐞 Debug") { DebugMenu.show(this) }, wrapW)
        root.addView(tools, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.TOP or Gravity.END
        ).apply { setMargins(dp(12), dp(12), dp(12), dp(12)) })

        setContentView(root)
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
